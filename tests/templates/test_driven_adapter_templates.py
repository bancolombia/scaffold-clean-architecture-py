"""Template rendering tests for driven_adapter/ group — all 3 types."""

from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from scaffold_ca_python.core.gateway_contract import GatewayContract
from scaffold_ca_python.core.module_builder import ModuleBuilder
from scaffold_ca_python.factory.driven_adapters.base import DrivenAdapterFactory
from scaffold_ca_python.factory.driven_adapters.da_generic import DrivenAdapterGeneric
from scaffold_ca_python.factory.driven_adapters.da_psycopg import DrivenAdapterPsycopg
from scaffold_ca_python.factory.driven_adapters.da_rest_consumer import DrivenAdapterRestConsumer
from scaffold_ca_python.factory.driven_adapters.da_secrets import DrivenAdapterSecrets
from scaffold_ca_python.factory.driven_adapters.da_sqlalchemy import DrivenAdapterSqlAlchemy
from scaffold_ca_python.models.context import ModuleContext, ProjectContext
from tests.gateway_sources import STUB_SIGNATURES, read_contract
from tests.helpers import read_template as _tmpl
from tests.helpers import renderer


def _project() -> ProjectContext:
    return ProjectContext(name="my-app")


def _ctx(name: str = "my-adapter") -> ModuleContext:
    return ModuleContext(name=name, project=_project())


# rest-consumer


def test_rest_consumer_has_httpx_import() -> None:
    out = renderer.render_string(_tmpl("driven_adapter/rest_consumer/rest_consumer.py.jinja2"), _ctx().model_dump())
    assert "httpx" in out


def test_rest_consumer_has_async_client() -> None:
    out = renderer.render_string(_tmpl("driven_adapter/rest_consumer/rest_consumer.py.jinja2"), _ctx().model_dump())
    assert "AsyncClient" in out


def test_rest_consumer_has_async_get() -> None:
    out = renderer.render_string(_tmpl("driven_adapter/rest_consumer/rest_consumer.py.jinja2"), _ctx().model_dump())
    assert "async def get" in out


def test_rest_consumer_config_yields_async_client() -> None:
    out = renderer.render_string(
        _tmpl("driven_adapter/rest_consumer/rest_consumer_config.py.jinja2"),
        _ctx().model_dump(),
    )
    assert "async def rest_consumer_client" in out
    assert "yield client" in out
    assert "await client.aclose()" in out


# secrets


def test_secrets_has_get_secret() -> None:
    out = renderer.render_string(_tmpl("driven_adapter/secrets/secrets_adapter.py.jinja2"), _ctx().model_dump())
    assert "get_secret" in out


def test_secrets_has_async_methods() -> None:
    out = renderer.render_string(_tmpl("driven_adapter/secrets/secrets_adapter.py.jinja2"), _ctx().model_dump())
    assert "async def" in out


# generic


def test_generic_class_name_present() -> None:
    ctx = _ctx("payment-gateway")
    out = renderer.render_string(_tmpl("driven_adapter/generic/adapter.py.jinja2"), ctx.model_dump())
    assert "PaymentGateway" in out


def test_generic_has_adapter_suffix() -> None:
    ctx = _ctx("payment-gateway")
    out = renderer.render_string(_tmpl("driven_adapter/generic/adapter.py.jinja2"), ctx.model_dump())
    assert "PaymentGatewayAdapter" in out


def test_generic_has_async_execute() -> None:
    out = renderer.render_string(_tmpl("driven_adapter/generic/adapter.py.jinja2"), _ctx().model_dump())
    assert "async def execute" in out


# sqlalchemy


def test_sqlalchemy_config_has_sessionmaker_expire_on_commit_false() -> None:
    out = renderer.render_string(_tmpl("driven_adapter/sqlalchemy/sqlalchemy_config.py.jinja2"), _ctx().model_dump())
    assert "async_sessionmaker" in out
    assert "expire_on_commit=False" in out


def test_sqlalchemy_models_has_declarative_base() -> None:
    out = renderer.render_string(_tmpl("driven_adapter/sqlalchemy/sqlalchemy_models.py.jinja2"), _ctx().model_dump())
    assert "DeclarativeBase" in out
    assert "class Base" in out


def test_sqlalchemy_repository_uses_sessionmaker() -> None:
    tpl = _tmpl("driven_adapter/sqlalchemy/sqlalchemy_repository.py.jinja2")
    out = renderer.render_string(tpl, _ctx().model_dump())
    assert "async_sessionmaker" in out or "_sessions" in out


