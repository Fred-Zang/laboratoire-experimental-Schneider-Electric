"""Tests du modèle local, intégrité et repli déterministe P05."""

import json

import pytest

from industrial_edge_lab.ml.model import (
    infer,
    load,
    predict_or_fallback,
    samples,
    save,
    score,
    split,
    train,
)


def test_deterministic_dataset_and_no_leak():
    assert samples() == samples()
    training, testing = split(samples())
    assert len(training) + len(testing) == 300
    assert {x["id"] for x in training}.isdisjoint(x["id"] for x in testing)


def test_model_metrics_and_roundtrip(tmp_path):
    training, testing = split(samples())
    model, _ = train(training)
    metrics = score(model, testing)
    assert metrics["precision"] >= 0.8
    assert metrics["recall"] >= 0.8
    path = tmp_path / "model.json"
    save(path, model, metrics)
    assert load(path) == model
    assert infer(model, 99, 5)["anomaly"] is True


def test_hash_tamper_rejected(tmp_path):
    model, _ = train(split(samples())[0])
    path = tmp_path / "model.json"
    save(path, model, {})
    payload = json.loads(path.read_text())
    payload["model"]["temperature_cut"] = 10
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="Empreinte"):
        load(path)


def test_missing_model_fallback_and_schema(tmp_path):
    result = predict_or_fallback(tmp_path / "missing.json", 91, 1)
    assert result["model_version"] == "fallback-rules-p01"
    with pytest.raises(ValueError):
        infer({"schema": 5}, 60, 1)
    with pytest.raises(ValueError):
        infer({"schema": 5}, float("nan"), 1)
