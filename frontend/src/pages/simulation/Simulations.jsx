import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Play, RefreshCw } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";

import { createAgentRun, listAgents, listAgentRuns, listApplications } from "../../services/api";
import RecordId from "../../components/ui/RecordId";
import SelectField from "../../components/ui/SelectField";
import StatusBadge from "../../components/ui/StatusBadge";

function Simulations() {
    const [runs, setRuns] = useState([]);
    const [applications, setApplications] = useState([]);
    const [availableAgents, setAvailableAgents] = useState([]);
    const [agent, setAgent] = useState("red");
    const [applicationId, setApplicationId] = useState("");
    const [loading, setLoading] = useState(true);
    const [starting, setStarting] = useState(false);
    const [error, setError] = useState("");
    const navigate = useNavigate();
    const selectedApplication = applications.find((item) => item.id === applicationId);

    const refresh = useCallback(async () => {
        const [runRecords, appRecords, registry] = await Promise.all([
            listAgentRuns({ limit: 200 }), listApplications(), listAgents(),
        ]);
        setRuns(runRecords);
        const readyApps = appRecords.filter((item) => item.status === "running" && item.build_status === "ready");
        setApplications(readyApps);
        setAvailableAgents(registry.available || []);
        setApplicationId((current) => readyApps.some((item) => item.id === current) ? current : readyApps[0]?.id || "");
    }, []);

    useEffect(() => {
        let mounted = true;
        refresh().catch((requestError) => mounted && setError(requestError.message))
            .finally(() => mounted && setLoading(false));
        const timer = window.setInterval(() => refresh().catch((requestError) => setError(requestError.message)), 5000);
        return () => { mounted = false; window.clearInterval(timer); };
    }, [refresh]);

    async function launchRun(event) {
        event.preventDefault();
        setError("");
        setStarting(true);
        try {
            const run = await createAgentRun({ applicationId, agent });
            await refresh();
            navigate(`/simulations/${run.id}`);
        } catch (requestError) {
            setError(requestError.message);
        } finally {
            setStarting(false);
        }
    }

    return (
        <main className="page-wrapper">
            <section className="page-header">
                <div><div className="page-eyebrow">RUN MANAGEMENT</div><h1>Agent runs</h1><p>Persisted runs launched against uploaded Docker Twins.</p></div>
                <Link to="/applications/new" className="secondary-button">Upload application</Link>
            </section>

            <form className="panel" onSubmit={launchRun} style={{ padding: 24, marginBottom: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">NEW RUN</span><h2>Select Twin and registered agent</h2></div><Play size={16} /></div>
                <SelectField id="run-application" label="Running application" value={applicationId} onChange={(event) => setApplicationId(event.target.value)} required>
                    <option value="">Select a running Twin</option>
                    {applications.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                </SelectField>
                {selectedApplication && <RecordId label="Application" value={selectedApplication.id} />}
                <SelectField id="run-agent" label="Agent" value={agent} onChange={(event) => setAgent(event.target.value)}>
                    {["red", "blue", "purple"].map((name) => <option key={name} value={name} disabled={!availableAgents.includes(name)}>{name.toUpperCase()}{availableAgents.includes(name) ? "" : " · not registered"}</option>)}
                </SelectField>
                {!loading && !applications.length && <p>No running Docker Twins found.</p>}
                {!loading && !availableAgents.length && <p>Agent adapters are not registered in this develop checkout yet. Runs will become launchable when their branches are integrated.</p>}
                {error && <p role="alert" className="onboarding-error"><AlertTriangle size={14} /> {error}</p>}
                <button className="primary-button" disabled={!applicationId || !availableAgents.includes(agent) || starting}>
                    <Play size={14} /> {starting ? "Starting…" : "Start run"}
                </button>
            </form>

            <section className="panel" style={{ padding: 24 }}>
                <div className="section-header"><div><span className="section-eyebrow">SQLITE RUN HISTORY</span><h2>Recorded runs</h2></div><button className="icon-text-button" onClick={() => refresh().catch((requestError) => setError(requestError.message))}><RefreshCw size={14} /> Refresh</button></div>
                {runs.length ? (
                    <div className="table-scroll"><table><thead><tr><th>Run</th><th>Agent</th><th>Twin</th><th>Status</th><th>Started</th></tr></thead><tbody>
                        {runs.map((run) => <tr key={run.id}><td><Link to={`/simulations/${run.id}`}><RecordId label="Run" value={run.id} /></Link></td><td>{run.agent.toUpperCase()}</td><td><RecordId label="Twin" value={run.twin_id} /></td><td><StatusBadge status={run.status} /></td><td>{new Date(run.created_at).toLocaleString()}</td></tr>)}
                    </tbody></table></div>
                ) : <p>{loading ? "Loading runs…" : "No agent runs have been recorded."}</p>}
            </section>
        </main>
    );
}

export default Simulations;
