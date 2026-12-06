function StatusBadge({ status, children }) {
    const value = String(status || children || "unknown");
    const tone = value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    return <span className={`status-badge status-badge-${tone}`}>{children || value}</span>;
}

export default StatusBadge;
