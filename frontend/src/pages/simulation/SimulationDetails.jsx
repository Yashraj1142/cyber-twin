import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Terminal } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { getAgentRun, getAgentRunEvents, streamAgentRun } from "../../services/api";
import EventEvidence from "../../components/ui/EventEvidence";
import RecordId from "../../components/ui/RecordId";
import StatusBadge from "../../components/ui/StatusBadge";

function SimulationDetails() {
    const { simulationId } = useParams();
    const [run, setRun] = useState(null);
    const [events, setEvents] = useState([]);
    const [error, setError] = useState("");

    const appendEvent = useCallback((event) => {
        setEvents((current) => current.some((item) => item.event_id === event.event_id) ? current : [...current, event]);
        if (["run.completed", "run.failed"].includes(event.event_type)) {
            getAgentRun(simulationId).then(setRun).catch((requestError) => setError(requestError.message));
        }
    }, [simulationId]);

    useEffect(() => {
        let socket;
        let mounted = true;
        Promise.all([getAgentRun(simulationId), getAgentRunEvents(simulationId)])
            .then(([runRecord, history]) => {
                if (!mounted) return;
                setRun(runRecord);
                setEvents(history.events);
                if (["queued", "running"].includes(runRecord.status)) {
                    socket = streamAgentRun(runRecord.id, {
                        onEvent: appendEvent,
                        onError: (streamError) => setError(streamError.message),
                    });
                }
            })
            .catch((requestError) => mounted && setError(requestError.message));
        return () => { mounted = false; socket?.close(); };
    }, [simulationId, appendEvent]);

    return (
        <main className="page-wrapper">
            <Link to="/simulations" className="icon-text-button"><ArrowLeft size={14} /> Agent runs</Link>
            <section className="page-header"><div><div className="page-eyebrow">PERSISTED AGENT RUN</div><h1>{run ? `${run.agent.toUpperCase()} agent run` : "Loading run…"}</h1>{run && <div className="integration-meta"><RecordId label="Run" value={run.id} /><RecordId label="Twin" value={run.twin_id} /><StatusBadge status={run.status} /></div>}</div><Link to={`/simulations/${simulationId}/results`} className="secondary-button">View results</Link></section>
            {error && <p role="alert" className="onboarding-error">{error}</p>}
            <section className="panel" style={{ padding: 24 }}>
                <div className="section-header"><div><span className="section-eyebrow">LIVE / STORED</span><h2>Agent event stream</h2></div><Terminal size={16} /></div>
                {events.map((event) => <article className="panel" key={event.event_id} style={{ padding: 12, marginTop: 10 }}><div className="integration-meta"><time>{new Date(event.occurred_at).toLocaleString()}</time><StatusBadge status={event.event_type}>{event.event_type}</StatusBadge></div><p>{event.message}</p><EventEvidence data={event.data} /></article>)}
                {!events.length && <p>No events have been reported for this run.</p>}
            </section>
        </main>
    );
}

export default SimulationDetails;
