import { useEffect, useMemo, useRef, useState } from "react";
import { IconActivity, IconDroplet, IconMoon, IconPlus, IconSparkles } from "../../icons";
import "./FitnessTracker.css";

const STORAGE_KEY = "careai_fitness_records";
const METRICS = [
  { key: "steps", label: "Steps", unit: "steps", goal: 10000, icon: IconActivity, tone: "blue", step: "1" },
  { key: "activeMinutes", label: "Active minutes", unit: "min", goal: 30, icon: IconSparkles, tone: "orange", step: "1" },
  { key: "waterLiters", label: "Water intake", unit: "L", goal: 2.5, icon: IconDroplet, tone: "teal", step: "0.1" },
  { key: "sleepHours", label: "Sleep duration", unit: "hrs", goal: 8, icon: IconMoon, tone: "indigo", step: "0.25" }
];

function toLocalDateKey(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function emptyRecord() {
  return { steps: "", activeMinutes: "", waterLiters: "", sleepHours: "", workout: "" };
}

function readRecords() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    return saved && typeof saved === "object" && !Array.isArray(saved) ? saved : {};
  } catch {
    return {};
  }
}

function getDateOffset(dateKey, offset) {
  const [year, month, day] = dateKey.split("-").map(Number);
  const date = new Date(year, month - 1, day);
  date.setDate(date.getDate() + offset);
  return date;
}

function numberValue(value) {
  const number = Number(value);
  return Number.isFinite(number) ? number : 0;
}

function ProgressRing({ label, value, unit, goal, color, icon: Icon }) {
  const progress = Math.min(1, Math.max(0, value / goal));
  const circumference = 2 * Math.PI * 42;

  return (
    <div className="fitness-ring-item" style={{ "--ring-color": color }}>
      <div className="fitness-ring" role="img" aria-label={`${label}: ${value} ${unit}, goal ${goal} ${unit}`}>
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <circle className="fitness-ring-track" cx="50" cy="50" r="42" />
          <circle className="fitness-ring-progress" cx="50" cy="50" r="42" strokeDasharray={circumference} strokeDashoffset={circumference * (1 - progress)} />
        </svg>
        <span className="fitness-ring-icon"><Icon size={18} /></span>
      </div>
      <span className="fitness-ring-label">{label}</span>
      <strong>{value.toLocaleString()} <small>{unit}</small></strong>
      <span className="fitness-ring-goal">of {goal.toLocaleString()} {unit}</span>
    </div>
  );
}

