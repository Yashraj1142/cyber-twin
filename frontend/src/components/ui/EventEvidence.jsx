function EventEvidence({ data, label = "Evidence" }) {
    if (!data || Object.keys(data).length === 0) return null;
    return (
        <details className="evidence-disclosure">
            <summary>{label}</summary>
            <pre className="evidence-json">{JSON.stringify(data, null, 2)}</pre>
        </details>
    );
}

export default EventEvidence;
