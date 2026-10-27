import json

from typer.testing import CliRunner

from brand_workshop.cli import _slugify, app

runner = CliRunner()


def test_slugify_turns_name_into_safe_directory_name():
    assert _slugify("Acme Co") == "acme-co"
    assert _slugify("  Weird!!  Name??  ") == "weird-name"
    assert _slugify("") == "brand"


def test_init_creates_brand_under_brands_slug_directory(tmp_path, monkeypatch):
    """mkbrand init should land in ./brands/<slugified-name>/, not the cwd directly."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("BRAND_MODEL", raising=False)

    result = runner.invoke(
        app,
        [
            "init",
            "--name",
            "Acme Co",
            "--api-key",
            "test-key",
            "--model",
            "upstage/solar-pro-3:free",
            "--no-accessible",
        ],
    )

    assert result.exit_code == 0, result.output

    manifest_path = tmp_path / "brands" / "acme-co" / ".brand" / "manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text())
    assert manifest["project_name"] == "Acme Co"

    # Nothing should have been created directly in the cwd itself.
    assert not (tmp_path / ".brand").exists()


def test_init_here_creates_brand_directly_in_cwd(tmp_path, monkeypatch):
    """--here should skip the brands/<name>/ layout entirely, for embedding into
    an existing project directory the user is already inside."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("BRAND_MODEL", raising=False)

    result = runner.invoke(
        app,
        [
            "init",
            "--name",
            "Existing Project",
            "--api-key",
            "test-key",
            "--model",
            "upstage/solar-pro-3:free",
            "--no-accessible",
            "--here",
        ],
    )

    assert result.exit_code == 0, result.output

    manifest_path = tmp_path / ".brand" / "manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text())
    assert manifest["project_name"] == "Existing Project"

    # No brands/ subdirectory should have been created at all.
    assert not (tmp_path / "brands").exists()


def test_init_auto_creates_completed_rolling_fatties_example(tmp_path, monkeypatch):
    """--auto should need no API key/model and land a fully completed 9-phase
    example brand, so status/export/edit can be tried instantly."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("BRAND_MODEL", raising=False)

    result = runner.invoke(app, ["init", "--auto"])

    assert result.exit_code == 0, result.output

    brand_dir = tmp_path / "brands" / "rolling-fatties" / ".brand"
    manifest = json.loads((brand_dir / "manifest.json").read_text())
    assert manifest["project_name"] == "Rolling Fatties"
    assert all(p["status"] == "completed" for p in manifest["phases"].values())

    spark = json.loads((brand_dir / "00-spark.json").read_text())
    assert spark["gate_passed"] is True
    assert spark["artifacts"]["spark_statement"]

    living_brand = json.loads((brand_dir / "08-living-brand.json").read_text())
    assert living_brand["status"] == "completed"


def test_status_renders_plain_lines_in_accessible_mode(tmp_path, monkeypatch):
    """Accessible mode should print simple lines instead of a boxed Rich table."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("BRAND_MODEL", raising=False)
    monkeypatch.delenv("BRAND_ACCESSIBLE", raising=False)

    init_result = runner.invoke(
        app,
        [
            "init",
            "--name",
            "Acme Co",
            "--api-key",
            "test-key",
            "--model",
            "upstage/solar-pro-3:free",
            "--accessible",
        ],
    )
    assert init_result.exit_code == 0, init_result.output

    monkeypatch.chdir(tmp_path / "brands" / "acme-co")
    status_result = runner.invoke(app, ["status"])

    assert status_result.exit_code == 0, status_result.output
    assert "┏" not in status_result.output  # no Rich table box-drawing characters
    assert "00 Spark: unlocked" in status_result.output
