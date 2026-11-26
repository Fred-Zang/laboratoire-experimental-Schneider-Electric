"""Tests P04 : hash, santé, immutabilité, Canary, rollback et clôture."""

import json

import pytest

from industrial_edge_lab.control_plane.deployments import (
    advance,
    finish,
    get_rollout,
    publish,
    report,
    start_rollout,
)
from industrial_edge_lab.control_plane.registry import connect, register
from industrial_edge_lab.fleet.ota import install_release


def test_install_and_failed_health(tmp_path):
    """Une release défectueuse ne doit pas remplacer le fichier local sain."""
    with connect(tmp_path / "fleet.db") as db:
        good = publish(db, "v0.4.1")
        bad = publish(db, "v0.4.bad", False)
    target = tmp_path / "active.json"
    assert install_release(good, target, "v0.3.0")["status"] == "healthy"
    before = target.read_bytes()
    result = install_release(bad, target, "v0.4.1")
    assert result["status"] == "rolled_back"
    assert result["actual_version"] == "v0.4.1"
    assert target.read_bytes() == before


def test_corrupt_sha_rejected(tmp_path):
    """Une archive altérée est refusée avant installation."""
    with connect(tmp_path / "fleet.db") as db:
        manifest = publish(db, "v0.4.2")
    manifest["payload"] = json.dumps({"version": "wrong"})
    result = install_release(manifest, tmp_path / "active.json", "v0.3.0")
    assert result["reason"] == "sha256_mismatch"
    assert not (tmp_path / "active.json").exists()


def test_release_immutable(tmp_path):
    """Une même version ne peut pas recevoir deux contenus différents."""
    with connect(tmp_path / "fleet.db") as db:
        publish(db, "v0.4.3", True)
        with pytest.raises(ValueError):
            publish(db, "v0.4.3", False)


def test_canary_gate_and_rollout(tmp_path):
    """La seconde vague ne peut partir qu'après validation du Canary."""
    with connect(tmp_path / "fleet.db") as db:
        for node in ["EDGE-001", "EDGE-002", "EDGE-003"]:
            register(db, node)
        publish(db, "v0.4.4")
        rollout = start_rollout(db, "v0.4.4", ["EDGE-001", "EDGE-002", "EDGE-003"])
        rid = rollout["rollout_id"]
        with pytest.raises(ValueError):
            advance(db, rid)
        assert rollout["nodes"][1]["status"] == "pending"
        report(db, "EDGE-001", "v0.4.4", "healthy", "verified")
        assert advance(db, rid)["phase"] == "general"
        with pytest.raises(ValueError):
            finish(db, rid)
        report(db, "EDGE-002", "v0.4.4", "healthy")
        report(db, "EDGE-003", "v0.4.4", "healthy")
        assert finish(db, rid)["status"] == "completed"
        assert get_rollout(db, rid)["status"] == "completed"


def test_canary_rollback_blocks_rollout(tmp_path):
    """Un rollback Canary arrête la campagne sans modifier les autres nœuds."""
    with connect(tmp_path / "fleet.db") as db:
        register(db, "EDGE-001")
        register(db, "EDGE-002")
        publish(db, "v0.4.5", False)
        rollout = start_rollout(db, "v0.4.5", ["EDGE-001", "EDGE-002"])
        rid = rollout["rollout_id"]
        report(db, "EDGE-001", "v0.4.5", "rolled_back", "healthcheck_failed")
        assert get_rollout(db, rid)["status"] == "failed"
        with pytest.raises(ValueError):
            advance(db, rid)
