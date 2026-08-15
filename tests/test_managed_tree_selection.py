"""Tests for ManagedTree's own selection helper."""

from cheznav.widgets.managed_tree import ManagedTree
from tests.conftest import make_entry


class _FakeNode:
    def __init__(self, data) -> None:
        self.data = data


def _tree_with_cursor(node: _FakeNode | None) -> ManagedTree:
    tree = ManagedTree.__new__(ManagedTree)
    tree._cursor_node = node
    return tree


class TestSelectedEntry:
    def test_none_when_no_cursor_node(self):
        assert _tree_with_cursor(None).selected_entry is None

    def test_none_for_non_entry_data(self):
        assert _tree_with_cursor(_FakeNode(".config")).selected_entry is None

    def test_returns_entry(self):
        entry = make_entry(".bashrc")
        assert _tree_with_cursor(_FakeNode(entry)).selected_entry is entry
