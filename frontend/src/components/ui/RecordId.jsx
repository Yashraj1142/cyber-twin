function RecordId({ label, value, title }) {
    if (!value) return null;
    return (
        <span className="record-id" title={title || String(value)}>
            {label && <span className="record-id-label">{label}</span>}
            <code>{value}</code>
        </span>
    );
}

export default RecordId;
