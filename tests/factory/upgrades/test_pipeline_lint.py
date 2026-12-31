"""Only unmodified 1.3.1 pipelines are safe to migrate automatically."""

from pathlib import Path

import pytest

from scaffold_ca_python.factory.upgrades.runner import UpgradeRunner

_FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "pipeline_1_3_1"


@pytest.mark.parametrize("relative", [".github/workflows/ci.yml", "azure-pipelines.yml"])
def test_migrate_default_pipeline(project_root: Path, relative: str) -> None:
    path = project_root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    original = (_FIXTURES / path.name).read_text(encoding="utf-8")
    path.write_text(original, encoding="utf-8")
    preview = UpgradeRunner(project_root, dry_run=True).run()
    assert any(item.file == relative for item in preview.automated)
    assert path.read_text(encoding="utf-8") == original
    UpgradeRunner(project_root, allow_dirty=True).run()
    assert path.read_text(encoding="utf-8") == original.replace("ruff check src/ tests/", "ruff check .")
    assert not UpgradeRunner(project_root, allow_dirty=True).run().automated


def test_custom_workflow_is_preserved(project_root: Path) -> None:
    path = project_root / "azure-pipelines.yml"
    custom = "# Custom pipeline\n" + (_FIXTURES / path.name).read_text(encoding="utf-8")
    path.write_text(custom, encoding="utf-8")
    assert not UpgradeRunner(project_root, allow_dirty=True).run().automated
    assert path.read_text(encoding="utf-8") == custom
