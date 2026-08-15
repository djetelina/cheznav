"""Exhaustive test that every action string emitted by the action-menu builders
resolves to a real `action_*` callable somewhere: HomeTree, ManagedTree, or CheznavApp.

This is the regression test for a defect class this refactor hit three times: an
action_* method moved off CheznavApp onto HomeTree/ManagedTree without updating
`CheznavApp._dispatch_pane_action`'s routing, so `self.run_action(action)` (which does
NOT bubble to the focused widget) silently no-oped it. By collecting every action
string the builders can actually emit and asserting each one resolves against at least
one of the three objects, this test would have caught:
  - the `preview_template` dispatch regression (it doesn't share the `managed_` prefix)
  - the non-bubbling bug when an action moved off the App
  - the blanket-prefix bug (guarding by prefix alone, not `hasattr`)
"""

from pathlib import Path

from cheznav.main import CheznavApp
from cheznav.widgets.action_menu import build_home_actions, build_managed_actions
from cheznav.widgets.home_tree import HomeTree
from cheznav.widgets.managed_tree import ExternalRoot, ManagedTree
from tests.conftest import make_entry

# The builders currently emit ~17 distinct action strings; this is a floor, not an
# exact count, so the test can't trivially pass having exercised nothing.
MIN_EXPECTED_ACTIONS = 10


def _bare(cls):
    """Construct a bare instance without running __init__ (mirrors test_home_tree.py /
    test_managed_tree_selection.py) — we only need attribute presence, not a live widget."""
    return cls.__new__(cls)


def _collect_home_actions() -> set[str]:
    actions: set[str] = set()

    home_file = Path.home() / "new_file"
    home_dir = Path.home() / "somedir"
    managed_file = Path.home() / ".bashrc"

    cases = [
        (None, False, False, False, False),
        (home_file, False, False, False, False),  # unmanaged file
        (home_dir, False, False, True, False),  # directory, collapsed
        (home_dir, False, False, True, True),  # directory, expanded
        (managed_file, True, False, False, False),  # managed file, no diff
        (managed_file, True, True, False, False),  # managed file, with diff
    ]
    for path, is_managed, has_diff, is_dir, is_expanded in cases:
        _title, items = build_home_actions(path, is_managed, has_diff, is_dir=is_dir, is_expanded=is_expanded)
        actions.update(item.action for item in items)
    return actions


def _collect_managed_actions() -> set[str]:
    actions: set[str] = set()

    plain_entry = make_entry(".bashrc")
    template_entry = make_entry(".template.tmpl", is_template=True)
    ext_with_diffs = ExternalRoot(target_path=".oh-my-zsh", ext_type="archive", url="https://example.com", file_count=100, diff_count=5)
    ext_no_diffs = ExternalRoot(target_path=".oh-my-zsh", ext_type="archive", url="https://example.com", file_count=100, diff_count=0)
    metafile = Path("/source/.chezmoiignore")
    template_metafile = Path("/source/dot_bashrc.tmpl")
    chezmoi_init_metafile = Path("/source/.chezmoi.yaml.tmpl")
    directory_node = ".config/nvim"

    cases = [
        (None, False, False),
        (plain_entry, False, False),
        (plain_entry, True, False),
        (template_entry, False, False),
        (ext_with_diffs, False, False),
        (ext_no_diffs, False, False),
        (metafile, False, False),
        (template_metafile, False, False),
        (chezmoi_init_metafile, False, False),
        (directory_node, False, False),
        (directory_node, False, True),
    ]
    for node_data, has_diff, is_expanded in cases:
        _title, items = build_managed_actions(node_data, has_diff, is_expanded=is_expanded)
        actions.update(item.action for item in items)
    return actions


class TestAllActionsResolve:
    def test_every_emitted_action_resolves_to_a_real_callable(self):
        home_tree = _bare(HomeTree)
        managed_tree = _bare(ManagedTree)
        app = _bare(CheznavApp)

        all_actions = _collect_home_actions() | _collect_managed_actions()

        # Sanity check: the builders must actually emit a nontrivial set of actions,
        # otherwise this test would trivially pass having exercised nothing.
        assert len(all_actions) >= MIN_EXPECTED_ACTIONS

        def resolves(action: str) -> bool:
            name = f"action_{action}"
            return hasattr(home_tree, name) or hasattr(managed_tree, name) or hasattr(app, name)

        unresolved = [action for action in sorted(all_actions) if not resolves(action)]
        assert unresolved == [], f"Actions with no matching action_* method anywhere: {unresolved}"
