import { ChevronDown } from "lucide-react";

function SelectField({ id, label, value, onChange, children, required = false, disabled = false }) {
    return (
        <div className="themed-field">
            <label htmlFor={id}>{label}</label>
            <div className="themed-select-wrap">
                <select id={id} className="themed-select" value={value} onChange={onChange} required={required} disabled={disabled}>
                    {children}
                </select>
                <ChevronDown size={14} aria-hidden="true" />
            </div>
        </div>
    );
}

export default SelectField;
