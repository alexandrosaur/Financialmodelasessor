import React from 'react';

interface DatePickerProps {
    label: string;
    value: string;
    onChange: (value: string) => void;
}

const DatePicker: React.FC<DatePickerProps> = ({ label, value, onChange }) => {
    return (
        <div style={{ marginRight: '15px' }}>
            <label style={{ marginRight: '8px', fontWeight: '500' }}>{label}</label>
            <input
                type="date"
                value={value}
                onChange={(e) => onChange(e.target.value)}
                style={{
                    padding: '8px 12px',
                    border: '1px solid #d1d5db',
                    borderRadius: '4px',
                    fontSize: '14px'
                }}
            />
        </div>
    );
};

export default DatePicker;