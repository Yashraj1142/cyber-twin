const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

async function request(path, options = {}) {
    const response = await fetch(`${API_BASE}${path}`, options);
    const body = response.status === 204 ? null : await response.json().catch(() => null);
    if (!response.ok) {
        throw new Error(body?.detail || `API request failed (${response.status})`);
    }
    return body;
}

export function listApplications() {
    return request("/api/v1/applications");
}

export function getApplication(applicationId) {
    return request(`/api/v1/applications/${encodeURIComponent(applicationId)}`);
}

export function updateApplicationLifecycle(applicationId, action) {
    if (!["start", "stop"].includes(action)) throw new Error("Unsupported application lifecycle action");
    return request(`/api/v1/applications/${encodeURIComponent(applicationId)}/${action}`, { method: "POST" });
}

export function listAgents() {
    return request("/api/v1/agents");
}

export function listAgentRuns(filters = {}) {
    const query = new URLSearchParams();
    if (filters.applicationId) query.set("application_id", filters.applicationId);
    if (filters.agent) query.set("agent", filters.agent);
    if (filters.limit) query.set("limit", String(filters.limit));
    return request(`/api/v1/agent-runs${query.size ? `?${query}` : ""}`);
}

export function listAgentEvents(filters = {}) {
    const query = new URLSearchParams();
    if (filters.applicationId) query.set("application_id", filters.applicationId);
    if (filters.agent) query.set("agent", filters.agent);
    if (filters.limit) query.set("limit", String(filters.limit));
    return request(`/api/v1/events${query.size ? `?${query}` : ""}`);
}

export function createAgentRun({ applicationId, agent, targetProfile = "application", config = {} }) {
    return request("/api/v1/agent-runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ application_id: applicationId, agent, target_profile: targetProfile, config }),
    });
}

export function listAssessments(filters = {}) {
    const query = new URLSearchParams();
    if (filters.applicationId) query.set("application_id", filters.applicationId);
    if (filters.limit) query.set("limit", String(filters.limit));
    return request(`/api/v1/assessments${query.size ? `?${query}` : ""}`);
}

export function createAssessment({ applicationId, targetProfile = "demo", agents = ["red", "blue", "purple"], config = {} }) {
    return request("/api/v1/assessments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ application_id: applicationId, target_profile: targetProfile, agents, config }),
    });
}

export function getAssessment(assessmentId) {
    return request(`/api/v1/assessments/${encodeURIComponent(assessmentId)}`);
}

export function getAssessmentEvents(assessmentId) {
    return request(`/api/v1/assessments/${encodeURIComponent(assessmentId)}/events`);
}

export function streamAssessment(assessmentId, { onEvent, onClose, onError }) {
    const socketUrl = new URL(API_BASE);
    socketUrl.protocol = socketUrl.protocol === "https:" ? "wss:" : "ws:";
    socketUrl.pathname = `/ws/assessments/${encodeURIComponent(assessmentId)}`;
    const socket = new WebSocket(socketUrl);
    socket.onmessage = (message) => {
        try {
            onEvent?.(JSON.parse(message.data));
        } catch {
            onError?.(new Error("The assessment stream returned an invalid event"));
        }
    };
    socket.onerror = () => onError?.(new Error("Could not connect to the assessment event stream"));
    socket.onclose = () => onClose?.();
    return socket;
}

export function getAgentRun(runId) {
    return request(`/api/v1/agent-runs/${encodeURIComponent(runId)}`);
}

export function getAgentRunEvents(runId) {
    return request(`/api/v1/agent-runs/${encodeURIComponent(runId)}/events`);
}

export function streamAgentRun(runId, { onEvent, onClose, onError }) {
    const socketUrl = new URL(API_BASE);
    socketUrl.protocol = socketUrl.protocol === "https:" ? "wss:" : "ws:";
    socketUrl.pathname = `/ws/agent-runs/${encodeURIComponent(runId)}`;
    const socket = new WebSocket(socketUrl);
    socket.onmessage = (message) => {
        try {
            onEvent?.(JSON.parse(message.data));
        } catch {
            onError?.(new Error("The event stream returned an invalid event"));
        }
    };
    socket.onerror = () => onError?.(new Error("Could not connect to the live event stream"));
    socket.onclose = () => onClose?.();
    return socket;
}

export { API_BASE };
