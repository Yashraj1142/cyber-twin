from agents.blue.blue_agent import BlueAgent


blue = BlueAgent()

print("Starting Cyber-TWIN Blue Agent...\n")


for attempt in range(1, 6):

    telemetry = {
        "event_type": "authentication",
        "source_ip": "10.0.0.25",
        "target": "admin",
        "action": "login",
        "status": "failed",
        "metadata": {
            "username": "admin"
        },
    }

    result = blue.process_event(telemetry)

    print(f"Event {attempt} processed.")

    if result["alert"]:
        print("\n[!] THREAT DETECTED")

        print(
            f"Attack: "
            f"{result['alert']['attack_type']}"
        )

        print(
            f"Severity: "
            f"{result['alert']['severity']}"
        )

        print(
            f"Source: "
            f"{result['alert']['source_ip']}"
        )

        print(
            f"Risk Score: "
            f"{result['incident']['risk_score']}"
        )

        print(
            f"Recommended Response: "
            f"{result['incident']['recommended_action']}"
        )


print("\n--- BLUE AGENT STATUS ---")

status = blue.get_status()

for key, value in status.items():
    print(f"{key}: {value}")