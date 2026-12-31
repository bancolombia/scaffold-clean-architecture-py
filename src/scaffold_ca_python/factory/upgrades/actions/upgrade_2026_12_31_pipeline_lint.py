"""Fix the lint target in unmodified scaffold 1.3.1 pipelines."""

from collections.abc import Iterator
from hashlib import sha256
from pathlib import Path
from typing import override

from scaffold_ca_python.core.module_builder import ModuleBuilder
from scaffold_ca_python.factory.upgrades.base import UpgradeAction
from scaffold_ca_python.factory.upgrades.report import AppliedItem, UpgradeResult

# Fingerprint the historical output, not the current templates, which can change later.
_LEGACY_PIPELINES = {
    ".github/workflows/ci.yml": "cb6d1da48a0e1e564d0885f3c89763b1382ad878b20a31e9720d943ca66e4118",
    "azure-pipelines.yml": "79c6efb9bb4c868caac6233af4fba7398c0e38104b505a9206ca2a26c22ac832",
}


def _matching_pipelines(root: Path) -> Iterator[tuple[str, str]]:
    for relative, digest in _LEGACY_PIPELINES.items():
        path = root / relative
        if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
            continue
        content = path.read_bytes().replace(b"\r\n", b"\n")
        if sha256(content).hexdigest() == digest:
            yield relative, content.decode("utf-8")


class UpgradePipelineLint(UpgradeAction):
    name = "pipeline-lint-target"
    description = "Lint the project root in unmodified 1.3.1 pipelines"

    @classmethod
    @override
    def applies(cls, builder: ModuleBuilder) -> bool:
        return any(_matching_pipelines(builder.project_root))

    @classmethod
    @override
    def up(cls, builder: ModuleBuilder) -> UpgradeResult:
        result = UpgradeResult()
        for relative, content in _matching_pipelines(builder.project_root):
            updated = content.replace("ruff check src/ tests/", "ruff check .")
            builder.add_file(builder.project_root / relative, updated, overwrite=True)
            result.applied.append(AppliedItem(kind="pipeline_lint_target", file=relative))
        return result
