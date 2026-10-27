"""Build brand book deliverables (markdown / HTML) from phase artifacts, completed or draft."""

import json
import re
from datetime import UTC, datetime

from brand_workshop.state import PHASES

_HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{3}){1,2}\b")


def phase_sections(manifest: dict, phase_data_by_id: dict) -> list[dict]:
    """Return [{phase_id, name, artifacts, completed}, ...] for every phase that has
    extracted artifacts, whether or not it has passed its gate check yet — lets
    export produce a progress-to-date draft, not just a fully-completed brand book."""
    sections = []
    for phase in PHASES:
        phase_id = phase["id"]
        data = phase_data_by_id.get(phase_id)
        if not data or not data.get("artifacts"):
            continue
        sections.append(
            {
                "phase_id": phase_id,
                "name": phase["name"],
                "artifacts": data["artifacts"],
                "completed": manifest["phases"][phase_id]["status"] == "completed",
            }
        )
    return sections


def build_markdown(project_name: str, sections: list[dict]) -> str:
    """Render sections as a markdown brand book."""
    lines = [f"# {project_name} — Brand Book\n", "*Generated from Brand Workshop*\n", "---\n"]

    for section in sections:
        draft_suffix = "" if section["completed"] else " _(draft — gate not yet passed)_"
        lines.append(f"\n## Phase {section['phase_id'][:2]} — {section['name']}{draft_suffix}\n")
        for key, value in section["artifacts"].items():
            display_key = key.replace("_", " ").title()
            lines.append(f"### {display_key}\n")
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        lines.append(f"- {json.dumps(item)}\n")
                    else:
                        lines.append(f"- {item}\n")
            elif isinstance(value, dict):
                for k, v in value.items():
                    lines.append(f"- **{k}**: {v}\n")
            else:
                lines.append(f"{value}\n")
            lines.append("")
        lines.append("---\n")

    return "\n".join(lines)


def _iter_labeled_lines(value, prefix: str = "") -> list[str]:
    """Flatten a nested artifact value into label-prefixed lines for scanning."""
    lines = []
    if isinstance(value, dict):
        for k, v in value.items():
            lines.extend(_iter_labeled_lines(v, f"{k}: "))
    elif isinstance(value, list):
        for item in value:
            lines.extend(_iter_labeled_lines(item, prefix))
    else:
        text = str(value)
        for line in text.splitlines() or [text]:
            lines.append(f"{prefix}{line}")
    return lines


def _extract_swatches(value) -> list[tuple[str, str]]:
    """Pull (label, hex) pairs out of a color_system artifact, however it's shaped."""
    swatches = []
    for line in _iter_labeled_lines(value):
        for match in _HEX_RE.finditer(line):
            label = line[: match.start()].strip(" -:*\"'.,") or f"Color {len(swatches) + 1}"
            swatches.append((label, match.group(0)))
    return swatches


def _escape(value) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _render_artifact_html(key: str, value) -> str:
    display_key = key.replace("_", " ").title()
    html = [f"<h3>{_escape(display_key)}</h3>"]

    if key == "color_system":
        swatches = _extract_swatches(value)
        if swatches:
            html.append('<div class="swatches">')
            for label, hexcode in swatches:
                html.append(
                    f'<div class="swatch"><div class="swatch-color" style="background:{hexcode}"></div>'
                    f"<div>{_escape(label)}<br>{hexcode}</div></div>"
                )
            html.append("</div>")

    if isinstance(value, list):
        html.append("<ul>")
        for item in value:
            item_text = json.dumps(item) if isinstance(item, dict) else item
            html.append(f"<li>{_escape(item_text)}</li>")
        html.append("</ul>")
    elif isinstance(value, dict):
        html.append("<ul>")
        for k, v in value.items():
            html.append(f"<li><strong>{_escape(k)}</strong>: {_escape(v)}</li>")
        html.append("</ul>")
    else:
        html.append(f"<p>{_escape(value)}</p>")

    return "\n".join(html)


def _brand_colors(color_system_value) -> tuple[str, str]:
    """Pick a primary and secondary color out of a color_system artifact, for
    styling the live component samples. Falls back to neutral grays if the
    artifact didn't mention any hex codes."""
    swatches = _extract_swatches(color_system_value)
    primary = swatches[0][1] if len(swatches) >= 1 else "#1a1a1a"
    secondary = swatches[1][1] if len(swatches) >= 2 else "#666666"
    return primary, secondary


