import { useEffect, useState } from "react";
import { FileText } from "lucide-react";
import { Link } from "react-router-dom";

import { listAgentRuns } from "../../services/api";
import RecordId from "../../components/ui/RecordId";
import StatusBadge from "../../components/ui/StatusBadge";

function Reports() {
    const [runs, setRuns] = useState([]);
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        let mounted = true;
        listAgentRuns({ limit: 200 })
            .then((records) => mounted && setRuns(records.filter((run) => run.status === "completed")))
            .catch((requestError) => mounted && setError(requestError.message))
            .finally(() => mounted && setLoading(false));
        return () => { mounted = false; };
    }, []);

    return (
        <main className="page-wrapper">
            <section className="page-header"><div><div className="page-eyebrow">REPORTS FROM COMPLETED RUNS</div><h1>Reports</h1><p>Open the persisted evidence and findings for a completed agent run.</p></div><FileText size={18} /></section>
            {error && <p role="alert" className="onboarding-error">{error}</p>}
            <section className="panel" style={{ padding: 24 }}>
                {runs.map((run) => <article className="panel" key={run.id} style={{ padding: 14, marginBottom: 10 }}>
                    <div className="integration-meta"><StatusBadge status={run.agent}>{run.agent.toUpperCase()}</StatusBadge><StatusBadge status={run.status} /><time>{new Date(run.updated_at).toLocaleString()}</time></div>
                    <h2>Completed run</h2>
                    <div className="integration-meta"><RecordId label="Run" value={run.id} /><RecordId label="Twin" value={run.twin_id} /></div>
                    <Link className="secondary-button" to={`/simulations/${run.id}/results`}>View evidence report</Link>
                </article>)}
                {!runs.length && <p>{loading ? "Loading completed runs…" : "No completed agent runs are available for reporting."}</p>}
            </section>
        </main>
    );
}

export default Reports;
