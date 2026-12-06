import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, Box, RefreshCw, Server } from "lucide-react";
import { Link } from "react-router-dom";

import { listAgentRuns, listApplications } from "../../services/api";
import RecordId from "../../components/ui/RecordId";
import StatusBadge from "../../components/ui/StatusBadge";

function DigitalTwins() {
    const [applications, setApplications] = useState([]);
    const [runs, setRuns] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const refresh = useCallback(async () => {
        setError("");
        const [appRecords, runRecords] = await Promise.all([
            listApplications(),
            listAgentRuns({ limit: 500 }),
        ]);
        setApplications(appRecords);
        setRuns(runRecords);
    }, []);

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

    // The API returns newest-created applications first. Keep this view focused on
    // the current Twin; older running environments remain available from their details.
    const activeApplications = applications
        .filter((application) => application.status === "running" && application.build_status === "ready")
        .sort((left, right) => new Date(right.created_at) - new Date(left.created_at))
        .slice(0, 1);
    const activeApplicationIds = new Set(activeApplications.map((application) => application.id));
    const liveRuns = runs.filter((run) => activeApplicationIds.has(run.application_id) && ["queued", "running"].includes(run.status));
    const publishedEndpoints = activeApplications.reduce((total, application) => total + Number(Boolean(application.target_url)) + Number(Boolean(application.demo_url)), 0);

    return (
        <main className="page-wrapper">
            <section className="page-header">
                <div>
                    <div className="page-eyebrow"><Box size={14} /> ACTIVE DIGITAL TWIN ENVIRONMENTS</div>
                    <h1>Active Twin</h1>
                    <p>The most recently uploaded ready, running Docker application. Open it to view details and activity.</p>
                </div>
                <button className="secondary-button" onClick={() => refresh().catch((requestError) => setError(requestError.message))}>
                    <RefreshCw size={14} /> Refresh
                </button>
            </section>

            {error && <p role="alert" className="onboarding-error"><AlertTriangle size={14} /> {error}</p>}

            <section className="stats-grid">
                <article className="panel"><span>CURRENT ACTIVE TWIN</span><h2>{activeApplications.length}</h2><small>Most recently uploaded and running</small></article>
                <article className="panel"><span>LIVE AGENT RUNS</span><h2>{liveRuns.length}</h2><small>Queued or running on active Twins</small></article>
                <article className="panel"><span>PUBLISHED ENDPOINTS</span><h2>{publishedEndpoints}</h2><small>Application and optional demo URLs</small></article>
            </section>

            <section className="panel" style={{ padding: 24, marginTop: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">CURRENT ENVIRONMENT</span><h2>Active Docker Twin</h2></div><Activity size={16} /></div>
                {loading && <p>Loading applications from the backend…</p>}
                {!loading && !error && activeApplications.length === 0 && <p>No ready, running Twins right now. Start a saved Twin from the sidebar environment card or <Link to="/applications/new">upload an application</Link>.</p>}
                <div className="twin-list-grid" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 14 }}>
                    {activeApplications.map((application) => {
                        return (
                            <article className="panel twin-list-card" key={application.id} style={{ padding: 18, display: "grid", gap: 10 }}>
                                <div className="section-header">
                                    <div><span className="section-eyebrow">CURRENT ACTIVE ENVIRONMENT</span><h3>{application.name}</h3><StatusBadge status="running">Running · ready</StatusBadge></div>
                                    <Server size={18} />
                                </div>
                                <RecordId label="Twin ID" value={application.twin_id || application.id} />
                                {application.target_url && <a href={application.target_url} target="_blank" rel="noreferrer">Open application</a>}
                                <Link className="primary-button" to={`/digital-twin/${encodeURIComponent(application.twin_id || application.id)}`}>Open Twin details</Link>
                            </article>
                        );
                    })}
                </div>
            </section>
        </main>
    );
}

export default DigitalTwins;
