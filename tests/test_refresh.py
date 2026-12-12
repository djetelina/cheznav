"""On-demand refresh: `R` and the palette's "Refresh" re-read chezmoi state (#12)."""

from cheznav.main import CheznavApp
from cheznav.widgets.action_menu import CommandPalette
from tests.conftest import make_entry, patch_chezmoi, settle


def test_palette_offers_refresh_and_it_resolves():
    actions = {item.action for item in CommandPalette._make_commands()}
    assert "cmd_refresh" in actions
    assert hasattr(CheznavApp, "action_cmd_refresh")


async def test_r_key_refetches_managed_entries():
    calls = {"managed": 0}
    entry = make_entry(".bashrc")

    async def counting_managed():
        calls["managed"] += 1
        return [entry]

    with patch_chezmoi(managed=counting_managed):
        app = CheznavApp()
        async with app.run_test() as pilot:
            await settle(pilot)
            before = calls["managed"]
            await pilot.press("R")
            await settle(pilot)
            assert calls["managed"] > before
