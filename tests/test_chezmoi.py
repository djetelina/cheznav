"""Tests for chezmoi module helpers."""

from unittest.mock import AsyncMock, patch

import pytest

from cheznav import chezmoi
from cheznav.chezmoi import (
    _parse_attributes,
    cmd_str,
    command_prefix,
    git_ahead_behind,
    git_status_porcelain,
    set_config_path,
    source_path,
)


class TestParseAttributes:
    def test_plain_file(self):
        attrs = _parse_attributes("dot_gitconfig")
        assert not attrs["is_encrypted"]
        assert not attrs["is_private"]
        assert not attrs["is_executable"]
        assert not attrs["is_template"]

    def test_encrypted(self):
        attrs = _parse_attributes("encrypted_private_dot_ssh/encrypted_private_key")
        assert attrs["is_encrypted"]
        assert attrs["is_private"]

    def test_private(self):
        attrs = _parse_attributes("private_dot_config/something")
        assert attrs["is_private"]
        assert not attrs["is_encrypted"]

    def test_executable(self):
        attrs = _parse_attributes("executable_dot_local/bin/myscript")
        assert attrs["is_executable"]

    def test_template(self):
        attrs = _parse_attributes("dot_gitconfig.tmpl")
        assert attrs["is_template"]

    def test_not_template_without_suffix(self):
        attrs = _parse_attributes("dot_gitconfig")
        assert not attrs["is_template"]

    def test_combined_attributes(self):
        attrs = _parse_attributes("encrypted_private_dot_config/secret.tmpl")
        assert attrs["is_encrypted"]
        assert attrs["is_private"]
        assert attrs["is_template"]
        assert not attrs["is_executable"]


def _mock_run_git(stdout: str, rc: int = 0):
    return patch("cheznav.chezmoi._run_git", new_callable=AsyncMock, return_value=(stdout, "", rc))


class TestGitStatusPorcelain:
    @pytest.mark.asyncio
    async def test_modified_file(self):
        with _mock_run_git(" M dot_bashrc\n"):
            result = await git_status_porcelain()
        assert result == [("M", "dot_bashrc")]

    @pytest.mark.asyncio
    async def test_multiple_statuses(self):
        with _mock_run_git("M  dot_bashrc\n?? new_file\n A dot_zshrc\n"):
            result = await git_status_porcelain()
        assert result == [("M", "dot_bashrc"), ("??", "new_file"), ("A", "dot_zshrc")]

    @pytest.mark.asyncio
    async def test_rename_uses_destination(self):
        with _mock_run_git("R  old_name -> new_name\n"):
            result = await git_status_porcelain()
        assert result == [("R", "new_name")]

    @pytest.mark.asyncio
    async def test_empty_output(self):
        with _mock_run_git(""):
            result = await git_status_porcelain()
        assert result == []

    @pytest.mark.asyncio
    async def test_short_line_skipped(self):
        with _mock_run_git("XY\n"):
            result = await git_status_porcelain()
        assert result == []

    @pytest.mark.asyncio
    async def test_failure_returns_empty(self):
        with _mock_run_git("", rc=1):
            result = await git_status_porcelain()
        assert result == []


class TestGitAheadBehind:
    @pytest.mark.asyncio
    async def test_normal(self):
        with _mock_run_git("3\t1\n"):
            result = await git_ahead_behind()
        assert result == (3, 1)

    @pytest.mark.asyncio
    async def test_zero(self):
        with _mock_run_git("0\t0\n"):
            result = await git_ahead_behind()
        assert result == (0, 0)

    @pytest.mark.asyncio
    async def test_failure_returns_zero(self):
        with _mock_run_git("", rc=128):
            result = await git_ahead_behind()
        assert result == (0, 0)

    @pytest.mark.asyncio
    async def test_non_integer_returns_zero(self):
        with _mock_run_git("abc def\n"):
            result = await git_ahead_behind()
        assert result == (0, 0)

    @pytest.mark.asyncio
    async def test_unexpected_format_returns_zero(self):
        with _mock_run_git("just_one_token\n"):
            result = await git_ahead_behind()
        assert result == (0, 0)

    @pytest.mark.asyncio
    async def test_empty_output_returns_zero(self):
        with _mock_run_git("\n"):
            result = await git_ahead_behind()
        assert result == (0, 0)


class TestCommandPrefix:
    def teardown_method(self):
        set_config_path(None)

    def test_default_prefix_without_custom_config(self):
        set_config_path(None)
        assert command_prefix() == ["chezmoi"]

    def test_prefix_with_custom_config(self):
        set_config_path("/tmp/chezmoi-work.toml")
        assert command_prefix() == ["chezmoi", "--config", "/tmp/chezmoi-work.toml"]

    def test_blank_config_clears_prefix(self):
        set_config_path("   ")
        assert command_prefix() == ["chezmoi"]


class TestSourcePathCache:
    def teardown_method(self):
        set_config_path(None)

    @pytest.mark.asyncio
    async def test_cache_invalidated_when_config_changes(self):
        expected_calls_after_config_change = 2
        with patch("cheznav.chezmoi._run", new_callable=AsyncMock) as mock_run:
            mock_run.side_effect = [
                ("/source/default\n", "", 0),
                ("/source/work\n", "", 0),
            ]

            set_config_path(None)
            first = await source_path()
            second = await source_path()
            assert str(first) == "/source/default"
            assert str(second) == "/source/default"
            assert mock_run.await_count == 1

            set_config_path("/tmp/work.toml")
            third = await source_path()
            assert str(third) == "/source/work"
            assert mock_run.await_count == expected_calls_after_config_change


class TestCmdStr:
    def teardown_method(self):
        set_config_path(None)

    def test_cmd_str_joins_prefix_and_args(self):
        with patch.object(chezmoi, "command_prefix", return_value=["chezmoi"]):
            assert cmd_str("add", "--recursive", "/home/test/.bashrc") == "chezmoi add --recursive /home/test/.bashrc"

    def test_cmd_str_includes_config_flag(self):
        with patch.object(chezmoi, "command_prefix", return_value=["chezmoi", "--config", "/tmp/cfg.toml"]):
            assert cmd_str("apply") == "chezmoi --config /tmp/cfg.toml apply"


class TestAddFlagArgs:
    def test_enabled_flags_become_args(self):
        assert chezmoi.add_flag_args(encrypt=True, template=False, exact=True) == ["--encrypt", "--exact"]

    def test_recursive_on_is_chezmoi_default(self):
        assert chezmoi.add_flag_args(recursive=True) == []

    def test_recursive_off_is_explicit(self):
        assert chezmoi.add_flag_args(recursive=False) == ["--recursive=false"]
