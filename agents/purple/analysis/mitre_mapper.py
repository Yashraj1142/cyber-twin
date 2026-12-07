
MITRE_TECHNIQUES = {

    "T1110": {
        "name": "Brute Force",
        "tactic": "Credential Access"
    },

    "T1595": {
        "name": "Active Scanning",
        "tactic": "Reconnaissance"
    },

    "T1190": {
        "name": "Exploit Public-Facing Application",
        "tactic": "Initial Access"
    },

    "T1078": {
        "name": "Valid Accounts",
        "tactic": "Initial Access"
    },

    "T1068": {
        "name": "Exploitation for Privilege Escalation",
        "tactic": "Privilege Escalation"
    },

    "T1021": {
        "name": "Remote Services",
        "tactic": "Lateral Movement"
    },

    "T1059": {
        "name": "Command and Scripting Interpreter",
        "tactic": "Execution"
    },

    "T1005": {
        "name": "Data from Local System",
        "tactic": "Collection"
    },

    "T1041": {
        "name": "Exfiltration Over C2 Channel",
        "tactic": "Exfiltration"
    }
}


def map_technique(technique_id):

    if not technique_id:
        return {
            "technique_id": None,
            "name": "Unknown activity",
            "tactic": "Unknown"
        }

    technique_id = technique_id.upper().strip()

    technique = MITRE_TECHNIQUES.get(technique_id)

    if technique:

        return {
            "technique_id": technique_id,
            **technique
        }

    return {
        "technique_id": technique_id,
        "name": "Unknown technique",
        "tactic": "Unknown"
    }


def map_red_events(red_events):

    mapped = []

    for event in red_events:

        mapped.append(
            map_technique(event.technique_id)
        )

    return mapped
