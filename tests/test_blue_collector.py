import pytest

from agents.blue.collector import TelemetryCollector
from agents.blue.models import SecurityEvent


def test_valid_event():
    collector = TelemetryCollector()

    event = collector.normalize({
        "event_type": "authentication",
        "source_ip": "192.168.1.50",
        "status": "failed",
    })

    assert isinstance(event, SecurityEvent)
    assert event.status == "failed"
    assert event.event_id


def test_invalid_event_type():
    collector = TelemetryCollector()

    with pytest.raises(ValueError):
        collector.normalize({
            "event_type": "invalid_type"
        })


def test_missing_event_type():
    collector = TelemetryCollector()

    with pytest.raises(ValueError):
        collector.normalize({})


def test_case_normalization():
    collector = TelemetryCollector()

    event = collector.normalize({
        "event_type": "AUTHENTICATION",
        "action": "LOGIN",
        "status": "FAILED",
    })

    assert event.event_type == "authentication"
    assert event.action == "login"
    assert event.status == "failed"


def test_invalid_timestamp():
    collector = TelemetryCollector()

    with pytest.raises(ValueError):
        collector.normalize({
            "event_type": "authentication",
            "timestamp": "invalid-time",
        })


def test_utc_conversion():
    collector = TelemetryCollector()

    event = collector.normalize({
        "event_type": "authentication",
        "timestamp": "2026-12-03T18:00:00+05:30",
    })

    assert event.timestamp == "2026-12-03T12:30:00+00:00"


def test_invalid_metadata():
    collector = TelemetryCollector()

    with pytest.raises(ValueError):
        collector.normalize({
            "event_type": "authentication",
            "metadata": "invalid",
        })


def test_backward_compatibility():
    collector = TelemetryCollector()

    event = collector.collect({
        "event_type": "authentication",
        "status": "failed",
    })

    assert isinstance(event, dict)
    assert event["status"] == "failed"