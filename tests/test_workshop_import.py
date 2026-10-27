import json
from pathlib import Path

import pytest

from brand_maker.brand_system.models import EvidenceSource
from brand_maker.brand_system.repository import SQLiteBrandSystemRepository, StaleDraftRevision
from brand_maker.workshop_import import import_workshop


def capture(tmp_path):
    source = tmp_path / "project" / ".brand"
    source.mkdir(parents=True)
    (source / "manifest.json").write_text(json.dumps({"project_name": "Example", "phases": {}}))
    (source / "02-strategy.json").write_text(
        json.dumps(
            {
                "artifacts": {"positioning": "Useful <tools>"},
                "gate_passed": True,
                "conversation": [{"role": "user", "content": "Keep the whole conversation"}],
            }
        )
    )
    (source / "config.json").write_text('{"openrouter_api_key":"must-not-import"}')
    return source


def test_preserves_sources_without_secrets_or_approval(tmp_path):
    source = capture(tmp_path)
    database = tmp_path / "canonical" / "brands.db"
    draft = import_workshop(source, database, "Owner")
    assert draft.status == "draft"
    assert not draft.decisions
    strategy = next(s for s in draft.sections if s.id == "section.strategy")
    assert strategy.status == "draft"
    assert "&lt;tools&gt;" in strategy.blocks[0].text
    archive = Path(draft.evidence[-1].locator)
    assert (archive / "02-strategy.json").read_bytes() == (source / "02-strategy.json").read_bytes()
    assert not (archive / "config.json").exists()
    assert "must-not-import" not in draft.model_dump_json()
    assert import_workshop(source, database, "Owner") == draft


def test_changed_import_requires_revision_and_preserves_other_sections(tmp_path):
    source = capture(tmp_path)
    database = tmp_path / "brands.db"
    draft = import_workshop(source, database, "Owner")
    repo = SQLiteBrandSystemRepository(database)
    section = next(s for s in draft.sections if s.id == "section.voice")
    section.locked = True
    draft.revision += 1
    repo.update(draft, expected_revision=1)
    phase = source / "02-strategy.json"
    phase.write_text(json.dumps({"artifacts": {"positioning": "Changed"}}))
    with pytest.raises(StaleDraftRevision):
        import_workshop(source, database, "Owner")
    updated = import_workshop(source, database, "Owner", expected_revision=2)
    assert updated.revision == 3
    assert next(s for s in updated.sections if s.id == "section.voice").locked
    assert len(updated.evidence) == 2


def test_locked_imported_section_and_symlink_input_are_refused(tmp_path):
    source = capture(tmp_path)
    database = tmp_path / "brands.db"
    draft = import_workshop(source, database, "Owner")
    next(s for s in draft.sections if s.id == "section.strategy").locked = True
    draft.revision = 2
    SQLiteBrandSystemRepository(database).update(draft, expected_revision=1)
    phase = source / "02-strategy.json"
    phase.write_text('{"artifacts":{"positioning":"New"}}')
    with pytest.raises(ValueError, match="Unlock"):
        import_workshop(source, database, "Owner", expected_revision=2)
    phase.unlink()
    phase.symlink_to(source / "config.json")
    with pytest.raises(ValueError, match="symlink"):
        import_workshop(source, database, "Owner", expected_revision=2)


def test_other_evidence_and_reverting_a_capture_do_not_duplicate_sources(tmp_path):
    source = capture(tmp_path)
    database = tmp_path / "brands.db"
    draft = import_workshop(source, database, "Owner")
    original_id = draft.evidence[0].id
    draft.evidence.append(
        EvidenceSource(
            id="source.owner",
            kind="project",
            title="Owner notes",
            summary="Owner-supplied material",
            retrieved_at=draft.evidence[0].retrieved_at,
        )
    )
    draft.revision = 2
    repo = SQLiteBrandSystemRepository(database)
    repo.update(draft, expected_revision=1)
    assert import_workshop(source, database, "Owner").revision == 2
    phase = source / "02-strategy.json"
    original = phase.read_bytes()
    phase.write_text('{"artifacts":{"positioning":"Second capture"}}')
    updated = import_workshop(source, database, "Owner", expected_revision=2)
    assert updated.revision == 3
    phase.write_bytes(original)
    reverted = import_workshop(source, database, "Owner", expected_revision=3)
    assert reverted.revision == 4
    assert len(reverted.evidence) == 3
    assert reverted.evidence[-1].id == original_id
    assert import_workshop(source, database, "Owner").revision == 4
