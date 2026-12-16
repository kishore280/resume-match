import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parent.parent / "matcher"
OUTER_LAYERS = {"adapters", "pipeline", "api", "audit", "openapi", "__main__"}


def imported_modules(path: Path) -> set[str]:
    modules = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            level_prefix = "." * node.level
            modules.add(level_prefix + (node.module or ""))
            modules.update(level_prefix + (node.module or "") + "." + a.name for a in node.names)
        elif isinstance(node, ast.Import):
            modules.update(a.name for a in node.names)
    return modules


@pytest.mark.parametrize("path", sorted((PACKAGE / "domain").glob("*.py")), ids=lambda p: p.name)
def test_domain_imports_nothing_from_the_outer_layers(path):
    reaches = {
        m for m in imported_modules(path) if {part for part in m.replace("matcher.", "").split(".") if part} & OUTER_LAYERS
    }
    assert not reaches, f"{path.name} imports {sorted(reaches)}"


@pytest.mark.parametrize("path", sorted((PACKAGE / "adapters").glob("*.py")), ids=lambda p: p.name)
def test_adapters_do_not_import_the_pipeline_or_entry_points(path):
    reaches = {m for m in imported_modules(path) if {"pipeline", "api", "audit", "openapi"} & set(m.split("."))}
    assert not reaches, f"{path.name} imports {sorted(reaches)}"
