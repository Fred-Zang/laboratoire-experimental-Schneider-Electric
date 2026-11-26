"""Contrats de lecture et de traduction P11, sans réseau et sans capteur réel."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from industrial_edge_lab.edge.processing import classify_message
from industrial_edge_lab.gateway.bridge import normalize

NOW = datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc)


def reading(**updates):
    """Créer une lecture OPC UA simulée modifiable par les tests."""
    tags = {
        "Sequence": 8,
        "TemperatureC": 93.0,
        "VibrationMmS": 1.2,
        "Quality": "SIMULATED_GOOD",
        "TimestampUTC": NOW.isoformat(),
        "FaultMode": "overheat",
    }
    tags.update(updates)
    return {"machine_id": "MOTOR-001", "source": "OPC_UA_SIMULATED", "tags": tags}


def test_bridge_matches_existing_edge_contract():
    """L'événement doit être consommable sans modifier le subscriber Edge P01."""
    result = normalize(reading(), 3, "p11-test", now=NOW)
    classified = classify_message(result)
    assert result["opcua_sequence"] == 8
    assert result["sequence"] == 3
    assert result["run_id"] == "p11-test"
    assert classified["status"] == "ALERTE"
    assert classified["reasons"] == ["OVERHEAT"]


@pytest.mark.parametrize(
    "changes",
    [
        {"Quality": "BAD"},
        {"TemperatureC": float("nan")},
        {"TemperatureC": True},
        {"VibrationMmS": float("inf")},
        {"Sequence": -1},
        {"Sequence": True},
        {"TimestampUTC": (NOW - timedelta(seconds=50)).isoformat()},
        {"TimestampUTC": (NOW + timedelta(seconds=10)).isoformat()},
        {"TimestampUTC": "2026-11-22T12:00:00"},
    ],
)
def test_bad_source_data_never_reaches_mqtt(changes):
    """Rejeter les valeurs invalides ou périmées avant la publication MQTT."""
    with pytest.raises(ValueError):
        normalize(reading(**changes), 1, "run", now=NOW)


def test_machine_whitelist_and_source_are_enforced():
    """Ne jamais accepter un équipement ou une origine arbitraire."""
    invalid = reading()
    invalid["machine_id"] = "PLC-UNKNOWN"
    with pytest.raises(ValueError):
        normalize(invalid, 1, "run", now=NOW)
    invalid = reading()
    invalid["source"] = "REAL_PLC"
    with pytest.raises(ValueError):
        normalize(invalid, 1, "run", now=NOW)


def test_publication_identifiers_are_strict():
    """Séquence, identifiant de run et métadonnées doivent être cohérents."""
    for sequence, run_id in ((True, "run"), (-1, "run"), (1, "")):
        with pytest.raises(ValueError):
            normalize(reading(), sequence, run_id, now=NOW)
