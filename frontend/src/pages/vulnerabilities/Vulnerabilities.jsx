import PersistedEventRecords from "../../components/agents/PersistedEventRecords";

function Vulnerabilities() {
    return <PersistedEventRecords
        title="Findings"
        eyebrow="AGENT EVIDENCE"
        eventPrefix="finding"
        description="Security findings derived from persisted agent event data."
    />;
}

export default Vulnerabilities;
