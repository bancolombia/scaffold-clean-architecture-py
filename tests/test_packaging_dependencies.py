"""The CLI must ship the formatter it runs on generated code, at the generated project's version."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

_ROOT = Path(__file__).parent.parent
_PROJECT_TEMPLATE = _ROOT / "src" / "scaffold_ca_python" / "templates" / "project" / "pyproject_toml.jinja2"


def _minor(version: str) -> tuple[int, int]:
    major, minor, *_ = version.split(".")
    return int(major), int(minor)


def test_ruff_is_a_runtime_dependency_matching_the_generated_pin() -> None:
    with (_ROOT / "pyproject.toml").open("rb") as fh:
        runtime = tomllib.load(fh)["project"]["dependencies"]
    ruff = [dep for dep in runtime if re.match(r"ruff\b", dep)]
    assert len(ruff) == 1, f"expected one ruff runtime dependency, got {ruff}"
    cli_version = ruff[0].split("~=", 1)[1]

    generated = re.search(r'"ruff==([0-9.]+)"', _PROJECT_TEMPLATE.read_text(encoding="utf-8"))
    assert generated is not None, "generated pyproject template must pin ruff with =="
    assert _minor(cli_version) == _minor(generated.group(1))
