from agents.blue.collector import TelemetryCollector
from agents.blue.detector import DetectionEngine
from agents.blue.responder import ResponseEngine

collector = TelemetryCollector()
detector = DetectionEngine()
responder = ResponseEngine()


print("Simulating failed login attempts...\n")


for attempt in range(1, 6):

    raw_event = {
        "event_type": "authentication",
        "source_ip": "192.168.1.50",
        "target": "admin",
        "action": "login",
        "status": "failed",
        "metadata": {
            "username": "admin"
        },
    }

    event = collector.collect(raw_event)

    alert = detector.analyze(event)

    print(f"Attempt {attempt}: ", end="")

if alert:
    print("THREAT DETECTED")

    print("\n--- BLUE AGENT ALERT ---")

    for key, value in alert.items():
        print(f"{key}: {value}")

    incident = responder.respond(alert)

    print("\n--- BLUE AGENT RESPONSE ---")

    for key, value in incident.items():
        print(f"{key}: {value}")

else:
    print("No threat detected")