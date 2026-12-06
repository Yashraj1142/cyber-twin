import AgentRunMonitor from "../../components/agents/AgentRunMonitor";

function RedAgent() {
    return <AgentRunMonitor
        agent="red"
        title="Red Agent"
        description="Start a Red Agent run against a backend-resolved Docker Twin and inspect real-time findings."
    />;
}

export default RedAgent;
