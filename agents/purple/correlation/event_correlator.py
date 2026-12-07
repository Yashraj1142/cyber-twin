
from datetime import datetime


def parse_timestamp(timestamp):

    if not timestamp:
        return None

    try:
        return datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

    except (ValueError, AttributeError):
        return None


def correlate_events(red_events, blue_events):

    results = []

    used_blue_events = set()

    for red in red_events:

        matched_blue = None
        match_method = None

        for blue in blue_events:

            if blue.event_id in used_blue_events:
                continue

            # Method 1: Exact Red event reference
            if blue.related_red_event_id == red.event_id:

                matched_blue = blue
                match_method = "exact_event_match"
                break

            # Method 2: Shared correlation ID
            if (
                red.correlation_id
                and red.correlation_id == blue.correlation_id
            ):

                matched_blue = blue
                match_method = "correlation_id_match"
                break

            # Method 3: Technique and target matching
            same_technique = (
                red.technique_id
                and red.technique_id == blue.technique_id
            )

            red_asset = red.asset_id or red.target
            blue_asset = blue.asset_id or blue.target

            same_asset = (
                red_asset
                and blue_asset
                and red_asset == blue_asset
            )

            red_time = parse_timestamp(red.timestamp)
            blue_time = parse_timestamp(blue.timestamp)

            within_time = False

            if red_time and blue_time:

                if red_time.tzinfo is None:
                    from datetime import timezone
                    red_time = red_time.replace(tzinfo=timezone.utc)

                if blue_time.tzinfo is None:
                    from datetime import timezone
                    blue_time = blue_time.replace(tzinfo=timezone.utc)

                delay = (
                    blue_time - red_time
                ).total_seconds()

                within_time = 0 <= delay <= 300

            same_target = (
                red.target
                and blue.target
                and red.target.rstrip("/") == blue.target.rstrip("/")
            )

            # Authentication brute-force correlation.
            # Require matching technique and target.
            if (
                same_technique
                and same_target
                and (
                    not red_time
                    or not blue_time
                    or within_time
                )
            ):
                matched_blue = blue
                match_method = "technique_target_match"
                break

            if same_technique and same_asset and within_time:
                matched_blue = blue
                match_method = "heuristic_match"
                break

        # Record the correlation result
        if matched_blue:

            used_blue_events.add(matched_blue.event_id)

            results.append({
                "red_event_id": red.event_id,
                "blue_event_id": matched_blue.event_id,
                "detection_status": (
                    "detected"
                    if match_method != "heuristic_match"
                    else "partial"
                ),
                "match_method": match_method
            })

        else:

            results.append({
                "red_event_id": red.event_id,
                "blue_event_id": None,
                "detection_status": "missed",
                "match_method": None
            })

    return results
