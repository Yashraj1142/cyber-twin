import { useEffect, useState } from "react";
import { FileText } from "lucide-react";
import { Link } from "react-router-dom";

import { listAgentRuns, listAssessments } from "../../services/api";
import RecordId from "../../components/ui/RecordId";
import StatusBadge from "../../components/ui/StatusBadge";

function Reports() {
    const [runs, setRuns] = useState([]);
    const [assessments, setAssessments] = useState([]);
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        let mounted = true;
        Promise.all([listAgentRuns({ limit: 200 }), listAssessments({ limit: 200 })])
            .then(([records, assessmentRecords]) => {
                if (!mounted) return;
                setRuns(records.filter((run) => run.status === "completed"));
                setAssessments(assessmentRecords.filter((assessment) => assessment.status === "completed"));
            })
            .catch((requestError) => mounted && setError(requestError.message))
            .finally(() => mounted && setLoading(false));
        return () => { mounted = false; };
    }, []);

    function downloadAssessment(assessment) {
        const content = JSON.stringify(assessment, null, 2);
        const url = URL.createObjectURL(new Blob([content], { type: "application/json" }));
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = `cyber-twin-assessment-${assessment.id}.json`;
        anchor.click();
        URL.revokeObjectURL(url);
    }

    return (
        <main className="page-wrapper">
            <section className="page-header"><div><div className="page-eyebrow">REPORTS FROM COMPLETED RUNS</div><h1>Reports</h1><p>Open the persisted evidence and findings for a completed agent run.</p></div><FileText size={18} /></section>
            {error && <p role="alert" className="onboarding-error">{error}</p>}
            <section className="panel" style={{ padding: 24, marginBottom: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">REAL ASSESSMENT DATA</span><h2>Red + Blue reports</h2></div></div>
                {assessments.map((assessment) => {
                    const red = assessment.results?.red?.result;
                    const blue = assessment.results?.blue?.result;
                    const alerts = blue?.data?.alerts || [];
                    const score = blue?.data?.risk_assessment?.score;
                    return <article className="panel" key={assessment.id} style={{ padding: 14, marginTop: 10 }}>
                        <div className="integration-meta"><StatusBadge status={assessment.status} /><RecordId label="Assessment" value={assessment.id} /><RecordId label="Twin" value={assessment.twin_id} /><time>{new Date(assessment.updated_at).toLocaleString()}</time></div>
                        <h2>Red + Blue assessment</h2>
                        <p>{red?.summary || "Red result unavailable."} {blue?.summary || "Blue result unavailable."}</p>
                        <div className="integration-meta"><span>{red?.findings?.length || 0} Red findings</span><span>{alerts.length} Blue alerts</span><span>Blue risk {Number.isFinite(Number(score)) ? `${score}/100` : "unavailable"}</span></div>
                        {alerts.slice(0, 3).map((alert) => <div className="integration-meta" key={alert.alert_id} style={{ marginTop: 8 }}><span>{alert.title || alert.attack_type}</span><StatusBadge status={alert.severity} /></div>)}
                        <div className="integration-meta" style={{ marginTop: 12 }}>
                            <Link className="secondary-button" to={`/attack-chain?assessment_id=${encodeURIComponent(assessment.id)}`}>View attack chain</Link>
                            <button className="icon-text-button" type="button" onClick={() => downloadAssessment(assessment)}>Download report JSON</button>
                        </div>
                    </article>;
                })}
                {!assessments.length && <p>{loading ? "Loading completed assessments…" : "No completed Red + Blue assessments are available yet."}</p>}
            </section>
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
