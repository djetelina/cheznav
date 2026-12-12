from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import ClassVar

from rich.text import Text
from textual.binding import Binding, BindingType
from textual.widgets import Tree

from cheznav import chezmoi
from cheznav.chezmoi import ManagedEntry
from cheznav.widgets.confirm import ConfirmScreen


@dataclass
class ExternalRoot:
    """Data attached to external root nodes."""

    target_path: str  # e.g. ".oh-my-zsh"
    ext_type: str  # e.g. "archive"
    url: str
    file_count: int
    diff_count: int = 0


class ManagedTree(Tree):
    ICON_NODE = ""
    ICON_NODE_EXPANDED = ""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter", "open_actions", "Context menu"),
        Binding("space", "toggle_node", "Toggle", show=False),
        Binding("j", "cursor_down", "Down", show=False),
        Binding("k", "cursor_up", "Up", show=False),
    ]

    async def action_open_actions(self) -> None:
        await self.app.run_action("open_actions")

    def action_toggle_node(self) -> None:
        if self.cursor_node:
            self.cursor_node.toggle()

    def action_managed_toggle(self) -> None:
        self.action_toggle_node()

    async def action_managed_apply(self) -> None:
        node = self.cursor_node

        if node and isinstance(node.data, ExternalRoot):
            ext = node.data
            target = str(Path.home() / ext.target_path)
            cmd = chezmoi.cmd_str("apply", "--force", target)

            def on_ext_confirm(confirmed: bool | None) -> None:
                if confirmed:
                    self.app.run_and_refresh(chezmoi.apply(target))

            self.app.push_screen(ConfirmScreen(f"Apply external ({ext.diff_count} outdated)", cmd), on_ext_confirm)
            return

        entry = self.selected_entry
        if entry is None:
            self.app.notify("Select a managed file first", severity="warning")
            return
        target = str(entry.target_absolute)
        cmd = chezmoi.cmd_str("apply", "--force", target)

        def on_confirm(confirmed: bool | None) -> None:
            if confirmed:
                self.app.run_and_refresh(chezmoi.apply(target))

        self.app.push_screen(ConfirmScreen("Apply file from source directory", cmd), on_confirm)

    def action_managed_edit(self) -> None:
        node = self.cursor_node
        if node and isinstance(node.data, Path):
            self.app.run_edit_path(node.data)
            return
        entry = self.selected_entry
        if entry is None:
            self.app.notify("Select a managed file first", severity="warning")
            return
        self.app.run_edit_path(entry.source_absolute)

    def action_managed_edit_local(self) -> None:
        entry = self.selected_entry
        if entry is None:
            self.app.notify("Select a managed file first", severity="warning")
            return
        self.app.run_edit_path(entry.target_absolute)

    async def action_preview_template(self) -> None:
        """Preview a template file rendered with current machine data."""
        source_path = None

        entry = self.selected_entry
        if entry and entry.is_template:
            source_path = str(entry.source_absolute)
        else:
            node = self.cursor_node
            if node and isinstance(node.data, Path) and node.data.name.endswith(".tmpl"):
                source_path = str(node.data)

        if source_path is None:
            self.app.notify("Select a template file", severity="warning")
            return
        try:
            content = await chezmoi.execute_template(source_path)
        except chezmoi.ChezmoiError as exc:
            self.app.notify(f"Template error: {exc}", severity="error")
            return
        if not content.strip():
            self.app.notify("Template produced empty output", severity="warning")
            return
        self.app.show_content(content)

    DEFAULT_CSS = """
    ManagedTree {
        height: 100%;
    }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__("Managed", **kwargs)
        self.show_root = False
        self.guide_depth = 4
        self.show_guides = True
        self.diff_paths: set[str] = set()
        self.git_dirty_paths: set[str] = set()
        self._auto_expanded: list = []

    def _theme_color(self, name: str) -> str:
        theme = self.app.current_theme
        return getattr(theme, name, name) if theme else name

    @property
    def selected_entry(self) -> ManagedEntry | None:
        """The ManagedEntry at the cursor, if any."""
        if self.cursor_node and isinstance(self.cursor_node.data, ManagedEntry):
            return self.cursor_node.data
        return None

    def _get_expanded_paths(self, node=None) -> set[str]:
        """Collect path keys of all expanded directory nodes."""
        if node is None:
            node = self.root
        expanded = set()
        for child in node.children:
            if child.children and child.is_expanded and isinstance(child.data, str):
                expanded.add(child.data)
                expanded.update(self._get_expanded_paths(child))
        return expanded

    async def load_entries(self, entries: list[ManagedEntry], restore_state: bool = False) -> None:
        # Save state before clearing
        expanded_keys: set[str] = set()
        if restore_state:
            expanded_keys = self._get_expanded_paths()

        self.clear()
        self.root.expand()

        dir_children: dict[str, set[str]] = defaultdict(set)
        file_map: dict[str, list[ManagedEntry]] = defaultdict(list)

        for entry in entries:
            parts = PurePosixPath(entry.target_relative).parts
            for i in range(len(parts) - 1):
                parent = "/".join(parts[:i]) if i > 0 else ""
                dir_children[parent].add(parts[i])
                child_path = "/".join(parts[: i + 1])
                dir_children.setdefault(child_path, set())
            parent = "/".join(parts[:-1])
            file_map[parent].append(entry)

        nodes: dict = {}
        self._build_level(self.root, "", dir_children, file_map, nodes)

        # Restore expanded state
        if restore_state:
            for key, node in nodes.items():
                if key in expanded_keys:
                    node.expand()

    def mark_diffs(self, diff_paths: set[str], git_dirty_paths: set[str] | None = None) -> None:
        """Update diff/git-dirty paths and rebuild labels."""
        self.diff_paths = diff_paths
        self.git_dirty_paths = git_dirty_paths or set()
        self._update_labels(self.root)
        self._update_external_diff_counts(diff_paths)

    def _update_labels(self, node) -> tuple[int, int]:
        """Update labels and return (diff_count, git_dirty_count) under this node."""
        total_diffs = 0
        total_dirty = 0
        for child in node.children:
            if isinstance(child.data, ManagedEntry):
                has_diff = child.data.target_relative in self.diff_paths
                git_dirty = child.data.target_relative in self.git_dirty_paths
                child.set_label(
                    self._make_label(
                        PurePosixPath(child.data.target_relative).name,
                        child.data,
                        has_diff,
                        git_dirty,
                    )
                )
                if has_diff:
                    total_diffs += 1
                if git_dirty:
                    total_dirty += 1
            elif isinstance(child.data, str) and child.children:
                child_diffs, child_dirty = self._update_labels(child)
                total_diffs += child_diffs
                total_dirty += child_dirty
                dirname = child.data.rsplit("/", 1)[-1] if "/" in child.data else child.data
                secondary = self._theme_color("secondary")
                label = Text()
                label.append(dirname, style=f"bold {secondary}")
                label.append("/", style=f"dim {secondary}")
                if child_diffs > 0:
                    label.append(f" ({child_diffs})", style=f"bold {self._theme_color('warning')}")
                if child_dirty > 0:
                    label.append(f" ({child_dirty} dirty)", style=f"bold {self._theme_color('accent')}")
                child.set_label(label)
            elif child.children:
                cd, cg = self._update_labels(child)
                total_diffs += cd
                total_dirty += cg
        return total_diffs, total_dirty

    def _update_external_diff_counts(self, diff_paths: set[str]) -> None:
        """Update external node labels with diff counts."""

        def _find_externals(node):
            for child in node.children:
                if isinstance(child.data, ExternalRoot):
                    yield child
                elif child.children:
                    yield from _find_externals(child)

        for child in _find_externals(self.root):
            ext = child.data
            count = sum(1 for p in diff_paths if p.startswith(ext.target_path))
            ext.diff_count = count

            label = Text()
            if count > 0:
                warn = self._theme_color("warning")
                label.append(f"{ext.target_path}/", style=f"bold {warn}")
                label.append(f" ⟳ {count} outdated", style=f"bold {warn}")
            else:
                secondary = self._theme_color("secondary")
                label.append(f"{ext.target_path}/", style=f"bold {secondary}")
                label.append(f" ({ext.file_count} files)", style="dim")
            child.set_label(label)

    def load_externals(self, external_entries: dict[str, list[ManagedEntry]], ext_config: dict[str, dict]) -> None:
        """Add external entries under an 'externals' section header."""
        if not any(external_entries.values()):
            return

        section = self.root.add(Text("externals", style="bold magenta"), expand=False)

        for ext_path, entries in external_entries.items():
            if not entries:
                continue
            config = ext_config.get(ext_path, {})

            ext_data = ExternalRoot(
                target_path=ext_path,
                ext_type=config.get("type", "unknown"),
                url=config.get("url", ""),
                file_count=len(entries),
            )

            label = Text()
            secondary = self._theme_color("secondary")
            label.append(f"{ext_path}/", style=f"bold {secondary}")
            label.append(f" ({len(entries)} files)", style="dim")

            section.add_leaf(label, data=ext_data)

    def load_metafiles(self, metafiles: list[Path], git_dirty_source_paths: set[str] | None = None) -> None:
        if not metafiles:
            return
        dirty = git_dirty_source_paths or set()
        src_dir = metafiles[0].parent if metafiles else None
        config_node = self.root.add(Text("chezmoi config", style="bold magenta"), expand=False)
        for item in metafiles:
            rel = str(item.relative_to(src_dir)) if src_dir else item.name
            if item.is_file():
                label = Text(item.name)
                if rel in dirty:
                    label.append(" 🔄", style=self._theme_color("accent"))
                config_node.add_leaf(label, data=item)
            elif item.is_dir():
                dir_label = Text()
                secondary = self._theme_color("secondary")
                dir_label.append(item.name, style=f"bold {secondary}")
                dir_label.append("/", style=f"dim {secondary}")
                dir_node = config_node.add(dir_label, expand=False)
                for child in sorted(item.rglob("*"), key=lambda p: p.name.lower()):
                    if child.is_file():
                        child_rel = str(child.relative_to(src_dir)) if src_dir else child.name
                        child_label = Text(str(child.relative_to(item)))
                        if child_rel in dirty:
                            child_label.append(" 🔄", style=self._theme_color("accent"))
                        dir_node.add_leaf(child_label, data=child)

    def _build_level(self, parent_node, path_key, dir_children, file_map, nodes) -> None:
        subdirs = sorted(dir_children.get(path_key, set()), key=str.lower)
        for dirname in subdirs:
            child_key = f"{path_key}/{dirname}" if path_key else dirname
            label = Text()
            secondary = self._theme_color("secondary")
            label.append(dirname, style=f"bold {secondary}")
            label.append("/", style=f"dim {secondary}")
            node = parent_node.add(label, data=child_key, expand=False)
            nodes[child_key] = node
            self._build_level(node, child_key, dir_children, file_map, nodes)

        files = sorted(file_map.get(path_key, []), key=lambda e: PurePosixPath(e.target_relative).name.lower())
        for entry in files:
            name = PurePosixPath(entry.target_relative).name
            has_diff = entry.target_relative in self.diff_paths
            git_dirty = entry.target_relative in self.git_dirty_paths
            label = self._make_label(name, entry, has_diff, git_dirty)
            parent_node.add_leaf(label, data=entry)

    def set_mirror(self, target_absolute: Path | None) -> None:
        """Move cursor to the node matching target_absolute, expanding parents as needed."""
        # Collapse previously auto-expanded nodes
        for node in reversed(self._auto_expanded):
            node.collapse()
        self._auto_expanded.clear()

        if target_absolute is None:
            return

        # Find matching node
        def _find(n):
            for child in n.children:
                if isinstance(child.data, ManagedEntry) and child.data.target_absolute == target_absolute:
                    return child
                if child.children:
                    result = _find(child)
                    if result:
                        return result
            return None

        node = _find(self.root)
        if node is None:
            return

        # Auto-expand collapsed parents
        parent = node.parent
        while parent and parent is not self.root:
            if not parent.is_expanded:
                parent.expand()
                self._auto_expanded.append(parent)
            parent = parent.parent

        self.select_node(node)

    def _make_label(self, name: str, entry: ManagedEntry, has_diff: bool = False, git_dirty: bool = False) -> Text:
        label = Text()
        if has_diff:
            label.append(name, style=self._theme_color("warning"))
        else:
            label.append(name)
        if git_dirty:
            label.append(" 🔄", style=self._theme_color("accent"))
        if entry.indicator_str:
            label.append(f" {entry.indicator_str}")
        return label
