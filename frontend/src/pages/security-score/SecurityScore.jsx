import { useEffect, useMemo, useState } from "react";
import { Gauge, ShieldAlert } from "lucide-react";
import { Link } from "react-router-dom";

import RecordId from "../../components/ui/RecordId";
import StatusBadge from "../../components/ui/StatusBadge";
import { listAssessments } from "../../services/api";

function blueResult(assessment) {
    return assessment?.results?.blue?.status === "completed"
        ? assessment.results.blue.result
        : null;
}

function SecurityScore() {
    const [assessments, setAssessments] = useState([]);
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        let mounted = true;
        const refresh = () => listAssessments({ limit: 200 })
            .then((records) => mounted && setAssessments(records))
            .catch((requestError) => mounted && setError(requestError.message))
            .finally(() => mounted && setLoading(false));
        refresh();
        const timer = window.setInterval(refresh, 10000);
        return () => { mounted = false; window.clearInterval(timer); };
    }, []);

    const scoredAssessments = useMemo(() => assessments
        .filter((assessment) => assessment.status === "completed" && blueResult(assessment))
        .sort((left, right) => new Date(right.updated_at) - new Date(left.updated_at)), [assessments]);
    const latest = scoredAssessments[0];
    const latestBlue = blueResult(latest);
    const riskScore = Number(latestBlue?.data?.risk_assessment?.score);
    const hasRiskScore = Number.isFinite(riskScore);
    const securityScore = hasRiskScore ? Math.max(0, Math.min(100, 100 - riskScore)) : null;

    return (
        <main className="page-wrapper">
            <section className="page-header">
                <div><div className="page-eyebrow">FROM COMPLETED ASSESSMENTS</div><h1>Security Score</h1><p>Score is derived from Blue’s persisted risk assessment: 100 minus the observed risk score.</p></div>
                <Gauge size={20} />
            </section>
            {error && <p role="alert" className="onboarding-error">{error}</p>}
            {latest && <section className="panel" style={{ padding: 24, marginBottom: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">LATEST COMPLETED ASSESSMENT</span><h2>{latest.name || "Red + Blue assessment"}</h2></div><StatusBadge status={latest.status} /></div>
                <div className="integration-meta"><RecordId label="Assessment" value={latest.id} /><RecordId label="Twin" value={latest.twin_id} /><time>{new Date(latest.updated_at).toLocaleString()}</time></div>
                <div className="stats-grid" style={{ marginTop: 18 }}>
                    <article className="panel" style={{ padding: 16 }}><span>SECURITY SCORE</span><h2>{securityScore ?? "—"}<small>/100</small></h2><p>Higher is better under this demo formula.</p></article>
                    <article className="panel" style={{ padding: 16 }}><span>BLUE RISK</span><h2>{hasRiskScore ? `${riskScore}/100` : "—"}</h2><p>{latestBlue?.data?.risk_assessment?.level || "No risk result"}</p></article>
                    <article className="panel" style={{ padding: 16 }}><span>BLUE ALERTS</span><h2>{latestBlue?.data?.alerts?.length ?? 0}</h2><p>Observed during the assessment window.</p></article>
                    <article className="panel" style={{ padding: 16 }}><span>RED FINDINGS</span><h2>{latest.results?.red?.result?.findings?.length ?? 0}</h2><p>Returned by the Red adapter.</p></article>
                </div>
                <p>{latestBlue?.data?.risk_assessment?.rationale || "Blue did not return a risk rationale."}</p>
                <Link className="secondary-button" to={`/attack-chain?assessment_id=${encodeURIComponent(latest.id)}`}>View assessment chain</Link>
            </section>}

            <section className="panel" style={{ padding: 24 }}>
                <div className="section-header"><div><span className="section-eyebrow">SCORE HISTORY</span><h2>Completed assessments</h2></div><ShieldAlert size={16} /></div>
                {scoredAssessments.map((assessment) => {
                    const blue = blueResult(assessment);
                    const risk = Number(blue?.data?.risk_assessment?.score);
                    const score = Number.isFinite(risk) ? Math.max(0, 100 - risk) : null;
                    return <article className="panel" key={assessment.id} style={{ padding: 14, marginTop: 10 }}>
                        <div className="integration-meta"><RecordId label="Assessment" value={assessment.id} /><StatusBadge status={blue?.data?.risk_assessment?.level || "unknown"} /><time>{new Date(assessment.updated_at).toLocaleString()}</time></div>
                        <p>Security score {score ?? "—"}/100 · Blue risk {Number.isFinite(risk) ? `${risk}/100` : "unavailable"} · {blue?.data?.alerts?.length ?? 0} alerts</p>
                        <Link className="icon-text-button" to={`/attack-chain?assessment_id=${encodeURIComponent(assessment.id)}`}>Open assessment chain</Link>
                    </article>;
                })}
                {!scoredAssessments.length && <p>{loading ? "Loading assessment results…" : "No completed assessment has a Blue risk score yet. Run Red + Blue from Simulations first."}</p>}
            </section>
        </main>
    );
}

export default SecurityScore;