def test_sqlalchemy_test_adapter_uses_staticpool() -> None:
    tpl = _tmpl("driven_adapter/sqlalchemy/test_sqlalchemy_adapter.py.jinja2")
    out = renderer.render_string(tpl, _ctx().model_dump())
    assert "StaticPool" in out


# psycopg


def _render_psycopg(template: str, gateway: dict[str, str] | None = None) -> str:
    ctx = _ctx("psycopg").model_dump()
    ctx["gateway"] = gateway
    return renderer.render_string(_tmpl(f"driven_adapter/psycopg/{template}"), ctx)


def test_psycopg_settings_fields_and_prefix() -> None:
    out = _render_psycopg("psycopg_settings.py.jinja2")
    assert "class PsycopgSettings(BaseSettings)" in out
    assert 'env_prefix="PSYCOPG_"' in out
    for field in ("database_url: str", "min_size: int = 1", "max_size: int = 10", "timeout: float = 30.0"):
        assert field in out


def test_psycopg_config_opens_pool_lazily() -> None:
    out = _render_psycopg("psycopg_config.py.jinja2")
    assert "_pool: AsyncConnectionPool[AsyncConnection[tuple[Any, ...]]] | None = None" in out
    assert "asyncio.Lock()" in out
    assert "open=False" in out
    assert "open(wait=True" in out
    assert "pool.connection()" in out
    init_body = out.split("def __init__", 1)[1].split("\n\n", 1)[0]
    assert "AsyncConnectionPool(" not in init_body


def test_psycopg_config_resource_closes_pool() -> None:
    out = _render_psycopg("psycopg_config.py.jinja2")
    assert "async def psycopg_pool(settings: PsycopgSettings) -> AsyncIterator[PsycopgConnectionPool]" in out
    assert "await pool.close()" in out


def test_psycopg_repository_uses_parameters_never_formatted_sql() -> None:
    out = _render_psycopg("psycopg_repository.py.jinja2")
    assert "SELECT 1" in out
    assert "dict_row" in out
    assert "%s" in out
    for forbidden in ('f"SELECT', "f'SELECT", ".format(", '" % ('):
        assert forbidden not in out


def test_psycopg_repository_binds_gateway() -> None:
    gateway = {"name": "book_repository", "class_name": "BookRepository", "model_module": "book"}
    out = _render_psycopg("psycopg_repository.py.jinja2", gateway)
    assert "@wireup.injectable(as_type=BookRepository)" in out
    assert "class PsycopgRepository(BookRepository)" in out


def test_psycopg_test_template_covers_pool_lifecycle() -> None:
    out = _render_psycopg("test_psycopg_adapter.py.jinja2")
    assert "my_app.infrastructure.driven_adapters.psycopg.psycopg_config.AsyncConnectionPool" in out
    assert "asyncio.gather" in out
    assert "PoolTimeout" in out


# gateway method stubs, for every adapter type

_STUB_FACTORIES = [
    DrivenAdapterGeneric,
    DrivenAdapterRestConsumer,
    DrivenAdapterSecrets,
    DrivenAdapterSqlAlchemy,
    DrivenAdapterPsycopg,
]
_STUB_IDS = [cls.template_pkg.rsplit("/", 1)[-1] for cls in _STUB_FACTORIES]
_STUB_KEYS = frozenset(
    {"gateway_stubs", "gateway_stub_tests", "stub_comments", "stub_test_fixture", "stub_test_target"}
)


def _stub_ctx(factory: DrivenAdapterFactory, root: Path, contract: GatewayContract) -> dict[str, Any]:
    """The context the factory gives its templates when it is bound to a gateway with *contract*."""
    project = ProjectContext(name="ms-demo")
    module = ModuleContext(name=factory.module_name("book") or "book", project=project)
    builder = ModuleBuilder(project_root=root, project_ctx=project, module_ctx=module, dry_run=True)
    gateway = {"name": "book_repository", "class_name": "BookRepository", "model_module": "book", "contract": contract}
    builder.add_param("gateway", gateway)
    ctx = factory.adapter_context(builder)
    factory.add_stub_context(ctx)
    return ctx


def _render_stub_template(factory_cls: type[DrivenAdapterFactory], template: str, ctx: dict[str, Any]) -> str:
    return renderer.render_string(_tmpl(f"{factory_cls.template_pkg}/{template}"), ctx)


def _render_with_and_without_stubs(
    factory_cls: type[DrivenAdapterFactory],
    template: str,
    root: Path,
) -> tuple[str, str]:
    factory = factory_cls()
    base = _render_stub_template(factory_cls, template, _stub_ctx(factory, root, GatewayContract()))
    out = _render_stub_template(factory_cls, template, _stub_ctx(factory, root, read_contract(root)))
    return base, out


