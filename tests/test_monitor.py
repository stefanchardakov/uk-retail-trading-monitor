import sys
from pathlib import Path

import pandas as pd
import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import monitor  # noqa: E402


@pytest.fixture(scope="module")
def data():
    return monitor.parse(monitor.SNAPSHOT.read_text(encoding="utf-8-sig"))


def test_snapshot_is_valid(data):
    monitor.validate(data)


def test_missing_series_is_rejected(data):
    with pytest.raises(ValueError, match="Missing series"):
        monitor.validate(data.drop(columns="EAQW"))


def test_known_growth():
    months = pd.date_range("2024-01-01", periods=24, freq="MS")
    codes = [c for s in monitor.SECTORS.values() for c in s if c]
    frame = pd.DataFrame({c: [100.0] * 12 + [110.0] * 12 for c in codes}, index=months)
    frame["EAPT"] = 100.0
    food = monitor.summarise(frame).iloc[0]
    assert food["value_growth_pct"] == 10
    assert food["volume_growth_pct"] == 0
    assert food["price_effect_pct"] == 10


def test_download_failure_uses_snapshot(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError("offline")
    monkeypatch.setattr(monitor.requests, "get", fail)
    _, source = monitor.load(offline=False)
    assert source == "saved snapshot"


# Cross-check our calculation against the growth rates ONS publishes itself.
@pytest.mark.parametrize("index_code, published_code", [
    ("EAQW", "IDIF"), ("EAPT", "IDOB"), ("EARB", "IDIL"), ("EAPY", "IDOH"),
    ("EAQZ", "IDIH"), ("EAPW", "IDOD"),
])
def test_matches_ons_published_growth(data, index_code, published_code):
    ours = (data[index_code] / data[index_code].shift(12) - 1) * 100
    difference = (ours - data[published_code]).tail(12).abs()
    assert difference.max() <= 0.15
