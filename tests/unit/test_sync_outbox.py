"""Régression P07 : insert unique, reprise persistante, ACK et validation."""

import pytest

from industrial_edge_lab.sync.inbox import ids, ingest
from industrial_edge_lab.sync.outbox import (
    acknowledge,
    attempted,
    connect,
    enqueue,
    pending,
    stats,
)


def test_outbox_durable_and_retry(tmp_path):
    path = tmp_path / "outbox.sqlite"
    with connect(path) as db:
        assert enqueue(db, "EVT-0001", "EDGE-001", {"severity": "warning"})
        assert not enqueue(db, "EVT-0001", "EDGE-001", {"severity": "warning"})
        attempted(db, "EVT-0001")
    with connect(path) as db:
        assert stats(db) == {"total": 1, "acked": 0, "pending": 1, "attempts": 1}
        acknowledge(db, "EVT-0001")
        assert pending(db) == []


def test_central_exactly_once_for_bounded_case(tmp_path):
    with connect(tmp_path / "central.sqlite") as db:
        first = ingest(db, "EVT-0002", "EDGE-001", {"n": 1})
        second = ingest(db, "EVT-0002", "EDGE-001", {"n": 1})
        assert first["new"] and not second["new"]
        assert ids(db) == ["EVT-0002"]
        with pytest.raises(ValueError, match="Conflit"):
            ingest(db, "EVT-0002", "EDGE-001", {"n": 2})


def test_invalid_identifiers_and_payload(tmp_path):
    with connect(tmp_path / "outbox.sqlite") as db:
        with pytest.raises(ValueError):
            enqueue(db, "../../etc/passwd", "EDGE-001", {"n": 1})
        with pytest.raises(ValueError):
            enqueue(db, "EVENT-003", "EDGE-001", {})
