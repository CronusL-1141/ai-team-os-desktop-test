"""Archived desktop fixture works with a legacy Windows stdout code page."""

import os
import sys
from types import SimpleNamespace

from integration import desktop_release_fixture
from testlib import git, home_env

# Model a Windows pipe whose legacy encoding applies outside explicit UTF-8 mode.
_CP1252_PIPE = """
import subprocess, sys
argv = sys.argv[1:]
code = argv.index("-c") + 1
argv[code] = (
    "import sys\\n"
    "if not sys.flags.utf8_mode:\\n"
    "    sys.stdout.reconfigure(encoding='cp1252', errors='strict')\\n"
    + argv[code]
)
raise SystemExit(subprocess.run(argv).returncode)
"""


def test_archived_release_registers_unicode_paths_through_cp1252_pipe(tmp_path, monkeypatch):
    repository = tmp_path / "release"
    for relative, contents in {
        "install.py": "",
        "pyproject.toml": '[project]\nname = "ai-team-os"\nversion = "0.0.1"\n',
        "scripts/codex_adapter.py": "",
        "scripts/codex_runtime.py": "",
        "plugin/marker": "",
        "src/aiteam/__init__.py": "",
    }.items():
        path = repository / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
    git(repository, "init")
    git(repository, "add", ".")
    git(repository, "commit", "-m", "Fixture release")
    git(repository, "tag", "v0.0.1")
    monkeypatch.setattr(desktop_release_fixture, "REPOSITORY", repository)

    home = tmp_path / "本机 用户"
    home.mkdir()
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "COMSPEC") if key in os.environ}
    # Keep the isolated child out of the C locale's automatic UTF-8 mode.
    locale = "en_US.UTF-8" if sys.platform == "darwin" else "C.UTF-8"
    env.update(home_env(home), APPDATA=str(home), PYTHONUTF8="1", LC_ALL=locale)
    prefix = [sys.executable, "-I", "-S", "-B", "-c", _CP1252_PIPE]
    program = SimpleNamespace(home=home, work=tmp_path, env=env, prefix=prefix)

    release = desktop_release_fixture.archive_release(program, "v0.0.1")

    assert release.source == home / "发布源码"
    (registration,) = home.rglob("_editable_impl_ai_team_os.pth")
    assert registration.read_text(encoding="utf-8").splitlines() == [str(release.source / "src")]
