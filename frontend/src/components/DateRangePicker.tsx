// A reusable start/end date picker pair.
import React from 'react';

interface DateRangePickerProps {
  start: string;
  end: string;
  onStartChange: (value: string) => void;
  onEndChange: (value: string) => void;
}

const DateRangePicker: React.FC<DateRangePickerProps> = ({
  start,
  end,
  onStartChange,
  onEndChange,
}) => (
  <>
    <div className="field">
      <label>From</label>
      <input
        type="date"
        className="input"
        value={start}
        onChange={(e) => onStartChange(e.target.value)}
      />
    </div>
    <div className="field">
      <label>To</label>
      <input
        type="date"
        className="input"
        value={end}
        onChange={(e) => onEndChange(e.target.value)}
      />
    </div>
  </>
);

export default DateRangePicker;