def _comment_lines(text: str) -> Counter[str]:
    return Counter(line for line in text.splitlines() if line.lstrip().startswith("#"))


@pytest.mark.parametrize("factory_cls", _STUB_FACTORIES, ids=_STUB_IDS)
def test_adapter_template_writes_each_stub_signature(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    _, out = _render_with_and_without_stubs(factory_cls, factory_cls.adapter_template, tmp_path)
    for signature in STUB_SIGNATURES:
        assert signature in out


@pytest.mark.parametrize("factory_cls", _STUB_FACTORIES, ids=_STUB_IDS)
def test_adapter_template_adds_one_not_implemented_body_per_stub(
    factory_cls: type[DrivenAdapterFactory],
    tmp_path: Path,
) -> None:
    base, out = _render_with_and_without_stubs(factory_cls, factory_cls.adapter_template, tmp_path)
    assert out.count("raise NotImplementedError") - base.count("raise NotImplementedError") == 3


@pytest.mark.parametrize("factory_cls", _STUB_FACTORIES, ids=_STUB_IDS)
def test_adapter_template_keeps_its_helper_methods(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    base, out = _render_with_and_without_stubs(factory_cls, factory_cls.adapter_template, tmp_path)
    for helper in factory_cls.helper_methods - {"__init__"}:
        assert base.count(f"def {helper}(") == 1
        assert out.count(f"def {helper}(") == 1


@pytest.mark.parametrize("factory_cls", _STUB_FACTORIES, ids=_STUB_IDS)
def test_access_comments_go_in_each_async_stub_only(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    base, out = _render_with_and_without_stubs(factory_cls, factory_cls.adapter_template, tmp_path)
    added = _comment_lines(out) - _comment_lines(base)
    assert added == Counter({f"        # {comment}": 2 for comment in factory_cls.stub_comments})


@pytest.mark.parametrize("factory_cls", _STUB_FACTORIES, ids=_STUB_IDS)
def test_test_template_writes_one_test_per_stub(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    base, out = _render_with_and_without_stubs(factory_cls, factory_cls.adapter_test_template, tmp_path)
    raises = "pytest.raises(NotImplementedError)"
    assert out.count(raises) - base.count(raises) == 3
    assert "async def test_find_by_id_raises_not_implemented(" in out
    assert "\ndef test_count_raises_not_implemented(" in out
    assert "async def test_find_published_between_dates_for_a_long_report_raises_not_implemented(" in out


@pytest.mark.parametrize("factory_cls", _STUB_FACTORIES, ids=_STUB_IDS)
def test_test_template_calls_each_stub_on_its_target(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    ctx = _stub_ctx(factory_cls(), tmp_path, read_contract(tmp_path))
    out = _render_stub_template(factory_cls, factory_cls.adapter_test_template, ctx)
    target = ctx["stub_test_target"]
    assert f"        await {target}.find_by_id(ANY)\n" in out
    assert f"        {target}.count()\n" in out
    assert f"        await {target}.find_published_between_dates_for_a_long_report(ANY, ANY)" in out


@pytest.mark.parametrize("factory_cls", _STUB_FACTORIES, ids=_STUB_IDS)
@pytest.mark.parametrize("template_attr", ["adapter_template", "adapter_test_template"])
def test_an_empty_gateway_renders_as_without_stub_data(
    factory_cls: type[DrivenAdapterFactory],
    template_attr: str,
    tmp_path: Path,
) -> None:
    template = getattr(factory_cls, template_attr)
    ctx = _stub_ctx(factory_cls(), tmp_path, GatewayContract())
    plain = {key: value for key, value in ctx.items() if key not in _STUB_KEYS}
    assert _render_stub_template(factory_cls, template, ctx) == _render_stub_template(factory_cls, template, plain)


@pytest.mark.parametrize("factory_cls", [DrivenAdapterSqlAlchemy, DrivenAdapterPsycopg], ids=["sqlalchemy", "psycopg"])
def test_adapter_docstring_points_to_the_stubs_when_there_are_any(
    factory_cls: type[DrivenAdapterFactory], tmp_path: Path
) -> None:
    base, out = _render_with_and_without_stubs(factory_cls, factory_cls.adapter_template, tmp_path)
    assert "Replace :meth:`ping` and add gateway methods as you implement the port." in base
    assert "Replace :meth:`ping` and implement the gateway methods below." in out
    assert "add gateway methods" not in out
