import { useCallback, useEffect, useRef, useState } from "react";
import { Activity, AlertTriangle, Play, RefreshCw } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";

import { createAgentRun, createAssessment, getAssessmentEvents, listAgents, listAgentRuns, listApplications, listAssessments, streamAssessment } from "../../services/api";
import RecordId from "../../components/ui/RecordId";
import SelectField from "../../components/ui/SelectField";
import StatusBadge from "../../components/ui/StatusBadge";

function Simulations() {
    const [runs, setRuns] = useState([]);
    const [assessments, setAssessments] = useState([]);
    const [applications, setApplications] = useState([]);
    const [availableAgents, setAvailableAgents] = useState([]);
    const [telemetryAvailable, setTelemetryAvailable] = useState(false);
    const [agent, setAgent] = useState("red");
    const [targetProfile, setTargetProfile] = useState("demo");
    const [applicationId, setApplicationId] = useState("");
    const [loading, setLoading] = useState(true);
    const [starting, setStarting] = useState(false);
    const [error, setError] = useState("");
    const [activeAssessment, setActiveAssessment] = useState(null);
    const [assessmentEvents, setAssessmentEvents] = useState([]);
    const assessmentSocket = useRef(null);
    const navigate = useNavigate();
    const selectedApplication = applications.find((item) => item.id === applicationId);
    const assessmentAgents = ["red", "blue", "purple"].filter((name) => availableAgents.includes(name));
    const agentResults = Object.entries(activeAssessment?.results || {});

    const refresh = useCallback(async () => {
        const [runRecords, appRecords, registry, assessmentRecords] = await Promise.all([
            listAgentRuns({ limit: 200 }), listApplications(), listAgents(), listAssessments({ limit: 100 }),
        ]);
        setRuns(runRecords);
        const readyApps = appRecords.filter((item) => item.status === "running" && item.build_status === "ready");
        setApplications(readyApps);
        setAvailableAgents(registry.available || []);
        setTelemetryAvailable(Boolean(registry.telemetry_available));
        setAssessments(assessmentRecords);
        setApplicationId((current) => readyApps.some((item) => item.id === current) ? current : readyApps[0]?.id || "");
    }, []);

    useEffect(() => {
        let mounted = true;
        refresh().catch((requestError) => mounted && setError(requestError.message))
            .finally(() => mounted && setLoading(false));
        const timer = window.setInterval(() => refresh().catch((requestError) => setError(requestError.message)), 5000);
        return () => { mounted = false; window.clearInterval(timer); assessmentSocket.current?.close(); };
    }, [refresh]);

    async function launchRun(event) {
        event.preventDefault();
        setError("");
        setStarting(true);
        try {
            const run = await createAgentRun({ applicationId, agent, targetProfile: agent === "red" ? targetProfile : "application" });
            await refresh();
            navigate(`/simulations/${run.id}`);
        } catch (requestError) {
            setError(requestError.message);
        } finally {
            setStarting(false);
        }
    }

    async function launchAssessment(event) {
        event.preventDefault();
        setError("");
        setStarting(true);
        assessmentSocket.current?.close();
        setAssessmentEvents([]);
        try {
            const assessment = await createAssessment({ applicationId, targetProfile, agents: assessmentAgents });
            setActiveAssessment(assessment);
            assessmentSocket.current = streamAssessment(assessment.id, {
                onEvent: (message) => {
                    if (message.event_type === "assessment.completed") {
                        setActiveAssessment(message.assessment);
                        return;
                    }
                    if (message.event_type === "run.started") {
                        setActiveAssessment((current) => current && { ...current, status: "running" });
                    }
                    setAssessmentEvents((current) => current.some((item) => item.event_id === message.event_id)
                        ? current : [...current, message]);
                },
                onError: (streamError) => setError(streamError.message),
                onClose: () => setStarting(false),
            });
            await refresh();
        } catch (requestError) {
            setError(requestError.message);
            setStarting(false);
        }
    }

    async function openAssessment(assessment) {
        setError("");
        assessmentSocket.current?.close();
        try {
            const history = await getAssessmentEvents(assessment.id);
            setActiveAssessment(assessment);
            setAssessmentEvents(history.events);
            if (["queued", "running"].includes(assessment.status)) {
                assessmentSocket.current = streamAssessment(assessment.id, {
                    onEvent: (message) => {
                        if (message.event_type === "assessment.completed") {
                            setActiveAssessment(message.assessment);
                            return;
                        }
                        if (message.event_type === "run.started") {
                            setActiveAssessment((current) => current && { ...current, status: "running" });
                        }
                        setAssessmentEvents((current) => current.some((item) => item.event_id === message.event_id)
                            ? current : [...current, message]);
                    },
                    onError: (streamError) => setError(streamError.message),
                });
            }
        } catch (requestError) {
            setError(requestError.message);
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
                <SelectField id="run-agent" label="Agent" value={agent} onChange={(event) => {
                    const selectedAgent = event.target.value;
                    setAgent(selectedAgent);
                    setTargetProfile(selectedAgent === "red" ? "demo" : "application");
                }}>
                    {["red", "blue", "purple"].map((name) => <option key={name} value={name} disabled={!availableAgents.includes(name) || name !== "red"}>{name.toUpperCase()}{!availableAgents.includes(name) ? " · not registered" : name !== "red" ? " · assessment only" : ""}</option>)}
                </SelectField>
                <SelectField id="single-run-target-profile" label="Target profile" value={agent === "red" ? targetProfile : "application"} onChange={(event) => setTargetProfile(event.target.value)}>
                    {agent === "red" ? <>
                        <option value="demo" disabled={!selectedApplication?.demo_url}>Demo login service</option>
                        <option value="application" disabled>Uploaded app · Red adapter support pending</option>
                    </> : <option value="application">Uploaded application</option>}
                </SelectField>
                {!loading && !applications.length && <p>No running Docker Twins found.</p>}
                {!loading && !availableAgents.length && <p>Agent adapters are not registered in this develop checkout yet. Runs will become launchable when their branches are integrated.</p>}
                {agent !== "red" && <p>This agent requires a coordinated assessment and cannot run alone.</p>}
                {error && <p role="alert" className="onboarding-error"><AlertTriangle size={14} /> {error}</p>}
                <button className="primary-button" disabled={agent !== "red" || !applicationId || (targetProfile === "demo" && !selectedApplication?.demo_url) || !availableAgents.includes(agent) || starting}>
                    <Play size={14} /> {starting ? "Starting…" : "Start run"}
                </button>
            </form>

            <form className="panel" onSubmit={launchAssessment} style={{ padding: 24, marginBottom: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">COORDINATED WORKFLOW</span><h2>Start a coordinated assessment</h2></div><Activity size={16} /></div>
                <p>Red exercises the selected Twin while Blue observes Twin telemetry. Purple is included when its adapter is registered.</p>
                <p>Selected agents: {assessmentAgents.length ? assessmentAgents.map((name) => name.toUpperCase()).join(" + ") : "none registered"}</p>
                <SelectField id="assessment-target-profile" label="Target profile" value={targetProfile} onChange={(event) => setTargetProfile(event.target.value)}>
                    <option value="demo" disabled={!selectedApplication?.demo_url}>Demo service (login page)</option>
                    <option value="application" disabled>Uploaded app · Red adapter support pending</option>
                </SelectField>
                {!loading && (!availableAgents.includes("red") || !availableAgents.includes("blue")) && <p>Red and Blue adapters must be registered before a coordinated assessment can start.</p>}
                {!loading && availableAgents.includes("blue") && !telemetryAvailable && <p>Twin telemetry provider is not registered yet.</p>}
                <button className="primary-button" disabled={!applicationId || targetProfile !== "demo" || !selectedApplication?.demo_url || !availableAgents.includes("red") || !availableAgents.includes("blue") || !telemetryAvailable || starting}>
                    <Play size={14} /> {starting ? "Assessment running…" : "Start coordinated assessment"}
                </button>
                {activeAssessment && <div className="integration-meta" style={{ marginTop: 14 }}><RecordId label="Assessment" value={activeAssessment.id} /><StatusBadge status={activeAssessment.status} /></div>}
                {assessmentEvents.map((item) => <article className="panel" key={item.event_id} style={{ marginTop: 10, padding: 12 }}><div className="integration-meta"><time>{new Date(item.occurred_at).toLocaleTimeString()}</time><StatusBadge status={item.event_type}>{item.agent?.toUpperCase()} · {item.event_type}</StatusBadge></div><p>{item.message}</p></article>)}
                {agentResults.length > 0 && <section className="agent-run-history" aria-label="Assessment results" style={{ marginTop: 14 }}>
                    {agentResults.map(([name, outcome]) => {
                        const result = outcome?.result || {};
                        const redSteps = result.data?.results || [];
                        const blueAlerts = result.data?.alerts || [];
                        const blueIncidents = result.data?.incidents || [];
                        return <article className="panel" key={name} style={{ padding: 14 }}>
                            <div className="integration-meta"><strong>{name.toUpperCase()} RESULT</strong><StatusBadge status={outcome?.status || "unknown"} /></div>
                            {result.summary && <p>{result.summary}</p>}
                            {outcome?.error && <p role="alert" className="onboarding-error">{outcome.error}</p>}
                            {redSteps.map((step) => <div className="integration-meta" key={step.step_id} style={{ padding: "5px 0" }}>
                                <span><strong>{step.step_id}</strong> · {step.message}</span><StatusBadge status={step.outcome || (step.success ? "completed" : "failed")} />
                            </div>)}
                            {blueAlerts.map((alert) => <div className="integration-meta" key={alert.alert_id} style={{ padding: "5px 0" }}>
                                <span><strong>{alert.title}</strong> · {alert.description}</span><StatusBadge status={alert.severity} />
                            </div>)}
                            {blueIncidents.length > 0 && <p>{blueIncidents.length} correlated incident{blueIncidents.length === 1 ? "" : "s"} · risk {result.data?.risk_assessment?.level || "unknown"} ({result.data?.risk_assessment?.score ?? "—"})</p>}
                            {outcome?.status === "completed" && name === "blue" && blueAlerts.length === 0 && <p>No alerts were produced from the observed Twin telemetry.</p>}
                        </article>;
                    })}
                </section>}
                {error && <p role="alert" className="onboarding-error"><AlertTriangle size={14} /> {error}</p>}
            </form>

            <section className="panel" style={{ padding: 24 }}>
                <div className="section-header"><div><span className="section-eyebrow">SQLITE RUN HISTORY</span><h2>Recorded runs</h2></div><button className="icon-text-button" onClick={() => refresh().catch((requestError) => setError(requestError.message))}><RefreshCw size={14} /> Refresh</button></div>
                {runs.length ? (
                    <div className="table-scroll"><table><thead><tr><th>Run</th><th>Agent</th><th>Twin</th><th>Status</th><th>Started</th></tr></thead><tbody>
                        {runs.map((run) => <tr key={run.id}><td><Link to={`/simulations/${run.id}`}><RecordId label="Run" value={run.id} /></Link></td><td>{run.agent.toUpperCase()}</td><td><RecordId label="Twin" value={run.twin_id} /></td><td><StatusBadge status={run.status} /></td><td>{new Date(run.created_at).toLocaleString()}</td></tr>)}
                    </tbody></table></div>
                ) : <p>{loading ? "Loading runs…" : "No agent runs have been recorded."}</p>}
            </section>
            <section className="panel" style={{ padding: 24, marginTop: 18 }}>
                <div className="section-header"><div><span className="section-eyebrow">ASSESSMENT HISTORY</span><h2>Correlated agent workflows</h2></div></div>
                {assessments.length ? <div className="agent-run-history">{assessments.map((assessment) => <button className="secondary-button agent-run-history-item" key={assessment.id} onClick={() => openAssessment(assessment)}><RecordId label="Assessment" value={assessment.id} /><span className="integration-meta"><StatusBadge status={assessment.status} />{Object.keys(assessment.agent_run_ids).map((name) => name.toUpperCase()).join(" + ")} · {new Date(assessment.created_at).toLocaleString()}</span></button>)}</div> : <p>No coordinated assessments have been recorded.</p>}
            </section>
        </main>
    );
}

export default Simulations;
