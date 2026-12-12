# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.0] - 2026-12-12

### Added

- New `cheznav info` subcommand for quickly diagnosing your setup. It prints the cheznav and chezmoi versions, whether chezmoi is installed, the detected chezmoi config file, and whether a source directory is initialized. It runs non-interactively (never launches the TUI), which also gives packagers a real command to smoke-test the install against.
- Refresh on demand: press `R` (or pick "Refresh" in the `:` command palette) to re-read chezmoi state after changing files outside cheznav, such as `chezmoi apply` in another terminal or a `git checkout` in the source directory (#12)
- New "Diff all" command in the `:` palette shows the full `chezmoi diff` for every drifted file in your pager, instead of one file at a time (#15). Externals are left out, since they are managed separately
- Adding a directory now offers the file options too (Encrypt, Template, Autotemplate, Create), so `chezmoi add --encrypt --recursive <dir>` is possible from the TUI. The unused "New" option was removed from the add dialog (#10)

### Changed

- The managed-pane apply confirmation is now titled "Apply file from source directory" so it is clear the file is written from the chezmoi source to your home directory (#11)
- The in-app help screen (`?`) now lists the `a`, `e`, `i` and `x` shortcuts, with `i` (ignore) and `x` (forget) grouped under "Affects the whole repository" since they change the ignore list and the managed set rather than a single file (#13)

### Security

- Fixed a shell command injection when viewing a file with `v`. The file path was interpolated unquoted into a shell command, so a filename containing shell metacharacters (for example in an extracted archive under `$HOME` or a cloned dotfiles repo) could run arbitrary commands as the user. `$PAGER` is now parsed with `shlex` and the path is passed as a single argument, with no shell involved. Affects 0.2.0 and 0.3.0.

## [0.3.0] - 2026-06-15

### Added

- Auto-detect Textual theme from GTK settings (TEXTUAL_THEME env, GTK_THEME env, gtk-4.0/gtk-3.0 settings.ini)
- Prefix matching for Catppuccin and Rose Pine GTK theme variants
- New `--chezmoi-config PATH` CLI option to run cheznav with a custom chezmoi config file

### Changed

- All hardcoded colors replaced with theme-aware variables for cross-theme support
- Unified background color across header, tabs, and tree panes

### Fixed

- Vim-style `j`/`k` keys now navigate the trees (advertised in the help screen but never bound)
- Help screen keybindings corrected (directory expand/collapse is `Space`, and `←`/`→` switch panes)
- `d` (diff) no longer just flickers when no pager is configured — falls back to a blocking pager (`less -R`, or `more` where `less` is unavailable) so the diff is actually shown ([#3](https://github.com/djetelina/cheznav/issues/3))
- Help screen "Diff View" section corrected to describe the actual `d` shortcut (the in-app pane view it described never existed)

## [0.2.0] - 2026-04-10

### Added

- Git status indicators: header shows uncommitted/ahead/behind counts, files with uncommitted source changes marked with 🔄
- Non-blocking git fetch on startup for accurate ahead/behind tracking

### Changed

- Diff view replaced with external `chezmoi diff` (respects chezmoi's `diff.command` and `diff.pager` config)
- File/content viewing now uses `$PAGER` (falls back to `less`) instead of built-in viewer

### Removed

- Built-in side-by-side diff viewer
- Accept left/right actions from diff view
- Built-in content viewer (syntax-highlighted inline view)

## [0.1.1] - 2026-04-07

### Changed

- Remove dead code, unused imports, and unnecessary dependency

## [0.1.0] - 2026-04-02

### Added

- Dual-pane TUI: local home directory (left) and chezmoi-managed files (right)
- Cross-tree highlighting with auto-expand/collapse
- Context menus with keyboard shortcuts for all actions
- Side-by-side diff view with accept left/right
- Flag picker for `chezmoi add` (recursive, exact, encrypt, template, etc.)
- Attribute picker for `chezmoi chattr` (pre-filled from current state)
- Command palette: update, template data, doctor, dump-config
- Support for encrypted files, templates, executables, symlinks, directories
- Externals section with outdated count and apply
- Chezmoi config files and run scripts in managed pane
- Template preview via `execute-template`
- Dry-run mode (`--dry-run` / `-n`)
