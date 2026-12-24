"""Build the ZIP that people download: python scripts/build_download.py [output folder]"""

from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from configurable_rag import __version__  # noqa: E402

# Notes for the people who build the package, and a report about an old version.
LEFT_OUT = ("PROJECT_LOGIC.md", "WORK_PROGRESS.md", "decisions/", "docs/RAG_Workflow_Code_and_Audit.docx")
COPIES = {
    "examples/data/policy.md": "documents/example.md",
}


def build(folder: Path) -> Path:
    # Only files known to git: never a local .env, a database or a cache.
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True, text=True)
    files = {name: name for name in listed.stdout.split("\0") if name and not name.startswith(LEFT_OUT)}
    files.update({target: source for source, target in COPIES.items()})
    # The folder config, with everything switched off, ready to edit or to be replaced by the setup page.
    starter = "examples/starter/"
    files.update(
        {name.removeprefix(starter): name for name in list(files) if name.startswith(f"{starter}config/")}
    )
    top = f"configurable-rag-{__version__}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{top}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for target, source in sorted(files.items()):
            # A fixed time makes the same source give the same file.
            info = zipfile.ZipInfo(f"{top}/{target}", (2020, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            archive.writestr(info, (ROOT / source).read_bytes())
    return path


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"))
