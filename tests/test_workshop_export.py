from brand_workshop.export import (
    _brand_colors,
    _extract_swatches,
    _readable_text_color,
    build_html,
    build_markdown,
    phase_sections,
)
from brand_workshop.state import PHASES


def test_extract_swatches_finds_hex_codes_with_labels():
    value = {"primary": "#1A2B3C", "secondary": "Accent #ff8800 for CTAs"}
    swatches = _extract_swatches(value)
    hexes = [hexcode for _, hexcode in swatches]
    assert "#1A2B3C" in hexes
    assert "#ff8800" in hexes


def test_build_html_renders_swatch_for_color_system():
    sections = [
        {
            "phase_id": "03-identity",
            "name": "Identity",
            "artifacts": {"color_system": "Primary: #1A2B3C"},
            "completed": True,
        }
    ]
    html = build_html("Acme", sections)
    assert "#1A2B3C" in html
    assert "swatch-color" in html
    assert "Acme" in html


def test_brand_colors_picks_first_two_hex_and_falls_back_to_gray():
    assert _brand_colors("Primary: #1A2B3C. Secondary: #FF8800.") == ("#1A2B3C", "#FF8800")
    assert _brand_colors("no colors mentioned here") == ("#1a1a1a", "#666666")


def test_build_html_renders_live_components_for_color_system():
    sections = [
        {
            "phase_id": "03-identity",
            "name": "Identity",
            "artifacts": {"color_system": "Primary: #1A2B3C. Secondary: #FF8800."},
            "completed": True,
        }
    ]
    html = build_html("Acme", sections)
    assert "Live Components" in html
    assert "btn-primary" in html and "btn-secondary" in html and "btn-ghost" in html
    assert "--brand-primary: #1A2B3C" in html
    assert "--brand-secondary: #FF8800" in html
    assert "type-h1" in html


def test_readable_text_color_picks_dark_text_for_light_backgrounds():
    """P2 regression: a pale brand color (yellow, pale pink, light gray) must not
    get hardcoded white button text — that's unreadable."""
    assert _readable_text_color("#FFFF00") == "#1a1a1a"  # bright yellow
    assert _readable_text_color("#FFD1DC") == "#1a1a1a"  # pale pink
    assert _readable_text_color("#EEEEEE") == "#1a1a1a"  # light gray
    assert _readable_text_color("#1A2B3C") == "#ffffff"  # dark navy stays white-on-dark
    assert _readable_text_color("#000000") == "#ffffff"


def test_build_html_uses_dark_button_text_for_light_brand_colors():
    sections = [
        {
            "phase_id": "03-identity",
            "name": "Identity",
            "artifacts": {"color_system": "Primary: #FFFF00. Secondary: #FFD1DC."},
            "completed": True,
        }
    ]
    html = build_html("Acme", sections)
    assert "--brand-primary-text: #1a1a1a" in html
    assert "--brand-secondary-text: #1a1a1a" in html


def test_build_html_skips_live_components_without_color_system():
    sections = [
        {
            "phase_id": "00-spark",
            "name": "Spark",
            "artifacts": {"spark_statement": "A brand for X"},
            "completed": True,
        }
    ]
    html = build_html("Acme", sections)
    assert "Live Components" not in html


def test_build_html_marks_uncompleted_phase_as_draft():
    sections = [
        {
            "phase_id": "00-spark",
            "name": "Spark",
            "artifacts": {"spark_statement": "A brand for X"},
            "completed": False,
        }
    ]
    html = build_html("Acme", sections)
    assert "draft-tag" in html
    assert "Draft" in html


def test_build_markdown_keeps_existing_shape():
    sections = [
        {
            "phase_id": "00-spark",
            "name": "Spark",
            "artifacts": {"spark_statement": "A brand for X"},
            "completed": True,
        }
    ]
    md = build_markdown("Acme", sections)
    assert "# Acme — Brand Book" in md
    assert "## Phase 00 — Spark" in md
    assert "### Spark Statement" in md
    assert "A brand for X" in md
    assert "draft" not in md.lower()


def test_build_markdown_flags_draft_phase():
    sections = [
        {
            "phase_id": "00-spark",
            "name": "Spark",
            "artifacts": {"spark_statement": "A brand for X"},
            "completed": False,
        }
    ]
    md = build_markdown("Acme", sections)
    assert "draft" in md.lower()


def test_phase_sections_includes_drafts_and_skips_empty():
    """Phases with artifacts should be included even if the gate hasn't passed yet
    (e.g. reached via /force or a failed gate check) — only phases with no
    artifacts at all are skipped."""
    manifest = {"phases": {p["id"]: {"status": "locked"} for p in PHASES}}
    manifest["phases"]["00-spark"]["status"] = "completed"
    manifest["phases"]["01-discovery"]["status"] = "in_progress"
    manifest["phases"]["02-strategy"]["status"] = "in_progress"

    phase_data_by_id = {
        "00-spark": {"artifacts": {"spark_statement": "x"}},
        "01-discovery": {"artifacts": {"competitive_landscape": "y"}},  # gate not passed yet
        "02-strategy": {"artifacts": None},  # no artifacts extracted yet
    }

    sections = phase_sections(manifest, phase_data_by_id)

    assert [s["phase_id"] for s in sections] == ["00-spark", "01-discovery"]
    assert sections[0]["completed"] is True
    assert sections[1]["completed"] is False
