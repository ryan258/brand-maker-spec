"""State management for .brand/ directory."""

import json
import os
import tomllib
from datetime import UTC, datetime
from pathlib import Path

BRAND_DIR = Path(".brand")
CONFIG_FILE = BRAND_DIR / "config.json"
MANIFEST_FILE = BRAND_DIR / "manifest.json"
DOTENV_FILE = Path(".env")

MODEL = "upstage/solar-pro-3:free"
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"

# Curated OpenRouter model choices offered at `mkbrand init`. Users can also type
# any other OpenRouter model id directly — this is just a fast-path menu.
CURATED_MODELS = [
    ("upstage/solar-pro-3:free", "Free — current default"),
    ("anthropic/claude-3.5-sonnet", "Paid — strongest reasoning"),
    ("openai/gpt-4o", "Paid — strong all-rounder"),
    ("google/gemini-pro-1.5", "Paid — large context window"),
    ("deepseek/deepseek-chat", "Paid — budget-friendly"),
]

PHASES = [
    {"id": "00-spark", "name": "Spark", "subcommand": "spark", "alias": "s"},
    {"id": "01-discovery", "name": "Discovery", "subcommand": "discovery", "alias": "d"},
    {"id": "02-strategy", "name": "Strategy", "subcommand": "strategy", "alias": "st"},
    {"id": "03-identity", "name": "Identity", "subcommand": "identity", "alias": "i"},
    {"id": "04-language", "name": "Language", "subcommand": "language", "alias": "l"},
    {"id": "05-expression", "name": "Expression", "subcommand": "expression", "alias": "e"},
    {"id": "06-system", "name": "System", "subcommand": "system", "alias": "sy"},
    {"id": "07-launch", "name": "Launch", "subcommand": "launch", "alias": "la"},
    {"id": "08-living-brand", "name": "Living Brand", "subcommand": "living-brand", "alias": "lb"},
]

SUBCOMMAND_TO_PHASE = {p["subcommand"]: p for p in PHASES}
PHASE_ID_TO_PHASE = {p["id"]: p for p in PHASES}


def ensure_brand_dir() -> bool:
    """Check if .brand/ directory exists."""
    return BRAND_DIR.is_dir()


