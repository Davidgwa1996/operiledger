import { useState } from "react";

const presets = ["Today", "Yesterday", "This week", "Previous week", "This month", "Previous month", "Quarter", "Year", "Custom"];

function bounds(preset: string, day: string) {
  const end = new Date(day + "T12:00:00Z");
  const start = new Date(end);
  const weekday = (end.getUTCDay() + 6) % 7;
  switch (preset) {
    case "Yesterday": end.setUTCDate(end.getUTCDate() - 1); start.setTime(end.getTime()); break;
    case "This week": start.setUTCDate(start.getUTCDate() - weekday); break;
    case "Previous week":
      end.setUTCDate(end.getUTCDate() - weekday - 1);
      start.setTime(end.getTime()); start.setUTCDate(start.getUTCDate() - 6); break;
    case "This month": start.setUTCDate(1); break;
    case "Previous month":
      end.setUTCDate(0); start.setTime(end.getTime()); start.setUTCDate(1); break;
    case "Quarter": start.setUTCMonth(Math.floor(start.getUTCMonth() / 3) * 3, 1); break;
    case "Year": start.setUTCMonth(0, 1); break;
  }
  return [start.toISOString().slice(0, 10), end.toISOString().slice(0, 10)] as const;
}

type Props = {day: string; start: string; end: string; onChange: (start: string, end: string) => void};

export function ReportPeriod({day, start, end, onChange}: Props) {
  const [preset, setPreset] = useState(start === day && end === day ? "Today" : "Custom");
  return <div className="actions period-filter">
    <label>Period<select aria-label="Period" value={preset} onChange={event => {
      const value = event.target.value;
      setPreset(value);
      if (value !== "Custom") onChange(...bounds(value, day));
    }}>{presets.map(value => <option key={value}>{value}</option>)}</select></label>
    <label>From<input type="date" value={start} onChange={event => {setPreset("Custom"); onChange(event.target.value, end);}}/></label>
    <label>Through<input type="date" min={start} value={end} onChange={event => {setPreset("Custom"); onChange(start, event.target.value);}}/></label>
  </div>;
}
