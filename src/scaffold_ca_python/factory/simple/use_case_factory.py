from __future__ import annotations

from typing import TYPE_CHECKING

from scaffold_ca_python.core.gateway_contract import GatewayContract, ImportSpec
from scaffold_ca_python.core.gateway_stubs import stub_methods
from scaffold_ca_python.core.name_utils import to_pascal_case, to_snake_case
from scaffold_ca_python.core.project_detector import resolve_tests_root
from scaffold_ca_python.core.wiring_utils import append_test_once
from scaffold_ca_python.factory import ModuleFactory

if TYPE_CHECKING:
    from scaffold_ca_python.core.module_builder import ModuleBuilder


def _gateway_context(
    gateway_name: str,
    model_module: str,
    contract: GatewayContract | None = None,
) -> dict[str, object]:
    """Build the per-gateway dict used in Jinja2 templates.

    ``stubs`` holds the gateway's abstract methods, which each ``_Fake<Gateway>`` implements so the
    generated tests can instantiate it.
    """
    contract = contract or GatewayContract()
    return {
        "name": gateway_name,
        "class_name": to_pascal_case(gateway_name),
        "model_module": model_module,
        "stubs": stub_methods(contract.methods),
        "imports": list(contract.imports),
    }


def _imports_of(gateway: dict[str, object]) -> list[ImportSpec]:
    imports = gateway.get("imports", [])
    return [spec for spec in imports if isinstance(spec, ImportSpec)] if isinstance(imports, list) else []


class UseCaseFactory(ModuleFactory):
    """Factory for domain use case generation."""

    def build(self, builder: ModuleBuilder) -> None:
        """Queue use case module, tests, and optional usecases wiring config."""
        pkg_root = builder.project_ctx.src_pkg_root
        assert builder.module_ctx is not None
        usecase_name = builder.module_ctx.name
        snake_name = to_snake_case(usecase_name)

        src_dir = pkg_root / "domain" / "usecase"
        test_dir = resolve_tests_root(builder.project_root) / "domain" / "usecase"
        config_dir = pkg_root / "application" / "config" / "usecases"

        base = "use_case"

        ctx_dict = dict(builder.base_context())

        # gateways is a list[dict] set by generate_use_case when --uses is given
        raw_gateways = builder.get_param("gateways", default=[])
        gateways: list[dict[str, object]] = sorted(
            raw_gateways if isinstance(raw_gateways, list) else [],
            key=lambda g: str(g.get("name", "")),
        )
        ctx_dict["gateways"] = gateways
        stub_imports = [spec for gw in gateways for spec in _imports_of(gw)]

        builder.add_rendered(src_dir / f"{snake_name}_usecase.py", f"{base}/use_case.py.jinja2", ctx_dict)

        builder.add_rendered(
            test_dir / f"test_{snake_name}_usecase.py",
            f"{base}/test_use_case.py.jinja2",
            ctx_dict,
            imports=stub_imports,
        )

        if gateways:
            config_test_dir = resolve_tests_root(builder.project_root) / "application" / "config" / "usecases"
            wiring_test_path = resolve_tests_root(builder.project_root) / "application" / "config" / "test_wiring.py"
            fn_name = f"test_container_resolves_{snake_name}_usecase"
            builder.add_rendered(
                config_dir / f"{snake_name}_usecase.py", f"{base}/use_case_factory.py.jinja2", ctx_dict
            )
            builder.add_rendered(
                config_test_dir / f"test_{snake_name}_usecase.py",
                f"{base}/test_use_case_factory.py.jinja2",
                ctx_dict,
                imports=stub_imports,
            )
            append_test_once(
                builder,
                wiring_test_path,
                fn_name,
                f"{base}/wiring_test_stub.py.jinja2",
                ctx_dict,
            )
