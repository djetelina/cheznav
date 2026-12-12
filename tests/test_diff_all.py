"""Palette "Diff all" runs a target-less `chezmoi diff` in a pager (#15)."""

import contextlib
from types import SimpleNamespace
from unittest.mock import patch

from cheznav.main import CheznavApp
from cheznav.widgets.action_menu import CommandPalette


def test_palette_offers_diff_all_and_it_resolves():
    assert "cmd_diff_all" in {item.action for item in CommandPalette._make_commands()}
    assert hasattr(CheznavApp, "action_cmd_diff_all")


def _fake_app():
    return SimpleNamespace(suspend=contextlib.nullcontext, _show_chezmoi_diff=None)


def test_diff_all_has_no_target_and_skips_externals():
    app = SimpleNamespace(suspend=contextlib.nullcontext, _show_chezmoi_diff=lambda *a: CheznavApp._show_chezmoi_diff(app, *a))
    with patch("cheznav.main.subprocess.run") as run:
        CheznavApp.action_cmd_diff_all(app)
    assert run.call_args.args[0][-2:] == ["diff", "--exclude=externals"]


def test_single_file_diff_still_passes_target():
    app = _fake_app()
    with patch("cheznav.main.subprocess.run") as run:
        CheznavApp._show_chezmoi_diff(app, "/home/test/.bashrc")
    assert run.call_args.args[0][-2:] == ["diff", "/home/test/.bashrc"]
