"""Generate projects with the CLI installed from its wheel as an isolated tool (no dev venv)."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.e2e.conftest import run_quality_checks

pytestmark = pytest.mark.e2e

_SCENARIOS: dict[str, tuple[tuple[str, ...], ...]] = {
    "restapi_sqlalchemy_rest_consumer": (
        ("gm", "--name", "book"),
        ("guc", "--name", "create_book", "--uses", "book_repository"),
        ("gda", "--type", "sqlalchemy", "--driver", "postgresql", "--gateway", "book_repository"),
        ("gda", "--type", "rest-consumer"),
        ("gep", "--type", "restapi"),
    ),
    "mcp_resources_prompts_rest_consumer": (
        ("gm", "--name", "order"),
        ("guc", "--name", "create_order"),
        ("gda", "--type", "rest-consumer"),
        ("gep", "--type", "mcp", "--with-resources", "--with-prompts"),
    ),
}


def _scaffold(executable: Path, cwd: Path, *args: str) -> None:
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    result = subprocess.run([str(executable), *args], cwd=cwd, capture_output=True, text=True, env=env)
    assert result.returncode == 0, f"scaffold {' '.join(args)} failed:\n{result.stdout}\n{result.stderr}"


@pytest.mark.parametrize("scenario", list(_SCENARIOS))
def test_installed_cli_generates_quality_project(
    scenario: str,
    tmp_path: Path,
    installed_scaffold: Path,
    uv_sync_project: Callable[[Path], None],
) -> None:
    name = scenario.split("_", 1)[0] + "_app"
    _scaffold(installed_scaffold, tmp_path, "ca", "--name", name)
    project = tmp_path / name
    for args in _SCENARIOS[scenario]:
        _scaffold(installed_scaffold, project, *args)
    uv_sync_project(project)
    run_quality_checks(project)
