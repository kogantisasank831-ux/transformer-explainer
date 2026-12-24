"""Set up and run Configurable RAG from this folder, with nothing installed but Python.

python3 start.py               install what .env needs, start its databases, test every connection
python3 start.py ask "..."     run any rag command; see python3 start.py --help
"""

import os
import re
import shutil
import subprocess
import sys
import venv
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV, VENV = HERE / ".env", HERE / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
# Browsers do not like names that start with a dot.
DOWNLOADED = ("env", "env.txt", "_env", "_.env", ".env.txt", "_env.txt")
# constraints-tested.txt does not cover these.
UNTESTED = {"documents", "vision", "local-models", "tokenizers"}


def stop(message: str) -> None:
    sys.exit(f"\n{message}")


def run(*command: object) -> None:
    done = subprocess.run([str(part) for part in command], cwd=HERE)
    if done.returncode:
        sys.exit(done.returncode)


def local_password(text: str) -> str:
    found = re.search(r"^LOCAL_(?:POSTGRES|MARIADB)_PASSWORD=(.+)$", text, re.MULTILINE)
    return found[1].strip() if found else ""


def find_env() -> None:
    """Give a newly downloaded file its real name."""
    found = [HERE / name for name in DOWNLOADED if (HERE / name).is_file()]
    if len(found) > 1:
        stop(f"Keep only one of these files: {', '.join(path.name for path in found)}")
    if found:
        text = found[0].read_text(encoding="utf-8-sig")
        if "RAG_" not in text:
            stop(f"{found[0].name} is not a file from the setup page. Please move it out of this folder.")
        if ENV.exists():
            old, backup = ENV.read_text(encoding="utf-8-sig"), HERE / ".env.old"
            # The database in Docker keeps the password it was created with.
            if local_password(old) and local_password(text):
                text = text.replace(local_password(text), local_password(old))
            backup.unlink(missing_ok=True)
            ENV.rename(backup)
            print(f"Using {found[0].name} as .env. The earlier one is now .env.old.")
        ENV.write_text(text, encoding="utf-8")
        ENV.chmod(0o600)
        found[0].unlink()
    if not ENV.exists():
        page = HERE / "setup.html"
        webbrowser.open(page.as_uri())
        stop(f"Create your .env file first: open {page} in a browser, then save the file in this folder.")


def set_up() -> None:
    find_env()
    if not PYTHON.exists():
        print("Creating .venv ...")
        venv.create(VENV, with_pip=True)
    pip = (PYTHON, "-m", "pip", "install", "--quiet", "--disable-pip-version-check")
    print("Installing ...")
    tested = ("-c", HERE / "constraints-tested.txt")
    run(*pip, *tested, "-e", HERE)
    needed = subprocess.run(
        [str(PYTHON), "-m", "configurable_rag.cli", "extras"], cwd=HERE, stdout=subprocess.PIPE
    )
    if needed.returncode:
        stop("Correct .env, or create it again with setup.html. Then run start.py again.")
    extras = needed.stdout.decode().strip()
    if extras:
        print(f"Installing {extras.replace(',', ', ')} ...")
        run(*pip, *(() if UNTESTED & set(extras.split(",")) else tested), "-e", f"{HERE}[{extras}]")
    if re.search(r"^COMPOSE_PROFILES=.", ENV.read_text(encoding="utf-8-sig"), re.MULTILINE):
        if not shutil.which("docker"):
            stop("Docker is not installed. Install it, or choose your own server in setup.html.")
        print("Starting the databases ...")
        run("docker", "compose", "up", "-d", "--wait")
    run(PYTHON, "-m", "configurable_rag.cli", "check")
    run(PYTHON, "-m", "configurable_rag.cli", "init")
    print("\nReady. Next: add your files if you use any, and ask. The commands are in START_HERE.md.")


if __name__ == "__main__":
    if not (3, 12) <= sys.version_info[:2] < (3, 14):
        stop(f"This needs Python 3.12 or 3.13. You have {sys.version.split()[0]}.")
    if len(sys.argv) == 1:
        set_up()
    elif not PYTHON.exists():
        stop("Run start.py without anything after it first.")
    else:
        run(PYTHON, "-m", "configurable_rag.cli", *sys.argv[1:])
