import json
from unittest.mock import patch

import pytest

from brand_workshop.state import (
    MODEL,
    detect_project_context,
    env_value,
    get_accessible_mode,
    get_api_key,
    get_model,
    init_project,
)


@pytest.fixture(autouse=True)
def _clear_ambient_env(monkeypatch, tmp_path):
    """These tests must not be influenced by a real OPENROUTER_API_KEY/BRAND_MODEL/
    BRAND_ACCESSIBLE in the shell, or by an actual .env file sitting in the repo root
    (tests that want to exercise dotenv behavior patch DOTENV_FILE themselves, which
    takes precedence within their own `with` block)."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("BRAND_MODEL", raising=False)
    monkeypatch.delenv("BRAND_ACCESSIBLE", raising=False)
    monkeypatch.setattr("brand_workshop.state.DOTENV_FILE", tmp_path / "unused.env")


def test_reinitialize_cleans_up_stale_files(tmp_path):
    """P1: Reinitialize flow leaves stale phase files, so new project inherits old state.
    We need it to completely clear existing phase JSON files during init.
    """
    brand_dir = tmp_path / ".brand"
    brand_dir.mkdir()

    # Create some stale phase files
    stale_file = brand_dir / "00-spark.json"
    stale_file.write_text('{"status": "completed", "artifacts": {"test": 123}}')

    other_file = brand_dir / "01-discovery.json"
    other_file.write_text('{"status": "in_progress"}')

    with (
        patch("brand_workshop.state.BRAND_DIR", brand_dir),
        patch("brand_workshop.state.CONFIG_FILE", brand_dir / "config.json"),
        patch("brand_workshop.state.MANIFEST_FILE", brand_dir / "manifest.json"),
    ):
        # Re-initialize the project
        init_project("Test Project")

        # Verify the stale files are gone
        assert not stale_file.exists()
        assert not other_file.exists()

        # config and manifest should exist
        assert (brand_dir / "config.json").exists()
        assert (brand_dir / "manifest.json").exists()


def test_get_model_falls_back_then_reads_config(tmp_path):
    """get_model() should fall back to the default, then honor a configured model."""
    brand_dir = tmp_path / ".brand"
    brand_dir.mkdir()
    config_file = brand_dir / "config.json"
    config_file.write_text("{}")

    with (
        patch("brand_workshop.state.BRAND_DIR", brand_dir),
        patch("brand_workshop.state.CONFIG_FILE", config_file),
    ):
        assert get_model() == MODEL

        config_file.write_text(json.dumps({"model": "anthropic/claude-3.5-sonnet"}))
        assert get_model() == "anthropic/claude-3.5-sonnet"


def test_env_value_prefers_real_env_over_dotenv(tmp_path, monkeypatch):
    """A real environment variable must win over the same key in .env."""
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text("OPENROUTER_API_KEY=from-dotenv\n")

    with patch("brand_workshop.state.DOTENV_FILE", dotenv_file):
        assert env_value("OPENROUTER_API_KEY") == "from-dotenv"

        monkeypatch.setenv("OPENROUTER_API_KEY", "from-real-env")
        assert env_value("OPENROUTER_API_KEY") == "from-real-env"


def test_dotenv_parses_quotes_and_comments(tmp_path):
    """.env values may be quoted, and blank/comment lines are skipped."""
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text(
        "# a comment\n\nOPENROUTER_API_KEY=\"sk-abc123\"\nBRAND_MODEL='openai/gpt-4o'\n"
    )

    with patch("brand_workshop.state.DOTENV_FILE", dotenv_file):
        assert env_value("OPENROUTER_API_KEY") == "sk-abc123"
        assert env_value("BRAND_MODEL") == "openai/gpt-4o"


def test_dotenv_strips_trailing_inline_comments(tmp_path):
    """An unquoted value followed by '# ...' should not leak the comment into the value."""
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text(
        "BRAND_MODEL=anthropic/claude-3.5-sonnet  # my favorite\n"
        "OPENROUTER_API_KEY=sk-abc123 # inline note\n"
    )

    with patch("brand_workshop.state.DOTENV_FILE", dotenv_file):
        assert env_value("BRAND_MODEL") == "anthropic/claude-3.5-sonnet"
        assert env_value("OPENROUTER_API_KEY") == "sk-abc123"


def test_dotenv_preserves_hash_inside_quoted_values(tmp_path):
    """A quoted value's own '#' character must not be mistaken for a comment."""
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text('OPENROUTER_API_KEY="sk-abc#123"  # trailing comment\n')

    with patch("brand_workshop.state.DOTENV_FILE", dotenv_file):
        assert env_value("OPENROUTER_API_KEY") == "sk-abc#123"


