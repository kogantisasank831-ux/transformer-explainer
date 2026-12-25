"""Fails when an inner layer imports an outer one (see docs/SERVICE_LAYOUT.md)."""

import ast
from pathlib import Path

PACKAGE = "agentic_jade"
SRC = Path(__file__).resolve().parents[2] / "src" / PACKAGE
FORBIDDEN = {
    "core": {"adapters", "entrypoints"},
    "common": {"core", "adapters", "entrypoints"},
}


def _imported_layers(path: Path) -> set[str]:
    layers = set()
    for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # relative import: resolve against the file's own package
                package_dir = path.relative_to(SRC).parts[:-1]
                base = package_dir[: len(package_dir) - (node.level - 1)]
                names = [".".join((PACKAGE, *base, node.module or ""))]
            else:
                names = [node.module or ""]
        else:
            continue
        for name in names:
            parts = name.split(".")
            if parts[0] == PACKAGE and len(parts) > 1:
                layers.add(parts[1])
    return layers


def test_inner_layers_do_not_import_outer_layers():
    violations = []
    for layer, forbidden in FORBIDDEN.items():
        for path in (SRC / layer).rglob("*.py"):
            bad = _imported_layers(path) & forbidden
            if bad:
                violations.append(f"{path.relative_to(SRC)} imports {sorted(bad)}")
    assert not violations, "\n".join(violations)
