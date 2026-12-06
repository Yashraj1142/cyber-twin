import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, Box, Play, RefreshCw, Server, Shield } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { getApplication, listAgentEvents, listAgentRuns, updateApplicationLifecycle } from "../../services/api";
import EventEvidence from "../../components/ui/EventEvidence";
import RecordId from "../../components/ui/RecordId";
import StatusBadge from "../../components/ui/StatusBadge";

function DigitalTwin() {
    const { twinId } = useParams();
    const [application, setApplication] = useState(null);
    const [runs, setRuns] = useState([]);
    const [events, setEvents] = useState([]);
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");

    const refresh = useCallback(async () => {
        const [record, runRecords, eventRecords] = await Promise.all([
            getApplication(twinId),
            listAgentRuns({ applicationId: twinId, limit: 50 }),
            listAgentEvents({ applicationId: twinId, limit: 50 }),
        ]);
        setApplication(record);
        setRuns(runRecords);
        setEvents(eventRecords);
    }, [twinId]);

    useEffect(() => {
        let mounted = true;
        const load = () => refresh()
            .catch((requestError) => mounted && setError(requestError.message))
            .finally(() => mounted && setLoading(false));
        const onVisibilityChange = () => {
            if (document.visibilityState === "visible") load();
        };
        load();
        const interval = window.setInterval(() => {
            if (document.visibilityState === "visible") load();
        }, 5000);
        window.addEventListener("focus", load);
        document.addEventListener("visibilitychange", onVisibilityChange);
        return () => {
            mounted = false;
            window.clearInterval(interval);
            window.removeEventListener("focus", load);
            document.removeEventListener("visibilitychange", onVisibilityChange);
        };
    }, [refresh]);

    async function lifecycle(action) {
        setBusy(true);
        setError("");
        try {
            setApplication(await updateApplicationLifecycle(twinId, action));
        } catch (requestError) {
            setError(requestError.message);
        } finally {
            setBusy(false);
        }
    }

    if (loading && !application) return <main className="page-wrapper"><p>Loading Docker Twin…</p></main>;
    if (!application) return <main className="page-wrapper"><h1>Digital Twin unavailable</h1><p role="alert">{error || "Application was not found."}</p><Link to="/applications/new">Upload an application</Link></main>;

    return (
        <main className="page-wrapper twin-page">
            <section className="page-header">
                <div><div className="page-eyebrow">UPLOADED DOCKER APPLICATION</div><h1>{application.name}</h1><div className="integration-meta"><RecordId label="Twin" value={application.twin_id || application.id} /><RecordId label="Application" value={application.id} /></div></div>
                <div className="heading-actions">
                    <button className="secondary-button" onClick={() => refresh().catch((requestError) => setError(requestError.message))}><RefreshCw size={14} /> Refresh</button>
                    {application.status === "running"
                        ? <button className="secondary-button" disabled={busy} onClick={() => lifecycle("stop")}>Stop Twin</button>
                        : <button className="primary-button" disabled={busy} onClick={() => lifecycle("start")}><Play size={14} /> Start Twin</button>}
                    <Link className="primary-button" to={`/red-agent?application_id=${encodeURIComponent(application.id)}`}>Run Agent</Link>
                </div>
            </section>
            {error && <p role="alert" className="onboarding-error"><AlertTriangle size={14} /> {error}</p>}

            <section className="stats-grid">
                <article className="panel"><span>DOCKER STATE</span><h2><StatusBadge status={application.status} /></h2><small>Lifecycle state reported by the Twin manager</small></article>
                <article className="panel"><span>BUILD STATE</span><h2><StatusBadge status={application.build_status} /></h2><small>{application.build_error || <RecordId label="Build" value={application.build_id} />}</small></article>
                <article className="panel"><span>AGENT RUNS</span><h2>{runs.length}</h2><small>Persisted runs for this application</small></article>
                <article className="panel"><span>EVENTS</span><h2>{events.length}</h2><small>Persisted agent events</small></article>
            </section>

            <section className="panel" style={{ padding: 24, marginTop: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">SERVICES RETURNED BY THE BACKEND</span><h2>Published Twin endpoints</h2></div><Server size={16} /></div>
                <div className="agent-flow">
                    {application.target_url && <div className="flow-agent"><Box size={20} /><strong>Uploaded application</strong><a className="integration-endpoint" href={application.target_url} target="_blank" rel="noreferrer">{application.target_url}</a></div>}
                    {application.demo_url && <div className="flow-agent"><Shield size={20} /><strong>Optional demo target</strong><a className="integration-endpoint" href={application.demo_url} target="_blank" rel="noreferrer">{application.demo_url}</a></div>}
                    {!application.target_url && <p>No application endpoint is currently published.</p>}
                </div>
                <p>Container-level health probes, service discovery, and a detailed network topology are not exposed by the current API.</p>
            </section>

            <section className="panel" style={{ padding: 24, marginTop: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">RECENT ACTIVITY</span><h2>Runs and events</h2></div><Activity size={16} /></div>
                {events.slice(0, 20).map((event) => <article key={event.event_id} className="event-row"><span className="event-time">{new Date(event.occurred_at).toLocaleTimeString()}</span><div className={`event-agent ${event.agent}`} /><div className="event-content"><strong>{event.message}</strong><span className="integration-meta">{event.agent} · {event.event_type} <RecordId label="Run" value={event.run_id} /></span><EventEvidence data={event.data} /></div></article>)}
                {!events.length && <p>No agent activity is recorded for this Twin yet.</p>}
            </section>
        </main>
    );
}

export default DigitalTwin;
