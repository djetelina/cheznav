"""Tests for HomeTree's own selection helpers."""

from pathlib import Path

from cheznav.widgets.home_tree import HomeTree


class _FakeData:
    def __init__(self, path: Path) -> None:
        self.path = path


class _FakeNode:
    def __init__(self, path: Path | None) -> None:
        self.data = _FakeData(path) if path is not None else None


def _tree_with_cursor(node: _FakeNode | None) -> HomeTree:
    tree = HomeTree.__new__(HomeTree)
    tree._cursor_node = node
    return tree


class TestCursorPath:
    def test_none_when_no_cursor_node(self):
        assert _tree_with_cursor(None).cursor_path is None

    def test_returns_dir_path(self, tmp_path):
        assert _tree_with_cursor(_FakeNode(tmp_path)).cursor_path == tmp_path


class TestSelectedPath:
    def test_none_for_directory(self, tmp_path):
        assert _tree_with_cursor(_FakeNode(tmp_path)).selected_path is None

    def test_returns_file_path(self, tmp_path):
        file_path = tmp_path / "file.txt"
        file_path.write_text("x")
        assert _tree_with_cursor(_FakeNode(file_path)).selected_path == file_path

    def test_none_when_no_cursor_node(self):
        assert _tree_with_cursor(None).selected_path is None
