
from agents.purple.correlation.event_correlator import correlate_events


class MockEvent:

    def __init__(
        self,
        event_id,
        technique_id=None,
        related_red_event_id=None,
        correlation_id=None,
        timestamp=None,
        asset_id=None
    ):

        self.event_id = event_id
        self.technique_id = technique_id
        self.related_red_event_id = related_red_event_id
        self.correlation_id = correlation_id
        self.timestamp = timestamp
        self.asset_id = asset_id


def test_detected_event():

    red = [
        MockEvent("R1", "T1110")
    ]

    blue = [
        MockEvent(
            "B1",
            "T1110",
            related_red_event_id="R1"
        )
    ]

    result = correlate_events(red, blue)

    assert result[0]["detection_status"] == "detected"


def test_missed_event():

    red = [
        MockEvent("R1", "T1110")
    ]

    blue = []

    result = correlate_events(red, blue)

    assert result[0]["detection_status"] == "missed"


def test_partial_event():

    red = [
        MockEvent(
            "R1",
            "T1110",
            timestamp="2026-12-06T10:00:00Z",
            asset_id="web-app"
        )
    ]

    blue = [
        MockEvent(
            "B1",
            "T1110",
            timestamp="2026-12-06T10:00:10Z",
            asset_id="web-app"
        )
    ]

    result = correlate_events(red, blue)

    assert result[0]["detection_status"] == "partial"
