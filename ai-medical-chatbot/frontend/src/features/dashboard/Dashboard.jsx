import { useMemo } from "react";
import {
  IconActivity,
  IconDoc,
  IconHeart,
  IconMoon,
  IconSparkles,
  IconShield
} from "../../icons";
import "./Dashboard.css";

const FITNESS_KEY = "careai_fitness_records";

function dateKey(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function readFitnessRecords() {
  try {
    const value = JSON.parse(localStorage.getItem(FITNESS_KEY) || "{}");
    return value && typeof value === "object" && !Array.isArray(value) ? value : {};
  } catch {
    return {};
  }
}

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date unavailable"
    : date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export default function Dashboard({ user, sessions, indexedFiles, onNavigate, onOpenAbout }) {
  const today = dateKey(new Date());
  const fitnessRecords = useMemo(readFitnessRecords, []);
  const fitness = fitnessRecords[today] || null;

  const recentActivity = useMemo(() => {
    const consultations = sessions
      .filter((session) => session.messages?.some((message) => message.role === "user"))
      .map((session) => ({
        id: `session-${session.id}`,
        title: session.title || "Health consultation",
        detail: "Consultation",
        date: session.createdAt,
        icon: IconSparkles,
        sort: Number(session.createdAt) || 0
      }));
    const workouts = Object.entries(fitnessRecords)
      .filter(([, record]) => typeof record?.workout === "string" && record.workout.trim())
      .map(([key, record]) => ({
        id: `workout-${key}`,
        title: record.workout.trim().split("\n")[0],
        detail: "Workout journal",
        date: `${key}T12:00:00`,
        icon: IconActivity,
        sort: new Date(`${key}T12:00:00`).getTime()
      }));

    return [...consultations, ...workouts]
      .sort((first, second) => second.sort - first.sort)
      .slice(0, 5);
  }, [fitnessRecords, sessions]);

  const shortcuts = [
    { title: "AI Health Assistant", description: "Ask a health question", view: "chat", icon: IconSparkles, tone: "blue" },
    { title: "Disease Prediction", description: "Explore possible matches", view: "prediction", icon: IconActivity, tone: "purple" },
    { title: "Fitness Tracker", description: "Review your daily activity", view: "fitness", icon: IconHeart, tone: "teal" },
    { title: "Medical Knowledge", description: "Open your document library", view: "knowledge", icon: IconDoc, tone: "orange" },
    { title: "Settings", description: "Manage your preferences", view: "settings", icon: IconMoon, tone: "slate" }
  ];

  return (
    <main className="dashboard-page">
      <section className="dashboard-welcome">
        <div className="dashboard-welcome-copy">
          <span className="dashboard-eyebrow">YOUR CAREAI SPACE</span>
          <h2>Welcome back, with Dr. Sophia.</h2>
          <p>Your health learning, personal activity, and saved knowledge in one place.</p>
          <span className="dashboard-account">Signed in as {user.email}</span>
        </div>
        <img src="/careai-doctor.png" alt="CareAI doctor mascot" className="dashboard-mascot" />
        <div className="dashboard-welcome-orbit" aria-hidden="true" />
      </section>

      <section className="dashboard-section" aria-labelledby="dashboard-shortcuts-title">
        <div className="dashboard-section-heading">
          <div><span className="dashboard-eyebrow">PICK UP WHERE YOU LEFT OFF</span><h3 id="dashboard-shortcuts-title">Your features</h3></div>
          <span className="dashboard-local-label"><IconShield size={14} /> Local workspace</span>
        </div>
        <div className="dashboard-shortcuts">
          {shortcuts.map((shortcut) => {
            const Icon = shortcut.icon;
            return (
              <button className={`dashboard-shortcut dashboard-shortcut-${shortcut.tone}`} type="button" key={shortcut.view} onClick={() => onNavigate(shortcut.view)}>
                <span className="dashboard-shortcut-icon"><Icon size={20} /></span>
                <span className="dashboard-shortcut-copy"><strong>{shortcut.title}</strong><small>{shortcut.description}</small></span>
                <span className="dashboard-shortcut-arrow" aria-hidden="true">›</span>
              </button>
            );
          })}
          <button className="dashboard-shortcut dashboard-shortcut-about" type="button" onClick={onOpenAbout}>
            <span className="dashboard-shortcut-icon"><IconShield size={20} /></span>
            <span className="dashboard-shortcut-copy"><strong>About CareAI</strong><small>Safety and principles</small></span>
            <span className="dashboard-shortcut-arrow" aria-hidden="true">›</span>
          </button>
        </div>
      </section>

      <div className="dashboard-bottom-grid">
        <section className="dashboard-panel dashboard-fitness" aria-labelledby="dashboard-fitness-title">
          <div className="dashboard-panel-heading">
            <div><span className="dashboard-eyebrow">PERSONAL WELLNESS</span><h3 id="dashboard-fitness-title">Today’s movement</h3></div>
            <button className="dashboard-text-button" type="button" onClick={() => onNavigate("fitness")}>Open tracker <span aria-hidden="true">›</span></button>
          </div>
          {fitness ? (
            <>
              <div className="dashboard-fitness-stats">
                <div><strong>{Number(fitness.steps || 0).toLocaleString()}</strong><span>Steps</span></div>
                <div><strong>{Number(fitness.activeMinutes || 0).toLocaleString()}</strong><span>Active min</span></div>
                <div><strong>{Number(fitness.waterLiters || 0).toLocaleString()}</strong><span>Water L</span></div>
                <div><strong>{Number(fitness.sleepHours || 0).toLocaleString()}</strong><span>Sleep hrs</span></div>
              </div>
              <p className="dashboard-data-note">From your locally saved fitness record for today.</p>
            </>
          ) : (
            <div className="dashboard-empty-fitness"><IconActivity size={21} /><p>No fitness record is saved for today on this device.</p></div>
          )}
        </section>

        <section className="dashboard-panel dashboard-recent" aria-labelledby="dashboard-recent-title">
          <div className="dashboard-panel-heading">
            <div><span className="dashboard-eyebrow">ON THIS DEVICE</span><h3 id="dashboard-recent-title">Recent activity</h3></div>
          </div>
          {recentActivity.length ? (
            <>
              <ul className="dashboard-activity-list">
                {recentActivity.map((activity) => {
                  const Icon = activity.icon;
                  return <li key={activity.id}><span className="dashboard-activity-icon"><Icon size={16} /></span><span className="dashboard-activity-copy"><strong>{activity.title}</strong><small>{activity.detail}</small></span><time>{formatDate(activity.date)}</time></li>;
                })}
              </ul>
              <p className="dashboard-data-note">Activity shown here comes from local browser storage.</p>
            </>
          ) : (
            <p className="dashboard-empty-recent">No recent consultations or workout notes are saved locally yet.</p>
          )}
          <div className="dashboard-library-count"><IconDoc size={15} /><span>{indexedFiles.length} locally indexed {indexedFiles.length === 1 ? "document" : "documents"}</span></div>
        </section>
      </div>
    </main>
  );
}
