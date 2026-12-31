"""Check the actual lint command shipped with each pipeline on a fresh project."""

import shlex
import subprocess
from pathlib import Path

import pytest
import yaml

from tests.e2e.conftest import scaffold_in

pytestmark = pytest.mark.e2e


@pytest.mark.parametrize(
    ("provider", "workflow"),
    [("github", ".github/workflows/ci.yml"), ("azure", "azure-pipelines.yml")],
)
def test_pipeline_lints_generated_project(project_root: Path, provider: str, workflow: str) -> None:
    result = scaffold_in(project_root, "gpipe", "--provider", provider)
    assert result.exit_code == 0, result.output  # type: ignore[attr-defined]
    pipeline = yaml.safe_load((project_root / workflow).read_text(encoding="utf-8"))
    steps = pipeline["jobs"]["ci"]["steps"] if provider == "github" else pipeline["steps"]
    step = next(s for s in steps if s.get("name", s.get("displayName")) == "Lint (ruff)")
    command = shlex.split(step["run"] if provider == "github" else step["script"])
    assert command[:4] == ["uv", "run", "ruff", "check"]
    # Use the scaffold's installed ruff; the project does not need any dependencies to lint.
    lint = subprocess.run(command[2:], cwd=project_root, capture_output=True, text=True)
    assert lint.returncode == 0, lint.stdout + lint.stderr
