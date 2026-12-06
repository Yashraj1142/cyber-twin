import PersistedEventRecords from "../../components/agents/PersistedEventRecords";

function Incidents() {
    return <PersistedEventRecords
        title="Incidents"
        eyebrow="BLUE AGENT / RESPONSE RECORDS"
        eventPrefix="incident"
        description="Incidents reported by connected Blue Agent runs."
    />;
}

export default Incidents;
