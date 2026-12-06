import AgentRunMonitor from "../../components/agents/AgentRunMonitor";

function PurpleAnalysis() {
    return <AgentRunMonitor
        agent="purple"
        title="Purple Analysis"
        description="Review persisted Purple Agent correlations and evidence from registered runs."
    />;
}

export default PurpleAnalysis;
