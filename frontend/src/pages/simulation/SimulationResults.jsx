import { useEffect, useState } from "react";
import { ArrowLeft, ShieldAlert } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { getAgentRun, getAgentRunEvents } from "../../services/api";
import EventEvidence from "../../components/ui/EventEvidence";
import RecordId from "../../components/ui/RecordId";
import StatusBadge from "../../components/ui/StatusBadge";

function SimulationResults() {
    const { simulationId } = useParams();
    const [run, setRun] = useState(null);
    const [events, setEvents] = useState([]);
    const [error, setError] = useState("");

    useEffect(() => {
        let mounted = true;
        Promise.all([getAgentRun(simulationId), getAgentRunEvents(simulationId)])
            .then(([runRecord, history]) => {
                if (mounted) { setRun(runRecord); setEvents(history.events); }
            })
            .catch((requestError) => mounted && setError(requestError.message));
        return () => { mounted = false; };
    }, [simulationId]);

    const findings = events.filter((event) => event.event_type.includes("finding"));

    return (
        <main className="page-wrapper">
            <Link to={`/simulations/${simulationId}`} className="icon-text-button"><ArrowLeft size={14} /> Run details</Link>
            <section className="page-header"><div><div className="page-eyebrow">EVIDENCE FROM STORED EVENTS</div><h1>{run ? `${run.agent.toUpperCase()} run results` : "Loading results…"}</h1>{run && <div className="integration-meta"><RecordId label="Run" value={run.id} /><RecordId label="Twin" value={run.twin_id} /><StatusBadge status={run.status} /></div>}</div></section>
            {error && <p role="alert" className="onboarding-error">{error}</p>}
            <section className="panel" style={{ padding: 24 }}>
                <div className="section-header"><div><span className="section-eyebrow">FINDINGS</span><h2>{findings.length} recorded findings</h2></div><ShieldAlert size={16} /></div>
                {findings.map((event) => <article className="panel" key={event.event_id} style={{ padding: 14, marginTop: 10 }}><div className="integration-meta"><StatusBadge status={event.agent}>{event.agent.toUpperCase()}</StatusBadge><time>{new Date(event.occurred_at).toLocaleString()}</time></div><p>{event.message}</p><EventEvidence data={event.data} label="Finding evidence" /></article>)}
                {!findings.length && <p>No finding events were returned for this run.</p>}
            </section>
            <section className="panel" style={{ padding: 24, marginTop: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">RAW OBSERVATIONS</span><h2>{events.length} stored events</h2></div></div>
                {events.map((event) => <article key={event.event_id} style={{ marginBottom: 9 }}><div className="integration-meta"><StatusBadge status={event.event_type}>{event.event_type}</StatusBadge><span>{event.message}</span></div><EventEvidence data={event.data} /></article>)}
            </section>
        </main>
    );
}

export default SimulationResults;
