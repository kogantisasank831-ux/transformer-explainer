"""Set up and run Configurable RAG from this folder, with nothing installed but Python.

python3 start.py               use the downloaded settings, install what they need, start the databases, test everything
python3 start.py tables        list the tables of your business databases, for config/queries.yaml
python3 start.py ask "..."     run any rag command; see python3 start.py --help
"""

import os
import re
import shutil
import subprocess
import sys
import venv
import webbrowser
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV, VENV = HERE / ".env", HERE / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
# Browsers do not like names that start with a dot.
DOWNLOADED = ("env", "env.txt", "_env", "_.env", ".env.txt", "_env.txt")
TESTED = ("-c", HERE / "constraints-tested.txt")
# That file does not cover these.
UNTESTED = {"documents", "vision", "local-models", "tokenizers"}


def stop(message: str) -> None:
    sys.exit(f"\n{message}")


def run(*command: object) -> None:
    try:
        done = subprocess.run([str(part) for part in command], cwd=HERE)
    except KeyboardInterrupt:  # Ctrl+C ends serve and chat
        sys.exit(130)
    if done.returncode:
        sys.exit(done.returncode)


def local_password(text: str) -> str:
    found = re.search(r"^LOCAL_(?:POSTGRES|MARIADB)_PASSWORD=(.+)$", text, re.MULTILINE)
    return found[1].strip() if found else ""


def find_settings() -> None:
    """Put the files of rag-settings.zip in their places. Some browsers unpack it to a folder by themselves."""
    # A browser names a second download "rag-settings (1).zip".
    found = [path for path in HERE.glob("rag-settings*") if path.suffix == ".zip" or path.is_dir()]
    if len(found) > 1:
        stop(f"Keep only the newest of these: {', '.join(sorted(path.name for path in found))}")
    if not found:
        return
    source, texts = found[0], {}
    if source.is_dir():
        for path in (source / ".env", *source.glob("config/*.yaml")):
            if path.is_file():
                texts[path.relative_to(source).as_posix()] = path.read_text(encoding="utf-8")
    else:
        try:
            with zipfile.ZipFile(source) as archive:
                texts = {name: archive.read(name).decode("utf-8") for name in archive.namelist()}
        except (zipfile.BadZipFile, UnicodeDecodeError):
            stop(f"{source.name} cannot be read. Download it again from setup.html.")
    if ".env" not in texts or not all(
        name == ".env" or re.fullmatch(r"config/[a-z]+\.yaml", name) for name in texts
    ):
        stop(f"{source.name} is not from the setup page. Please move it out of this folder.")
    for name, text in texts.items():
        if name == ".env":
            (HERE / "env.txt").write_text(text, encoding="utf-8")  # find_env() does the rest
            continue
        path, old = HERE / name, HERE / "config.old" / Path(name).name
        if path.is_file() and path.read_text(encoding="utf-8-sig") != text:
            old.parent.mkdir(exist_ok=True)
            old.unlink(missing_ok=True)
            path.rename(old)
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
    # It holds passwords, so it must not stay.
    if source.is_dir():
        for name in texts:
            (source / name).unlink()
        for folder in (source / "config", source):
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
    else:
        source.unlink()
    print(f"Using the settings from {source.name}. Files that changed are in config.old.")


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
        stop(f"Choose your settings first: open {page} in a browser, then save the download in this folder.")


def install_base() -> tuple[object, ...]:
    """The package without extras, for reading the settings. Returns the pip command."""
    find_settings()
    find_env()
    if not PYTHON.exists():
        print("Creating .venv ...", file=sys.stderr)
        venv.create(VENV, with_pip=True)
    pip = (PYTHON, "-m", "pip", "install", "--quiet", "--disable-pip-version-check")
    print("Installing ...", file=sys.stderr)
    run(*pip, *TESTED, "-e", HERE)
    return pip


def show_tables(*more: str) -> None:
    """Works before the settings are complete, because they need this list."""
    run(*install_base(), *TESTED, "-e", f"{HERE}[mysql,live]")
    run(PYTHON, "-m", "configurable_rag.cli", "tables", *more)


def set_up() -> None:
    pip = install_base()
    needed = subprocess.run(
        [str(PYTHON), "-m", "configurable_rag.cli", "extras"], cwd=HERE, stdout=subprocess.PIPE
    )
    if needed.returncode:
        stop(
            "Correct the settings in config or .env, or make them again with setup.html. Then run start.py again."
        )
    extras = needed.stdout.decode().strip()
    if extras:
        print(f"Installing {extras.replace(',', ', ')} ...")
        run(*pip, *(() if UNTESTED & set(extras.split(",")) else TESTED), "-e", f"{HERE}[{extras}]")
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
    elif sys.argv[1] == "tables":
        show_tables(*sys.argv[2:])
    elif not PYTHON.exists():
        stop("Run start.py without anything after it first.")
    else:
        run(PYTHON, "-m", "configurable_rag.cli", *sys.argv[1:])
