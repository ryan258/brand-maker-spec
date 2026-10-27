"""Manual local workspace and restore-identity safety; no provider requests."""

from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from brand_maker.app import create_app
from brand_maker.config import Settings


def test_manual_workspace_and_backup_need_no_key_and_do_not_request_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def forbidden(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("manual work must not contact a provider")

    monkeypatch.setattr(httpx.AsyncClient, "stream", forbidden)
    settings = Settings(
        _env_file=None, openrouter_api_key="", database_path=tmp_path / "brands.db"
    )
    with TestClient(create_app(settings=settings)) as client:
        created = client.post(
            "/api/brand-systems",
            json={"brand_name": "Synthetic", "owner_name": "Local tester"},
        )
        assert created.status_code == 201
        brand = created.json()
        backup = client.get(f"/api/brand-systems/{brand['brand_id']}/backup")
        assert backup.status_code == 200
        assert client.get(f"/brand-systems/{brand['brand_id']}").status_code == 200
        generated = client.post("/brand", json={"brand_name": "Synthetic"})
        assert generated.status_code == 200
        assert generated.json()["status"] == "error"
        assert "not configured" in generated.json()["message"]
        other = client.post(
            "/api/brand-systems",
            json={"brand_name": "Another", "owner_name": "Local tester"},
        ).json()
        refused = client.post(
            f"/api/brand-system-backups?expectedRevision={other['revision']}"
            f"&expectedBrandId={other['brand_id']}",
            content=backup.content,
            headers={"Content-Type": "application/zip"},
        )
        assert refused.status_code == 409
        assert client.get(f"/api/brand-systems/{other['brand_id']}").json() == other


def test_governance_controls_are_explicit_and_local(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None, openrouter_api_key="", database_path=tmp_path / "brands.db"
    )
    with TestClient(create_app(settings=settings)) as client:
        brand = client.post(
            "/api/brand-systems",
            json={"brand_name": "Synthetic", "owner_name": "Local tester"},
        ).json()
        page = client.get(f"/brand-systems/{brand['brand_id']}").text
        expected_controls = [
            "workspace-undo",
            "workspace-redo",
            "workspace-backup",
            "workspace-restore",
            "workspace-approve",
            "workspace-publish",
            "workspace-trash",
            "confirm-approval",
            "confirm-publication",
        ]
        for control in expected_controls:
            assert f'id="{control}"' in page
        assert "no external publication" in page
        assert 'id="load-trash"' in client.get("/brand-systems").text
