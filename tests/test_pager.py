"""Regression tests: pager invocation must never go through a shell."""

import contextlib
import json
import os
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

from cheznav.main import CheznavApp

EVIL_NAME = "poc;touch${IFS}INJECTED"


@pytest.fixture
def fake_app():
    return SimpleNamespace(suspend=contextlib.nullcontext, _pager_argv=CheznavApp._pager_argv)


@pytest.fixture
def argv_pager(tmp_path, monkeypatch):
    """A PAGER script (with its own args) that records argv and stdin."""
    out = tmp_path / "argv.json"
    script = tmp_path / "pager.py"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        f"json.dump({{'argv': sys.argv[1:], 'stdin': None if sys.stdin.isatty() else sys.stdin.read()}}, open({str(out)!r}, 'w'))\n"
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PAGER", f"{script} -R --flag=x")
    return out


def test_show_file_does_not_inject(tmp_path, monkeypatch, fake_app, argv_pager):
    work = tmp_path / "work"
    work.mkdir()
    evil = work / EVIL_NAME
    evil.write_text("hi")
    monkeypatch.chdir(work)

    CheznavApp.show_file(fake_app, evil)

    assert not (work / "INJECTED").exists()
    assert json.loads(argv_pager.read_text())["argv"] == ["-R", "--flag=x", str(evil)]


def test_show_file_dash_path_not_an_option(tmp_path, monkeypatch, fake_app, argv_pager):
    monkeypatch.chdir(tmp_path)
    CheznavApp.show_file(fake_app, Path("-evil"))
    assert json.loads(argv_pager.read_text())["argv"][-1] == "./-evil"


def test_show_content_pipes_stdin_without_shell(monkeypatch, fake_app, argv_pager):
    CheznavApp.show_content(fake_app, "hello")
    data = json.loads(argv_pager.read_text())
    assert data["argv"] == ["-R", "--flag=x"]
    assert data["stdin"] == "hello"