def load_config() -> dict:
    """Read config.json."""
    if not CONFIG_FILE.exists():
        return {}
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_config(config: dict) -> None:
    """Write config.json."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)


def load_manifest() -> dict:
    """Read manifest.json."""
    with open(MANIFEST_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_manifest(manifest: dict) -> None:
    """Write manifest.json."""
    with open(MANIFEST_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)


def phase_file(phase_id: str) -> Path:
    """Return the path to a phase JSON file."""
    return BRAND_DIR / f"{phase_id}.json"


def load_phase(phase_id: str) -> dict | None:
    """Read a phase JSON file, or None if it doesn't exist."""
    path = phase_file(phase_id)
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_phase(phase_id: str, data: dict) -> None:
    """Write a phase JSON file."""
    with open(phase_file(phase_id), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def init_project(
    name: str,
    api_key: str | None = None,
    model: str | None = None,
    accessible: bool = False,
) -> None:
    """Create .brand/ directory with config and manifest."""
    BRAND_DIR.mkdir(exist_ok=True)

    config = {"default_base_url": DEFAULT_BASE_URL}
    if api_key:
        config["openrouter_api_key"] = api_key
    if model:
        config["model"] = model
    if accessible:
        config["accessible_mode"] = True
    save_config(config)

    now = datetime.now(UTC).isoformat()
    phases = {}
    for i, p in enumerate(PHASES):
        # Clear out any stale phase files from previous initializations
        pf = phase_file(p["id"])
        if pf.exists():
            pf.unlink()

        if i == 0:
            phases[p["id"]] = {"status": "unlocked"}
        else:
            phases[p["id"]] = {"status": "locked"}

    manifest = {
        "project_name": name,
        "created_at": now,
        "phases": phases,
    }
    save_manifest(manifest)


def get_phase_status(phase_id: str) -> str:
    """Return the status of a phase from the manifest."""
    manifest = load_manifest()
    return manifest["phases"][phase_id]["status"]


def set_phase_status(phase_id: str, status: str, **extra) -> None:
    """Update a phase's status in the manifest."""
    manifest = load_manifest()
    manifest["phases"][phase_id]["status"] = status
    for k, v in extra.items():
        manifest["phases"][phase_id][k] = v
    save_manifest(manifest)


def unlock_next_phase(current_phase_id: str) -> str | None:
    """Set the next phase to 'unlocked'. Returns the next phase id or None."""
    idx = next(i for i, p in enumerate(PHASES) if p["id"] == current_phase_id)
    if idx + 1 >= len(PHASES):
        return None
    next_id = PHASES[idx + 1]["id"]
    manifest = load_manifest()
    if manifest["phases"][next_id]["status"] == "locked":
        manifest["phases"][next_id]["status"] = "unlocked"
        save_manifest(manifest)
    return next_id


def get_prior_artifacts(phase_id: str) -> dict:
    """Collect artifacts from all completed phases before the given phase."""
    artifacts = {}
    for p in PHASES:
        if p["id"] == phase_id:
            break
        data = load_phase(p["id"])
        if data and data.get("artifacts"):
            artifacts[p["id"]] = data["artifacts"]
    return artifacts


def _dotenv_values() -> dict[str, str]:
    """Parse a .env file in the current directory (KEY=VALUE per line, # comments,
    optional quotes, and trailing inline # comments after unquoted values)."""
    if not DOTENV_FILE.exists():
        return {}
    values: dict[str, str] = {}
    for line in DOTENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, raw_value = line.partition("=")
        raw_value = raw_value.strip()
        if raw_value[:1] in ("'", '"'):
            # Quoted: take everything up to the matching quote, so a literal '#'
            # inside the value isn't mistaken for a trailing comment.
            quote = raw_value[0]
            end = raw_value.find(quote, 1)
            value = raw_value[1:end] if end != -1 else raw_value[1:]
        else:
            value = raw_value.split("#", 1)[0].strip()
        values[key.strip()] = value
    return values


def env_value(key: str) -> str | None:
    """Look up a setting from the real environment, then a .env file in the current directory."""
    return os.environ.get(key) or _dotenv_values().get(key)


def get_model() -> str:
    """Get the model: env/.env BRAND_MODEL, then config, then the default."""
    model = env_value("BRAND_MODEL")
    if model:
        return model
    if ensure_brand_dir() and CONFIG_FILE.exists():
        config = load_config()
        return config.get("model", MODEL)
    return MODEL


def get_api_key() -> str | None:
    """Get the OpenRouter API key: env/.env OPENROUTER_API_KEY, then config."""
    key = env_value("OPENROUTER_API_KEY")
    if key:
        return key
    if ensure_brand_dir() and CONFIG_FILE.exists():
        config = load_config()
        return config.get("openrouter_api_key")
    return None


_TRUTHY = {"1", "true", "yes", "on"}


def get_accessible_mode() -> bool:
    """Accessible mode: env/.env BRAND_ACCESSIBLE, then config, then off.

    Turns on multiple-choice conversation prompts, a guided per-field artifact
    review instead of hand-editing JSON, and simplified plain-text output —
    for users where sustained typing or precise text editing is difficult.
    """
    env = env_value("BRAND_ACCESSIBLE")
    if env is not None:
        return env.strip().lower() in _TRUTHY
    if ensure_brand_dir() and CONFIG_FILE.exists():
        return bool(load_config().get("accessible_mode", False))
    return False


def _readme_excerpt(text: str, limit: int = 600) -> str:
    """Clean up a README into a short excerpt: drop the leading title heading and
    any badge/image lines, then cap the length."""
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#") and not lines:
            continue  # leading title heading
        if stripped.startswith(("[![", "![")):
            continue  # badges / images
        lines.append(stripped)
    return " ".join(lines)[:limit]


def detect_project_context() -> str | None:
    """Best-effort summary of the project this .brand/ is embedded in (relevant
    for `init --here`), pulled from common metadata files in the current
    directory. Returns None if nothing was found — e.g. a fresh brands/<name>/
    folder, which has nothing to detect."""
    parts = []

    pyproject = Path("pyproject.toml")
    if pyproject.exists():
        try:
            with open(pyproject, "rb") as f:
                project = tomllib.load(f).get("project", {})
            name, description = project.get("name"), project.get("description")
            if name or description:
                parts.append(f"pyproject.toml — name: {name}, description: {description}")
        except Exception:
            pass

    package_json = Path("package.json")
    if package_json.exists():
        try:
            data = json.loads(package_json.read_text(encoding="utf-8", errors="ignore"))
            name, description = data.get("name"), data.get("description")
            if name or description:
                parts.append(f"package.json — name: {name}, description: {description}")
        except Exception:
            pass

    for readme_name in ("README.md", "README.rst", "README.txt", "README"):
        readme = Path(readme_name)
        if readme.exists():
            try:
                excerpt = _readme_excerpt(readme.read_text(encoding="utf-8", errors="ignore"))
                if excerpt:
                    parts.append(f"{readme_name} (excerpt): {excerpt}")
            except Exception:
                pass
            break  # only the first README found

    return "\n\n".join(parts) if parts else None