export default function FitnessTracker() {
  const today = useMemo(() => toLocalDateKey(new Date()), []);
  const [selectedDate, setSelectedDate] = useState(today);
  const [records, setRecords] = useState(readRecords);
  const workoutRef = useRef(null);
  const record = records[selectedDate] || emptyRecord();

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(records));
    } catch {
      // Keep the tracker usable when browser storage is unavailable or full.
    }
  }, [records]);

  function updateRecord(field, value) {
    setRecords((current) => ({
      ...current,
      [selectedDate]: { ...emptyRecord(), ...current[selectedDate], [field]: value }
    }));
  }

  function addWater(amount) {
    const next = Math.round((numberValue(record.waterLiters) + amount) * 100) / 100;
    updateRecord("waterLiters", String(next));
  }

  const week = useMemo(() => Array.from({ length: 7 }, (_, index) => {
    const date = getDateOffset(selectedDate, index - 6);
    const key = toLocalDateKey(date);
    return {
      key,
      label: date.toLocaleDateString(undefined, { weekday: "short" }),
      steps: numberValue(records[key]?.steps)
    };
  }), [records, selectedDate]);

  const chartDateLabel = selectedDate === today
    ? "today"
    : new Date(`${selectedDate}T12:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" });

  return (
    <main className="fitness-view">
      <div className="fitness-page">
        <header className="fitness-intro">
          <div className="fitness-intro-copy">
            <span className="fitness-eyebrow">YOUR WELLNESS, IN RHYTHM</span>
            <h2>Daily activity</h2>
            <p>A little progress every day adds up. Here’s your personal snapshot.</p>
          </div>
          <label className="fitness-date-card">
            <span className="fitness-date-icon"><IconActivity size={17} /></span>
            <span className="fitness-date-copy"><strong>{selectedDate === today ? "Today" : "Past day"}</strong><small>Choose a date</small></span>
            <input
              type="date"
              aria-label="Daily record date"
              value={selectedDate}
              max={today}
              onChange={(event) => {
                if (event.target.value && event.target.value <= today) setSelectedDate(event.target.value);
              }}
            />
          </label>
        </header>

        <section className="fitness-welcome-banner" aria-label="Fitness encouragement">
          <div className="fitness-welcome-copy">
            <span className="fitness-welcome-kicker">A FRESH CHANCE TO FEEL GOOD</span>
            <h3>Stronger, one day at a time.</h3>
            <p>Celebrate what your body can do today. Your progress is built one small choice at a time.</p>
          </div>
          <div className="fitness-welcome-art" aria-hidden="true">
            <span className="fitness-art-orbit fitness-art-orbit-one" />
            <span className="fitness-art-orbit fitness-art-orbit-two" />
            <span className="fitness-art-sun" />
            <span className="fitness-art-activity"><IconActivity size={48} /></span>
            <span className="fitness-art-spark fitness-art-spark-one">✦</span>
            <span className="fitness-art-spark fitness-art-spark-two">✧</span>
          </div>
        </section>

        <section className="fitness-overview" aria-labelledby="fitness-overview-title">
          <div className="fitness-overview-copy">
            <div className="fitness-section-kicker"><span className="fitness-live-dot" /> DAILY OVERVIEW</div>
            <h3 id="fitness-overview-title">Your day, at a glance</h3>
            <p>Keep showing up for yourself. Every movement counts.</p>
            <div className="fitness-overview-total">
              <strong>{numberValue(record.steps).toLocaleString()}</strong>
              <span>steps today</span>
            </div>
          </div>
          <div className="fitness-rings">
            {METRICS.map((metric) => (
              <ProgressRing
                key={metric.key}
                label={metric.label === "Active minutes" ? "Move" : metric.label === "Water intake" ? "Water" : metric.label === "Sleep duration" ? "Sleep" : metric.label}
                value={numberValue(record[metric.key])}
                unit={metric.unit}
                goal={metric.goal}
                color={`var(--apple-${metric.tone})`}
                icon={metric.icon}
              />
            ))}
          </div>
        </section>

        <section className="fitness-metrics" aria-label="Daily activity metrics">
          {METRICS.map((metric) => {
            const Icon = metric.icon;
            return (
              <label className={`fitness-field fitness-field-${metric.tone}`} key={metric.key}>
                <span className="fitness-field-heading"><span className="fitness-metric-icon"><Icon size={19} /></span><span>{metric.label}</span></span>
                <span className="fitness-field-value"><strong>{numberValue(record[metric.key]).toLocaleString()}</strong><span>{metric.unit}</span></span>
                <span className="fitness-input-unit">
                  <input
                    type="number"
                    min="0"
                    max={metric.key === "sleepHours" ? "24" : undefined}
                    step={metric.step}
                    inputMode={metric.key === "waterLiters" || metric.key === "sleepHours" ? "decimal" : "numeric"}
                    value={record[metric.key]}
                    onChange={(event) => updateRecord(metric.key, event.target.value)}
                    aria-label={`Edit ${metric.label.toLowerCase()}`}
                    placeholder="0"
                  />
                  <span>edit</span>
                </span>
              </label>
            );
          })}
        </section>

        <section className="fitness-card fitness-chart-card" aria-labelledby="fitness-chart-title">
          <div className="fitness-chart-heading">
            <div>
              <span className="fitness-section-kicker">YOUR CONSISTENCY</span>
              <h3 id="fitness-chart-title">Step activity</h3>
              <p>Seven days leading up to {chartDateLabel}</p>
            </div>
            <div className="fitness-chart-legend"><span /> DAILY STEPS <b>10K GOAL</b></div>
          </div>
          <div className="fitness-chart" role="img" aria-label={`Seven day step counts: ${week.map((day) => `${day.label} ${day.steps}`).join(", ")}`}>
            {week.map((day) => {
              const height = day.steps ? Math.max(3, Math.min(100, (day.steps / 10000) * 100)) : 0;
              const isSelected = day.key === selectedDate;
              return (
                <div className={`fitness-chart-day ${isSelected ? "is-selected" : ""}`} key={day.key}>
                  <span className="fitness-chart-value">{day.steps ? day.steps.toLocaleString() : "—"}</span>
                  <div className="fitness-chart-track"><span className="fitness-chart-bar" style={{ height: `${height}%` }} /></div>
                  <span className="fitness-chart-label">{day.label}</span>
                  <span className="fitness-chart-date">{new Date(`${day.key}T12:00:00`).getDate()}</span>
                </div>
              );
            })}
          </div>
        </section>

        <section className="fitness-lower-grid">
          <section className="fitness-card fitness-workout" aria-labelledby="fitness-workout-title">
            <div className="fitness-workout-heading">
              <div className="fitness-workout-title-wrap">
                <span className="fitness-workout-icon"><IconActivity size={19} /></span>
                <div><span className="fitness-section-kicker">MOVE WITH INTENTION</span><h3 id="fitness-workout-title">Workout journal</h3></div>
              </div>
              <button className="fitness-quick-action fitness-log-action" type="button" onClick={() => workoutRef.current?.focus()}><IconPlus size={15} /> Log activity</button>
            </div>
            <textarea
              id="fitness-workout"
              ref={workoutRef}
              rows="5"
              value={record.workout}
              onChange={(event) => updateRecord("workout", event.target.value)}
              placeholder="What did you do today? Add a workout, duration, or a note to remember…"
            />
            <span className="fitness-journal-footnote">Your notes are saved automatically to this day.</span>
          </section>

          <aside className="fitness-card fitness-hydration-card">
            <span className="fitness-hydration-orb"><IconDroplet size={22} /></span>
            <span className="fitness-section-kicker">A MOMENT TO RESET</span>
            <h3>Stay hydrated</h3>
            <p>Small sips throughout the day make a difference.</p>
            <div className="fitness-hydration-total"><strong>{numberValue(record.waterLiters).toFixed(2).replace(/0+$/, "").replace(/\.$/, "")}</strong><span>liters today</span></div>
            <div className="fitness-water-actions">
              <button className="fitness-quick-action" type="button" onClick={() => addWater(0.25)}><IconPlus size={15} /> 250 ml</button>
              <button className="fitness-quick-action" type="button" onClick={() => addWater(0.5)}><IconPlus size={15} /> 500 ml</button>
            </div>
          </aside>
        </section>
      </div>
    </main>
  );
}
