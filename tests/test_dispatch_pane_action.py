"""Regression tests for CheznavApp._dispatch_pane_action.

`Widget.run_action()` does not bubble to the App when the target widget lacks the
action method, so any action that moved onto ManagedTree/HomeTree must be routed there
explicitly by _dispatch_pane_action, or it silently no-ops.
"""

from unittest.mock import patch

from cheznav.main import CheznavApp
from cheznav.widgets.managed_tree import ManagedTree
from tests.conftest import make_entry, patch_chezmoi


async def test_preview_template_reaches_managed_tree():
    """preview_template doesn't start with 'managed_' but still lives on ManagedTree."""
    entry = make_entry(".bashrc", is_template=True)

    async def mock_managed():
        return [entry]

    hit = {}

    async def fake_action_preview_template(self):
        hit["called"] = True

    with (
        patch_chezmoi(managed=mock_managed),
        patch.object(ManagedTree, "action_preview_template", fake_action_preview_template),
    ):
        app = CheznavApp()
        async with app.run_test() as pilot:
            managed_tree = app.query_one(ManagedTree)
            managed_tree.focus()
            managed_tree.cursor_line = 0
            await pilot.pause()

            await app._dispatch_pane_action("preview_template")
            await pilot.pause()

    assert hit == {"called": True}


async def test_unmoved_managed_action_still_reaches_app():
    """managed_diff still lives on CheznavApp; the ManagedTree hasattr guard must fall through."""
    entry = make_entry(".bashrc")

    async def mock_managed():
        return [entry]

    hit = {}

    async def fake_action_managed_diff(self):
        hit["called"] = True

    with (
        patch_chezmoi(managed=mock_managed),
        patch.object(CheznavApp, "action_managed_diff", fake_action_managed_diff),
    ):
        app = CheznavApp()
        async with app.run_test() as pilot:
            managed_tree = app.query_one(ManagedTree)
            managed_tree.focus()
            managed_tree.cursor_line = 0
            await pilot.pause()

            await app._dispatch_pane_action("managed_diff")
            await pilot.pause()

    assert hit == {"called": True}
