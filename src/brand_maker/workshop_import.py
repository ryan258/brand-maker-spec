"""Offline handoff from workshop captures to the canonical brand workspace."""

import argparse
import hashlib
import html
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from brand_maker.brand_system.catalog import SECTION_CATALOG
from brand_maker.brand_system.models import (
    BrandSection,
    EvidenceSource,
    LocalOwner,
    NarrativeBlock,
    WorkingDraft,
    WorkspaceBrief,
)
from brand_maker.brand_system.repository import SQLiteBrandSystemRepository, StaleDraftRevision

PHASE_SECTIONS = {
    "00-spark": "strategy",
    "01-discovery": "strategy",
    "02-strategy": "strategy",
    "03-identity": "logo",
    "04-language": "voice",
    "05-expression": "channels",
    "06-system": "governance",
    "07-launch": "channels",
    "08-living-brand": "governance",
}
ARTIFACT_SECTIONS = {
    "color_system": "color",
    "typography_direction": "typography",
    "photography_direction": "imagery",
    "motion_sound_direction": "motion",
}


def import_workshop(
    source: Path, database: Path, owner: str, *, expected_revision: int | None = None
) -> WorkingDraft:
    """Import allowlisted captures, preserving raw history and requiring review.

    Repeat imports are idempotent. Changed captures require the current workspace
    revision and never replace unrelated edits or a locked imported section.
    Config files, credentials, and arbitrary neighboring files are never read.
    """
    source = source.expanduser().resolve()
    if not (source / "manifest.json").is_file():
        source = source / ".brand"
    files: dict[str, bytes] = {}
    for name in ["manifest.json", *(f"{phase}.json" for phase in PHASE_SECTIONS)]:
        path = source / name
        if path.is_symlink():
            raise ValueError(f"Workshop input must not be a symlink: {name}")
        if path.exists():
            if path.stat().st_size > 2_000_000:
                raise ValueError(f"Workshop input exceeds 2 MB: {name}")
            files[name] = path.read_bytes()
    manifest = json.loads(files["manifest.json"])
    if not isinstance(manifest, dict) or not isinstance(manifest.get("project_name"), str):
        raise ValueError("Workshop manifest requires project_name")
    digest = hashlib.sha256(
        json.dumps(
            {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()},
            sort_keys=True,
        ).encode()
    ).hexdigest()
    identity = uuid5(NAMESPACE_URL, f"brand-workshop:{source}")
    repo = SQLiteBrandSystemRepository(database)
    current = repo.get_including_trash(identity)
    if current is not None and repo.get(identity) is None:
        raise ValueError("Imported workspace is in trash; restore it before importing again")
    source_id = f"source.workshop.{digest}"
    prior_sources = (
        [item for item in current.evidence if item.id.startswith("source.workshop.")]
        if current
        else []
    )
    if current is not None and prior_sources and prior_sources[-1].id == source_id:
        return current
    if current is not None and expected_revision != current.revision:
        raise StaleDraftRevision(
            f"Changed workshop requires --expected-revision {current.revision}"
        )
    if current is None and expected_revision is not None:
        raise ValueError("A new import does not have an expected revision")
    sections = (
        {item.id: BrandSection(id=item.id, title=item.title) for item in SECTION_CATALOG.values()}
        if current is None
        else {item.id: item.model_copy(deep=True) for item in current.sections}
    )
    incoming: dict[str, list[NarrativeBlock]] = {}
    for phase, default_section in PHASE_SECTIONS.items():
        raw = files.get(f"{phase}.json")
        if raw is None:
            continue
        record = json.loads(raw)
        if not isinstance(record, dict):
            raise ValueError(f"Invalid phase object: {phase}")
        artifacts = record.get("artifacts") or {}
        if not isinstance(artifacts, dict):
            raise ValueError(f"Invalid artifacts: {phase}")
        for index, (key, value) in enumerate(artifacts.items()):
            section_id = "section." + ARTIFACT_SECTIONS.get(key, default_section)
            # Canonical prose forbids raw HTML; original bytes remain in the archive.
            text = html.escape(
                f"Workshop draft — {phase} / {key}\n"
                + (
                    value
                    if isinstance(value, str)
                    else json.dumps(value, ensure_ascii=False, indent=2)
                )
            )
            for part, offset in enumerate(range(0, len(text), 45_000)):
                incoming.setdefault(section_id, []).append(
                    NarrativeBlock(
                        id=f"block.workshop.{phase}.{index}.{part}",
                        type="paragraph",
                        text=text[offset : offset + 45_000],
                    )
                )
    for section_id, section in sections.items():
        retained = [b for b in section.blocks if not b.id.startswith("block.workshop.")]
        changed = len(retained) != len(section.blocks) or section_id in incoming
        if changed and section.locked:
            raise ValueError(f"Unlock {section_id} before replacing workshop material")
        if changed:
            section.blocks = retained + incoming.get(section_id, [])
            section.status = "draft"
    archive = database.expanduser().resolve().parent / "workshop-sources" / digest
    evidence = EvidenceSource(
        id=source_id,
        kind="project",
        title="Unverified workshop capture",
        summary="Raw workshop artifacts and conversations; AI gate results are not owner approval. "
        f"Source SHA-256 manifest: {digest}",
        locator=str(archive),
        retrieved_at=datetime.now(UTC),
    )
    payload = (
        current.model_dump()
        if current is not None
        else dict(
            brand_id=identity,
            brand_name=manifest["project_name"],
            owner=LocalOwner(display_name=owner),
            revision=1,
            brief=WorkspaceBrief(entry_path="existing_project", research_mode="local_only"),
        )
    )
    payload.update(
        status="draft",
        sections=list(sections.values()),
        # A return to an older capture keeps one record per digest and records
        # the current capture last, even when other evidence was added manually.
        evidence=[*(item for item in current.evidence if item.id != source_id), evidence]
        if current
        else [evidence],
        revision=current.revision + 1 if current else 1,
    )
    draft = WorkingDraft.model_validate(payload)
    if archive.is_symlink() or archive.parent.is_symlink():
        raise ValueError("Workshop archive directories must not be symlinks")
    archive.mkdir(parents=True, exist_ok=True)
    for name, raw in files.items():
        target = archive / name
        try:
            with target.open("xb") as stream:
                stream.write(raw)
        except FileExistsError:
            if target.is_symlink() or target.read_bytes() != raw:
                raise ValueError(
                    "Workshop archive conflict; existing bytes were preserved"
                ) from None
    if current is None:
        return repo.create(draft)
    return repo.update(
        draft,
        expected_revision=current.revision,
        action="workshop.imported",
        reason="Reviewed import request; source claims remain unverified.",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--expected-revision", type=int)
    args = parser.parse_args()
    try:
        draft = import_workshop(
            args.source, args.database, args.owner, expected_revision=args.expected_revision
        )
    except (ValueError, OSError, KeyError, StaleDraftRevision) as error:
        parser.error(str(error))
    print(
        json.dumps(
            {"brand_id": str(draft.brand_id), "revision": draft.revision, "status": draft.status}
        )
    )


if __name__ == "__main__":
    main()
