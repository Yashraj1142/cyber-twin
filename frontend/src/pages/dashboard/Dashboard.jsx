import { useEffect, useMemo, useState } from "react";
import { Activity, ArrowUpRight, BrainCircuit, ShieldAlert, ShieldCheck, Skull } from "lucide-react";
import { Link } from "react-router-dom";

import StatCard from "../../components/common/StatCard";
import AgentBadge from "../../components/common/AgentBadge";
import SectionHeader from "../../components/common/SectionHeader";
import { listAgentEvents, listAgentRuns } from "../../services/api";
import RecordId from "../../components/ui/RecordId";
import StatusBadge from "../../components/ui/StatusBadge";

function Dashboard() {
    const [runs, setRuns] = useState([]);
    const [events, setEvents] = useState([]);
    const [error, setError] = useState("");

    useEffect(() => {
        let mounted = true;
        const refresh = async () => {
            try {
                const [runRecords, eventRecords] = await Promise.all([
                    listAgentRuns({ limit: 100 }),
                    listAgentEvents({ limit: 100 }),
                ]);
                if (mounted) {
                    setRuns(runRecords);
                    setEvents(eventRecords);
                    setError("");
                }
            } catch (requestError) {
                if (mounted) setError(requestError.message);
            }
        };
        refresh();
        const timer = window.setInterval(refresh, 5000);
        return () => { mounted = false; window.clearInterval(timer); };
    }, []);

    const findings = useMemo(() => events.filter((event) => event.event_type.includes("finding")), [events]);
    const activeRuns = runs.filter((run) => ["queued", "running"].includes(run.status));
    const completedRuns = runs.filter((run) => run.status === "completed");
    const latestByAgent = Object.fromEntries(["red", "blue", "purple"].map((agent) => [
        agent,
        runs.find((run) => run.agent === agent),
    ]));

    return (
        <div className="dashboard-page animate-fade">
            <div className="page-heading-row">
                <div>
                    <div className="page-eyebrow">SECURITY OPERATIONS / OVERVIEW</div>
                    <h1>Command Center</h1>
                    <p>Run status and activity reported by connected agent adapters.</p>
                </div>
                <Link className="primary-button" to="/simulations">View agent runs <ArrowUpRight size={14} /></Link>
            </div>

            {error && <div role="alert" className="onboarding-error">Live data unavailable: {error}</div>}

            <div className="stats-grid dashboard-stats-grid">
                <StatCard label="RECENT RUNS" value={String(runs.length)} description="Persisted agent runs" icon={Activity} />
                <StatCard label="ACTIVE RUNS" value={String(activeRuns.length)} description="Queued or running" icon={Skull} />
                <StatCard label="COMPLETED" value={String(completedRuns.length)} description="Recorded completed runs" icon={ShieldCheck} />
                <StatCard label="FINDINGS" value={String(findings.length)} description="Persisted finding events" icon={ShieldAlert} />
            </div>

            <div className="dashboard-main-grid">
                <section className="panel">
                    <SectionHeader eyebrow="AGENT RUNS" title="Connected agent status" />
                    <div className="agent-flow">
                        {["red", "blue", "purple"].map((agent) => {
                            const run = latestByAgent[agent];
                            return (
                                <div className={`flow-agent ${agent}-flow`} key={agent}>
                                    <div className="flow-agent-icon">
                                        {agent === "red" ? <Skull size={22} /> : agent === "blue" ? <ShieldCheck size={22} /> : <BrainCircuit size={22} />}
                                    </div>
                                    <AgentBadge type={agent} />
                                    {run ? <StatusBadge status={run.status} /> : <StatusBadge status="idle">No run data</StatusBadge>}
                                    <span>{run ? <><RecordId label="Run" value={run.id} /> · {new Date(run.updated_at).toLocaleString()}</> : "No registered run has reported data."}</span>
                                </div>
                            );
                        })}
                    </div>
                </section>

                <section className="panel">
                    <SectionHeader eyebrow="FINDINGS" title="Latest recorded findings" />
                    {findings.slice(0, 5).map((event) => (
                        <article className="finding-row" key={event.event_id}>
                            <div className="finding-icon medium"><ShieldAlert size={15} /></div>
                            <div><strong>{event.message}</strong><span>{event.agent.toUpperCase()} · <RecordId label="Run" value={event.run_id} /></span></div>
                        </article>
                    ))}
                    {!findings.length && <p>No agent findings have been recorded.</p>}
                </section>
            </div>

            <section className="panel">
                <SectionHeader eyebrow="PERSISTED EVENT FEED" title="Latest security activity" action={<Link className="icon-text-button" to="/simulations">All runs <ArrowUpRight size={13} /></Link>} />
                <div className="event-list">
                    {events.slice(0, 12).map((event) => (
                        <div className="event-row" key={event.event_id}>
                            <span className="event-time">{new Date(event.occurred_at).toLocaleTimeString()}</span>
                            <div className={`event-agent ${event.agent}`} />
                            <div className="event-content"><strong>{event.message}</strong><span>{event.agent.toUpperCase()} · {event.event_type} · <RecordId label="Run" value={event.run_id} /></span></div>
                            <ArrowUpRight size={13} className="event-arrow" />
                        </div>
                    ))}
                    {!events.length && <p>No agent events have been recorded yet.</p>}
                </div>
            </section>
        </div>
    );
}

export default Dashboard;
