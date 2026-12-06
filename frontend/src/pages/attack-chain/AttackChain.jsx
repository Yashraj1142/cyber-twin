import { useEffect, useMemo, useState } from "react";
import { Waypoints } from "lucide-react";
import { useSearchParams } from "react-router-dom";

import EventEvidence from "../../components/ui/EventEvidence";
import RecordId from "../../components/ui/RecordId";
import SelectField from "../../components/ui/SelectField";
import StatusBadge from "../../components/ui/StatusBadge";
import { getAssessmentEvents, listAssessments } from "../../services/api";

const EMPTY_EVENTS = [];

function AttackChain() {
    const [searchParams, setSearchParams] = useSearchParams();
    const assessmentId = searchParams.get("assessment_id") || "";
    const [assessments, setAssessments] = useState([]);
    const [events, setEvents] = useState([]);
    const [loadedAssessmentId, setLoadedAssessmentId] = useState("");
    const [error, setError] = useState("");
    const [loadingAssessments, setLoadingAssessments] = useState(true);

    useEffect(() => {
        let mounted = true;
        listAssessments({ limit: 200 })
            .then((records) => {
                if (!mounted) return;
                setAssessments(records);
                const requested = searchParams.get("assessment_id");
                const selected = records.find((record) => record.id === requested)
                    || records.find((record) => record.status === "completed" && record.results?.red)
                    || records[0];
                if (selected && selected.id !== requested) {
                    setSearchParams({ assessment_id: selected.id }, { replace: true });
                }
            })
            .catch((requestError) => mounted && setError(requestError.message))
            .finally(() => mounted && setLoadingAssessments(false));
        return () => { mounted = false; };
    }, [searchParams, setSearchParams]);

    useEffect(() => {
        let mounted = true;
        if (!assessmentId) return () => { mounted = false; };
        getAssessmentEvents(assessmentId)
            .then((history) => {
                if (!mounted) return;
                setEvents(history.events || []);
                setLoadedAssessmentId(assessmentId);
            })
            .catch((requestError) => {
                if (!mounted) return;
                setEvents([]);
                setLoadedAssessmentId(assessmentId);
                setError(requestError.message);
            });
        return () => { mounted = false; };
    }, [assessmentId]);

    const selected = assessments.find((assessment) => assessment.id === assessmentId);
    const eventsForSelection = loadedAssessmentId === assessmentId ? events : EMPTY_EVENTS;
    const loading = loadingAssessments || Boolean(assessmentId && loadedAssessmentId !== assessmentId);
    const chainEvents = useMemo(() => eventsForSelection.filter((event) => (
        event.agent === "red" && ["red.plan.created", "red.step.started", "red.attempt", "red.step.completed", "red.assessment.completed"].includes(event.event_type)
    ) || (
        event.agent === "blue" && ["blue.alert.created", "blue.incident.updated", "blue.risk.assessed", "blue.monitoring.completed"].includes(event.event_type)
    )).sort((left, right) => new Date(left.occurred_at) - new Date(right.occurred_at)), [eventsForSelection]);
    const redSteps = selected?.results?.red?.result?.data?.results || [];
    const blue = selected?.results?.blue?.result;
    const alerts = blue?.data?.alerts || [];

    return (
        <main className="page-wrapper">
            <section className="page-header">
                <div><div className="page-eyebrow">PERSISTED RED + BLUE EVENT TIMELINE</div><h1>Attack Chain</h1><p>Chronological actions and detections from a real assessment event stream.</p></div>
                <Waypoints size={20} />
            </section>
            {error && <p role="alert" className="onboarding-error">{error}</p>}
            <section className="panel" style={{ padding: 24, marginBottom: 18 }}>
                <SelectField id="attack-chain-assessment" label="Assessment" value={assessmentId} onChange={(event) => setSearchParams(event.target.value ? { assessment_id: event.target.value } : {})}>
                    <option value="">Select an assessment</option>
                    {assessments.map((assessment) => <option key={assessment.id} value={assessment.id}>{assessment.status.toUpperCase()} · {Object.keys(assessment.agent_run_ids || {}).join(" + ").toUpperCase()} · {new Date(assessment.created_at).toLocaleString()}</option>)}
                </SelectField>
                {selected && <div className="integration-meta" style={{ marginTop: 12 }}><RecordId label="Assessment" value={selected.id} /><RecordId label="Twin" value={selected.twin_id} /><StatusBadge status={selected.status} /></div>}
                {selected && <div className="stats-grid" style={{ marginTop: 16 }}>
                    <article className="panel" style={{ padding: 14 }}><span>RED STEPS</span><h2>{redSteps.length}</h2></article>
                    <article className="panel" style={{ padding: 14 }}><span>BLUE ALERTS</span><h2>{alerts.length}</h2></article>
                    <article className="panel" style={{ padding: 14 }}><span>BLUE INCIDENTS</span><h2>{blue?.data?.incidents?.length ?? 0}</h2></article>
                    <article className="panel" style={{ padding: 14 }}><span>BLUE RISK</span><h2>{blue?.data?.risk_assessment?.score ?? "—"}</h2></article>
                </div>}
            </section>
            <section className="panel" style={{ padding: 24 }}>
                <div className="section-header"><div><span className="section-eyebrow">LIVE DATA, PERSISTED FOR REPLAY</span><h2>Red actions and Blue detections</h2></div><StatusBadge status={loading ? "loading" : "stored"}>{loading ? "Loading" : `${chainEvents.length} events`}</StatusBadge></div>
                {chainEvents.map((event) => {
                    const alert = event.data?.alert;
                    const incident = event.data?.incident;
                    const detail = alert?.title || incident?.title || event.message;
                    const severity = alert?.severity || incident?.severity;
                    return <article className="panel" key={event.event_id} style={{ padding: 14, marginTop: 10 }}>
                        <div className="integration-meta"><time>{new Date(event.occurred_at).toLocaleTimeString()}</time><StatusBadge status={event.agent}>{event.agent.toUpperCase()} · {event.event_type}</StatusBadge>{severity && <StatusBadge status={severity} />}</div>
                        <p>{detail}</p>
                        <EventEvidence data={event.data} />
                    </article>;
                })}
                {!chainEvents.length && <p>{loading ? "Loading events…" : "No Red/Blue events are available for this assessment."}</p>}
            </section>
        </main>
    );
}

export default AttackChain;