def _readable_text_color(hexcode: str) -> str:
    """Pick black or white text so it stays legible against an arbitrary brand
    color — extracted colors can be pale (e.g. #FFFF00), where hardcoded white
    text would be unreadable. Uses WCAG relative luminance."""
    h = hexcode.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return "#ffffff"

    def linear(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    luminance = 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
    return "#1a1a1a" if luminance > 0.5 else "#ffffff"


def _render_components_block(color_system_value) -> str:
    """Render a small living-style-guide block — buttons, a form, a type scale —
    styled with the brand's own colors, à la Zen Style Guide's component sections."""
    primary, secondary = _brand_colors(color_system_value)
    primary_text = _readable_text_color(primary)
    secondary_text = _readable_text_color(secondary)
    return f"""
<h3>Live Components</h3>
<div class="component-block" style="--brand-primary: {primary}; --brand-primary-text: {primary_text}; --brand-secondary: {secondary}; --brand-secondary-text: {secondary_text};">
  <div class="component-row">
    <button class="btn btn-primary" type="button">Primary Button</button>
    <button class="btn btn-secondary" type="button">Secondary Button</button>
    <button class="btn btn-ghost" type="button">Ghost Button</button>
  </div>
  <form class="component-form" onsubmit="return false;">
    <label for="demo-email-{primary.lstrip("#")}">Email address</label>
    <input id="demo-email-{primary.lstrip("#")}" type="email" placeholder="you@example.com">
    <button class="btn btn-primary" type="submit">Subscribe</button>
  </form>
  <div class="type-scale">
    <div class="type-h1">Heading One</div>
    <div class="type-h2">Heading Two</div>
    <div class="type-h3">Heading Three</div>
    <div class="type-body">Body text sample — the quick brown fox jumps over the lazy dog.</div>
    <div class="type-caption">Caption / small print sample text.</div>
  </div>
</div>
"""


def _render_section_body(artifacts: dict) -> str:
    html = "\n".join(_render_artifact_html(k, v) for k, v in artifacts.items())
    if "color_system" in artifacts:
        html += _render_components_block(artifacts["color_system"])
    return html


def build_html(project_name: str, sections: list[dict]) -> str:
    """Render sections as a single self-contained, print-friendly HTML brand book."""
    generated = datetime.now(UTC).strftime("%Y-%m-%d")

    toc = "\n".join(
        f'<li><a href="#phase-{s["phase_id"]}">{_escape(s["name"])}</a></li>' for s in sections
    )
    body_sections = "".join(
        f'<section id="phase-{s["phase_id"]}" class="phase">'
        f"<h2>Phase {s['phase_id'][:2]} — {_escape(s['name'])}"
        + ("" if s["completed"] else ' <span class="draft-tag">Draft</span>')
        + "</h2>"
        + _render_section_body(s["artifacts"])
        + "</section>"
        for s in sections
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{_escape(project_name)} — Brand Book</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Helvetica, Arial, sans-serif; max-width: 780px; margin: 0 auto; padding: 2rem 1.5rem 6rem; color: #1a1a1a; line-height: 1.5; }}
  h1 {{ font-size: 2.25rem; margin-bottom: 0; }}
  .subtitle {{ color: #666; margin-top: 0.25rem; }}
  h2 {{ margin-top: 3rem; border-bottom: 2px solid #1a1a1a; padding-bottom: 0.4rem; }}
  h3 {{ margin-top: 1.5rem; color: #333; }}
  .cover {{ text-align: center; padding: 3rem 0; }}
  nav ul {{ columns: 2; }}
  .swatches {{ display: flex; gap: 1rem; flex-wrap: wrap; margin: 0.75rem 0 1.25rem; font-size: 0.8rem; }}
  .swatch {{ text-align: center; }}
  .swatch-color {{ width: 72px; height: 72px; border-radius: 8px; border: 1px solid #0002; margin-bottom: 0.35rem; }}
  .draft-tag {{ font-size: 0.55em; vertical-align: middle; background: #fff3cd; color: #7a5b00; padding: 0.2em 0.6em; border-radius: 999px; margin-left: 0.5em; }}
  .component-block {{ margin: 0.75rem 0 1.5rem; padding: 1.5rem; border: 1px solid #eee; border-radius: 12px; background: #fafafa; }}
  .component-row {{ display: flex; gap: 0.75rem; flex-wrap: wrap; margin-bottom: 1.5rem; }}
  .btn {{ font: inherit; font-weight: 600; font-size: 0.9rem; padding: 0.6em 1.4em; border-radius: 8px; border: 2px solid transparent; cursor: pointer; }}
  .btn-primary {{ background: var(--brand-primary); color: var(--brand-primary-text); }}
  .btn-secondary {{ background: var(--brand-secondary); color: var(--brand-secondary-text); }}
  .btn-ghost {{ background: transparent; border-color: var(--brand-primary); color: var(--brand-primary); }}
  .component-form {{ display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem; margin-bottom: 1.5rem; }}
  .component-form label {{ width: 100%; font-size: 0.8rem; font-weight: 600; color: #555; }}
  .component-form input {{ flex: 1; min-width: 200px; padding: 0.5em 0.75em; border: 1px solid #ccc; border-radius: 6px; font: inherit; }}
  .type-scale > div {{ margin-bottom: 0.5rem; }}
  .type-h1 {{ font-size: 2rem; font-weight: 700; }}
  .type-h2 {{ font-size: 1.5rem; font-weight: 700; }}
  .type-h3 {{ font-size: 1.15rem; font-weight: 600; }}
  .type-body {{ font-size: 1rem; }}
  .type-caption {{ font-size: 0.8rem; color: #777; }}
  @media print {{
    body {{ max-width: none; padding: 0 0.5in; }}
    .phase {{ page-break-before: always; }}
    a {{ color: inherit; text-decoration: none; }}
  }}
</style>
</head>
<body>
  <div class="cover">
    <h1>{_escape(project_name)}</h1>
    <p class="subtitle">Brand Book — generated {generated} by Brand Workshop</p>
  </div>
  <nav><ul>{toc}</ul></nav>
  {body_sections}
</body>
</html>
"""
