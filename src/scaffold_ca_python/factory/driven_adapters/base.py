"""Base class for driven-adapter factories."""

from __future__ import annotations

from abc import ABC
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

from scaffold_ca_python.core.gateway_contract import GatewayContract, ImportSpec
from scaffold_ca_python.core.gateway_stubs import stub_methods, stub_tests
from scaffold_ca_python.core.project_detector import resolve_tests_root
from scaffold_ca_python.core.wiring_utils import append_test_once

if TYPE_CHECKING:
    from scaffold_ca_python.core.module_builder import ModuleBuilder

# (destination filename under module dir, template filename under template_pkg)
FileSpec = tuple[str, str]


class DrivenAdapterFactory(ABC):
    """Abstract base for driven-adapter factories.

    Subclasses declare ``template_pkg``, ``src_files``, optional ``test_files``,
    and dependencies; override hooks when paths or context are dynamic.
    """

    description: ClassVar[str] = ""
    fixed_name: ClassVar[str | None] = None
    template_pkg: ClassVar[str]
    src_files: ClassVar[tuple[FileSpec, ...]] = ()
    test_files: ClassVar[tuple[FileSpec, ...]] = ()
    runtime_dependencies: ClassVar[tuple[str, ...]] = ()
    test_group_dependencies: ClassVar[tuple[str, ...]] = ()

    # Stubs for the abstract methods of a bound gateway.
    adapter_template: ClassVar[str] = ""
    """Template (in ``src_files``) of the class that implements the gateway; its file gets the stubs' imports."""
    adapter_test_template: ClassVar[str] = ""
    """Test template that renders one test per stub; its file gets ``ANY`` when a stub test passes arguments."""
    helper_methods: ClassVar[frozenset[str]] = frozenset()
    """Methods the adapter class already defines; a gateway method with one of these names gets no stub."""
    stub_comments: ClassVar[tuple[str, ...]] = ()
    """Comment lines at the top of each stub, showing the adapter's access pattern."""
    stub_test_fixture: ClassVar[str] = "adapter: {class_name}"
    """Parameter of each stub test (formatted with the template context); empty for none."""
    stub_test_target: ClassVar[str] = "adapter"
    """Expression each stub test calls the method on (formatted with the template context)."""

    def module_name(self, name: str | None) -> str | None:
        """Return the module directory name: fixed_name if set, else the user-supplied name."""
        return self.fixed_name or name

    def module_dir(self, builder: ModuleBuilder) -> str:
        """Directory name under infrastructure/driven_adapters/."""
        del builder
        fixed = type(self).fixed_name
        if fixed is not None:
            return fixed
        msg = f"{type(self).__name__} must override module_dir() when fixed_name is unset"
        raise NotImplementedError(msg)

    def adapter_context(self, builder: ModuleBuilder) -> dict[str, Any]:
        ctx = dict(builder.base_context())
        ctx["gateway"] = builder.get_param("gateway", default=None)
        return ctx

    @staticmethod
    def gateway_contract(ctx: dict[str, Any]) -> GatewayContract:
        """Return the contract of the bound gateway (empty when there is none)."""
        gateway = ctx.get("gateway")
        contract = gateway.get("contract") if isinstance(gateway, dict) else None
        return contract if isinstance(contract, GatewayContract) else GatewayContract()

    def add_stub_context(self, ctx: dict[str, Any]) -> None:
        """Add ``gateway_stubs`` and ``gateway_stub_tests``, the data the stub macros render."""
        cls = type(self)
        methods = self.gateway_contract(ctx).methods
        ctx["stub_comments"] = list(cls.stub_comments)
        ctx["stub_test_fixture"] = cls.stub_test_fixture.format(**ctx)
        ctx["stub_test_target"] = cls.stub_test_target.format(**ctx)
        ctx["gateway_stubs"] = stub_methods(methods, skip=cls.helper_methods)
        ctx["gateway_stub_tests"] = stub_tests(
            methods,
            fixture=ctx["stub_test_fixture"],
            target=ctx["stub_test_target"],
            skip=cls.helper_methods,
        )

    def stub_imports(self, ctx: dict[str, Any], template: str, *, test: bool) -> list[ImportSpec]:
        """Return the imports the file rendered from *template* needs for the stubs (none when nothing is stubbed)."""
        cls = type(self)
        if test:
            if template != cls.adapter_test_template:
                return []
            uses_any = any(entry["args"] for entry in ctx["gateway_stub_tests"])
            return [ImportSpec(module="unittest.mock", name="ANY")] if uses_any else []
        if template != cls.adapter_template:
            return []
        contract = self.gateway_contract(ctx)
        stubbed = [m for m in contract.methods if m.name not in cls.helper_methods]
        return list(contract.imports_for(stubbed))

    def test_file_specs(self, builder: ModuleBuilder) -> tuple[FileSpec, ...]:
        del builder
        return type(self).test_files

    @classmethod
    def adapter_src_dir(cls, builder: ModuleBuilder, module_dir: str) -> Path:
        return builder.project_ctx.src_pkg_root / "infrastructure" / "driven_adapters" / module_dir

    @classmethod
    def adapter_test_dir(cls, builder: ModuleBuilder, module_dir: str) -> Path:
        return resolve_tests_root(builder.project_root) / "infrastructure" / "driven_adapters" / module_dir

    def build(self, builder: ModuleBuilder) -> None:
        """Template method: render declared files, wiring test stub, and dependencies."""
        module = self.module_dir(builder)
        src_dir = type(self).adapter_src_dir(builder, module)
        test_dir = type(self).adapter_test_dir(builder, module)
        ctx = self.adapter_context(builder)
        self.add_stub_context(ctx)
        tpl_base = type(self).template_pkg

        for dest, tpl in type(self).src_files:
            imports = self.stub_imports(ctx, tpl, test=False)
            builder.add_rendered(src_dir / dest, f"{tpl_base}/{tpl}", ctx, imports=imports)

        self.append_wiring_test(builder, ctx)

        for dest, tpl in self.test_file_specs(builder):
            imports = self.stub_imports(ctx, tpl, test=True)
            builder.add_rendered(test_dir / dest, f"{tpl_base}/{tpl}", ctx, imports=imports)

        for dep in type(self).runtime_dependencies:
            builder.add_dependency(dep)
        for dep in type(self).test_group_dependencies:
            builder.add_dependency(dep, group="test")

        self.build_extra(builder, ctx)

    def build_extra(self, builder: ModuleBuilder, ctx: dict[str, Any]) -> None:
        """Hook for type-specific steps after the standard file queue."""
        del builder, ctx

    @staticmethod
    def append_env_fixture(builder: ModuleBuilder, conftest_path: Path, fixture_name: str, fixture_body: str) -> None:
        """Append an autouse env fixture to conftest.py (idempotent, header written only once).

        The fixture_body must start with two blank lines and contain the @pytest.fixture block.
        The header (docstring + imports) is prepended only when conftest.py does not yet contain
        'import pytest', so multiple adapter types can safely call this method without duplicating
        the header.
        """
        existing = conftest_path.read_text(encoding="utf-8") if conftest_path.exists() else ""
        _HEADER = '''\
"""Test fixtures for the generated project."""

from __future__ import annotations

import pytest
'''
        content = fixture_body if "import pytest" in existing else _HEADER + fixture_body
        builder.append_to_file(conftest_path, content, marker=fixture_name)

    @staticmethod
    def append_wiring_test(builder: ModuleBuilder, ctx_dict: dict[str, Any]) -> None:
        """Append ``test_container_resolves_<module>`` to test_wiring.py when a gateway is bound."""
        if not ctx_dict.get("gateway"):
            return
        wiring_test_path = resolve_tests_root(builder.project_root) / "application" / "config" / "test_wiring.py"
        fn_name = f"test_container_resolves_{ctx_dict['module_name']}"
        append_test_once(
            builder,
            wiring_test_path,
            fn_name,
            "driven_adapter/wiring_test_stub.py.jinja2",
            ctx_dict,
        )
