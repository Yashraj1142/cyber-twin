
from typing import List
from agents.purple.models.events import SecurityEvent


def ingest_red_events(events: List[SecurityEvent]):

    validated_events = []

    for event in events:

        # Ignore events that were not actually executed
        if event.status in [
            "planned",
            "skipped",
            "blocked",
            "cancelled"
        ]:
            continue

        validated_events.append(event)

    return validated_events
