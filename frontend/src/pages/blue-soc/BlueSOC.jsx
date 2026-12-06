import AgentRunMonitor from "../../components/agents/AgentRunMonitor";

function BlueSOC() {
    return <AgentRunMonitor
        agent="blue"
        title="Blue SOC"
        description="Inspect persisted Blue Agent telemetry, alerts, and response events from registered runs."
    />;
}

export default BlueSOC;
