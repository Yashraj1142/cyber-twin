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

    const result = run?.result || {};
    const findings = result.findings || [];
    const redSteps = result.data?.results || [];
    const blueAlerts = result.data?.alerts || [];
    const blueIncidents = result.data?.incidents || [];

    return (
        <main className="page-wrapper">
            <Link to={`/simulations/${simulationId}`} className="icon-text-button"><ArrowLeft size={14} /> Run details</Link>
            <section className="page-header"><div><div className="page-eyebrow">EVIDENCE FROM STORED EVENTS</div><h1>{run ? `${run.agent.toUpperCase()} run results` : "Loading results…"}</h1>{run && <div className="integration-meta"><RecordId label="Run" value={run.id} /><RecordId label="Twin" value={run.twin_id} /><StatusBadge status={run.status} /></div>}</div></section>
            {error && <p role="alert" className="onboarding-error">{error}</p>}
            {result.summary && <section className="panel" style={{ padding: 24, marginBottom: 18 }}><div className="section-header"><div><span className="section-eyebrow">PERSISTED RESULT</span><h2>Run summary</h2></div><StatusBadge status={run?.status} /></div><p>{result.summary}</p></section>}
            <section className="panel" style={{ padding: 24 }}>
                <div className="section-header"><div><span className="section-eyebrow">FINDINGS</span><h2>{findings.length} recorded findings</h2></div><ShieldAlert size={16} /></div>
                {findings.map((finding) => <article className="panel" key={finding.finding_id} style={{ padding: 14, marginTop: 10 }}><div className="integration-meta"><strong>{finding.title}</strong><StatusBadge status={finding.severity} /><StatusBadge status={finding.status} /></div><p>{finding.description}</p><EventEvidence data={finding.evidence} label="Finding evidence" /></article>)}
                {redSteps.map((step) => <article className="panel" key={step.step_id} style={{ padding: 14, marginTop: 10 }}><div className="integration-meta"><strong>{step.step_id} · {step.action}</strong><StatusBadge status={step.outcome} /></div><p>{step.message}</p><EventEvidence data={step.data} label="Step evidence" /></article>)}
                {blueAlerts.map((alert) => <article className="panel" key={alert.alert_id} style={{ padding: 14, marginTop: 10 }}><div className="integration-meta"><strong>{alert.title || alert.attack_type}</strong><StatusBadge status={alert.severity} /></div><p>{alert.description}</p><EventEvidence data={alert.evidence} label="Alert evidence" /></article>)}
                {blueIncidents.length > 0 && <p>{blueIncidents.length} incidents · risk {result.data?.risk_assessment?.level || "unknown"} ({result.data?.risk_assessment?.score ?? "—"}/100)</p>}
                {!findings.length && !redSteps.length && !blueAlerts.length && <p>No structured result details were returned for this run.</p>}
            </section>
            <section className="panel" style={{ padding: 24, marginTop: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">RAW OBSERVATIONS</span><h2>{events.length} stored events</h2></div></div>
                {events.map((event) => <article key={event.event_id} style={{ marginBottom: 9 }}><div className="integration-meta"><StatusBadge status={event.event_type}>{event.event_type}</StatusBadge><span>{event.message}</span></div><EventEvidence data={event.data} /></article>)}
            </section>
        </main>
    );
}

export default SimulationResults;
