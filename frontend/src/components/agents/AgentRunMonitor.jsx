import { useCallback, useEffect, useRef, useState } from "react";
import { Activity, AlertTriangle, Play, Terminal } from "lucide-react";

import {
    createAgentRun,
    getAgentRun,
    getAgentRunEvents,
    listAgents,
    listAgentRuns,
    listApplications,
    streamAgentRun,
} from "../../services/api";
import EventEvidence from "../ui/EventEvidence";
import RecordId from "../ui/RecordId";
import SelectField from "../ui/SelectField";
import StatusBadge from "../ui/StatusBadge";

function AgentRunMonitor({ agent, title, description }) {
    const [applications, setApplications] = useState([]);
    const [runs, setRuns] = useState([]);
    const [availableAgents, setAvailableAgents] = useState([]);
    const [applicationId, setApplicationId] = useState(() => new URLSearchParams(window.location.search).get("application_id") || "");
    const [targetProfile, setTargetProfile] = useState(agent === "red" ? "demo" : "application");
    const [activeRun, setActiveRun] = useState(null);
    const [events, setEvents] = useState([]);
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(true);
    const [starting, setStarting] = useState(false);
    const socketRef = useRef(null);

    const refresh = useCallback(async () => {
        const [apps, registry, runRecords] = await Promise.all([
            listApplications(), listAgents(), listAgentRuns({ agent, limit: 100 }),
        ]);
        const ready = apps.filter((item) => item.status === "running" && item.build_status === "ready");
        setApplications(ready);
        setAvailableAgents(registry.available || []);
        setRuns(runRecords);
        setApplicationId((current) => ready.some((item) => item.id === current) ? current : ready[0]?.id || "");
    }, [agent]);

    useEffect(() => {
        let mounted = true;
        refresh().catch((requestError) => mounted && setError(requestError.message))
            .finally(() => mounted && setLoading(false));
        return () => {
            mounted = false;
            socketRef.current?.close();
        };
    }, [refresh]);

    const receiveEvent = useCallback((event) => {
        setEvents((current) => current.some((item) => item.event_id === event.event_id)
            ? current : [...current, event]);
        if (["run.completed", "run.failed"].includes(event.event_type)) {
            setActiveRun((current) => current && {
                ...current,
                status: event.event_type === "run.completed" ? "completed" : "failed",
            });
            refresh().catch((requestError) => setError(requestError.message));
        }
    }, [refresh]);

    async function openRun(runId) {
        setError("");
        socketRef.current?.close();
        try {
            const [run, history] = await Promise.all([getAgentRun(runId), getAgentRunEvents(runId)]);
            setActiveRun(run);
            setEvents(history.events);
            if (["queued", "running"].includes(run.status)) {
                socketRef.current = streamAgentRun(run.id, {
                    onEvent: receiveEvent,
                    onError: (streamError) => setError(streamError.message),
                });
            }
        } catch (requestError) {
            setError(requestError.message);
        }
    }

    async function startRun() {
        setError("");
        setEvents([]);
        setStarting(true);
        socketRef.current?.close();
        try {
            const run = await createAgentRun({ applicationId, agent, targetProfile });
            setActiveRun(run);
            socketRef.current = streamAgentRun(run.id, {
                onEvent: receiveEvent,
                onError: (streamError) => setError(streamError.message),
                onClose: () => setStarting(false),
            });
            refresh().catch((requestError) => setError(requestError.message));
        } catch (requestError) {
            setError(requestError.message);
            setStarting(false);
        }
    }

    const isAvailable = availableAgents.includes(agent);
    const isStandaloneSupported = agent === "red";
    const isActive = activeRun && ["queued", "running"].includes(activeRun.status);
    const selectedApp = applications.find((item) => item.id === applicationId);
    const selectedTargetUrl = targetProfile === "demo" ? selectedApp?.demo_url : selectedApp?.target_url;
    const findings = events.filter((event) => event.event_type.includes("finding"));

    return (
        <main className="page-wrapper">
            <section className="page-header">
                <div>
                    <div className="page-eyebrow"><Activity size={14} /> {agent.toUpperCase()} AGENT</div>
                    <h1>{title}</h1>
                    <p>{description}</p>
                </div>
                <StatusBadge status={!isAvailable ? "adapter-not-registered" : isStandaloneSupported ? "ready" : "assessment-required"}>{!isAvailable ? "Adapter not registered" : isStandaloneSupported ? "Adapter ready" : "Assessment required"}</StatusBadge>
            </section>

            <section className="panel" style={{ padding: 24, marginBottom: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">DOCKER TWIN</span><h2>Start a real agent run</h2></div><Play size={17} /></div>
                <SelectField id={`${agent}-application`} label="Running uploaded application" value={applicationId} onChange={(event) => setApplicationId(event.target.value)}>
                    <option value="">Select a running Twin</option>
                    {applications.map((application) => <option key={application.id} value={application.id}>{application.name}</option>)}
                </SelectField>
                {agent === "red" && <SelectField id="red-target-profile" label="Target profile" value={targetProfile} onChange={(event) => setTargetProfile(event.target.value)}>
                    <option value="demo" disabled={!selectedApp?.demo_url}>Demo login service</option>
                </SelectField>}
                {selectedApp && selectedTargetUrl && <div className="integration-meta"><RecordId label="Application" value={selectedApp.id} />Backend-resolved target <a className="integration-endpoint" href={selectedTargetUrl} target="_blank" rel="noreferrer">{selectedTargetUrl}</a></div>}
                {!loading && !applications.length && <p>No running Docker Twins found. Upload and start an application first.</p>}
                {!loading && !isAvailable && <p>This agent branch is not registered in the backend yet. The page will show its real events after the adapter is integrated.</p>}
                {isAvailable && !isStandaloneSupported && <p>This agent runs inside a coordinated assessment. Start it from Simulations with the required agents.</p>}
                <button className="primary-button" onClick={startRun} disabled={!isStandaloneSupported || !applicationId || (targetProfile === "demo" && !selectedApp?.demo_url) || !isAvailable || starting || isActive}>
                    <Play size={14} /> {starting || isActive ? "Run in progress…" : `Start ${title} run`}
                </button>
                {error && <p role="alert" className="onboarding-error"><AlertTriangle size={14} /> {error}</p>}
            </section>

            <section className="panel" style={{ padding: 24 }}>
                <div className="section-header"><div><span className="section-eyebrow">LIVE EVENT STREAM</span><h2>Agent events</h2>{activeRun && <RecordId label="Run" value={activeRun.id} />}</div><StatusBadge status={activeRun?.status || "idle"} /></div>
                {events.map((event) => (
                    <article className="panel" key={event.event_id} style={{ marginTop: 10, padding: 12 }}>
                        <div className="integration-meta"><time>{new Date(event.occurred_at).toLocaleTimeString()}</time><StatusBadge status={event.event_type}>{event.event_type}</StatusBadge></div>
                        <p>{event.message}</p>
                        <EventEvidence data={event.data} />
                    </article>
                ))}
                {!events.length && <p><Terminal size={14} /> No run events recorded yet.</p>}
                {findings.length > 0 && <p>{findings.length} findings in this run.</p>}
            </section>

            <section className="panel" style={{ padding: 24, marginTop: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">RUN HISTORY</span><h2>Persisted {agent} runs</h2></div></div>
                {runs.length ? <div className="agent-run-history">{runs.map((run) => <button className="secondary-button agent-run-history-item" key={run.id} onClick={() => openRun(run.id)}><RecordId label="Run" value={run.id} /><span className="integration-meta"><StatusBadge status={run.status} />{new Date(run.created_at).toLocaleString()}</span></button>)}</div> : <p>No recorded runs for this agent.</p>}
            </section>
        </main>
    );
}

export default AgentRunMonitor;