def test_get_api_key_and_get_model_honor_dotenv_over_config(tmp_path):
    """.env should take priority over a stored config.json value."""
    brand_dir = tmp_path / ".brand"
    brand_dir.mkdir()
    config_file = brand_dir / "config.json"
    config_file.write_text(
        json.dumps(
            {
                "openrouter_api_key": "from-config",
                "model": "from-config-model",
            }
        )
    )
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text("OPENROUTER_API_KEY=from-dotenv\nBRAND_MODEL=from-dotenv-model\n")

    with (
        patch("brand_workshop.state.BRAND_DIR", brand_dir),
        patch("brand_workshop.state.CONFIG_FILE", config_file),
        patch("brand_workshop.state.DOTENV_FILE", dotenv_file),
    ):
        assert get_api_key() == "from-dotenv"
        assert get_model() == "from-dotenv-model"


def test_get_accessible_mode_falls_back_then_reads_config(tmp_path):
    """get_accessible_mode() defaults to off, then honors a configured value."""
    brand_dir = tmp_path / ".brand"
    brand_dir.mkdir()
    config_file = brand_dir / "config.json"
    config_file.write_text("{}")

    with (
        patch("brand_workshop.state.BRAND_DIR", brand_dir),
        patch("brand_workshop.state.CONFIG_FILE", config_file),
    ):
        assert get_accessible_mode() is False

        config_file.write_text(json.dumps({"accessible_mode": True}))
        assert get_accessible_mode() is True


def test_get_accessible_mode_env_overrides_config(tmp_path, monkeypatch):
    """A real BRAND_ACCESSIBLE env var should win over a stored config value."""
    brand_dir = tmp_path / ".brand"
    brand_dir.mkdir()
    config_file = brand_dir / "config.json"
    config_file.write_text(json.dumps({"accessible_mode": False}))

    with (
        patch("brand_workshop.state.BRAND_DIR", brand_dir),
        patch("brand_workshop.state.CONFIG_FILE", config_file),
    ):
        monkeypatch.setenv("BRAND_ACCESSIBLE", "yes")
        assert get_accessible_mode() is True

        monkeypatch.setenv("BRAND_ACCESSIBLE", "0")
        assert get_accessible_mode() is False


def test_detect_project_context_returns_none_when_nothing_found(tmp_path, monkeypatch):
    """A fresh brands/<name>/ folder has nothing to detect."""
    monkeypatch.chdir(tmp_path)
    assert detect_project_context() is None


def test_detect_project_context_reads_pyproject_toml(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "acme-widgets"\ndescription = "Widgets for the modern age"\n'
    )
    context = detect_project_context()
    assert "acme-widgets" in context
    assert "Widgets for the modern age" in context


def test_detect_project_context_reads_package_json(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "package.json").write_text(
        json.dumps({"name": "acme-app", "description": "A snappy little app"})
    )
    context = detect_project_context()
    assert "acme-app" in context
    assert "A snappy little app" in context


def test_detect_project_context_reads_readme_and_strips_title_and_badges(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "README.md").write_text(
        "# Acme Widgets\n\n"
        "[![Build Status](https://example.com/badge.svg)](https://example.com)\n\n"
        "Acme Widgets helps small teams ship widgets faster than ever before.\n"
    )
    context = detect_project_context()
    assert "Acme Widgets helps small teams ship widgets faster" in context
    assert "Build Status" not in context
    assert "# Acme Widgets" not in context
