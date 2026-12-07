
from typing import List
from agents.purple.models.events import SecurityEvent


def ingest_blue_events(events: List[SecurityEvent]):

    validated_alerts = []

    for event in events:

        # Every detection must have an event ID
        if not event.event_id:
            continue

        validated_alerts.append(event)

    return validated_alerts
