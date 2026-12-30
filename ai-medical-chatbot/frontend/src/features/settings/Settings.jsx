import { IconMoon, IconShield, IconSun, IconVolume, IconVolumeMute } from "../../icons";
import "./Settings.css";

export default function Settings({ email, theme, onThemeChange, soundEnabled, onToggleSound, onOpenPrivacy }) {
  return (
    <main className="settings-page">
      <header className="settings-heading">
        <span className="settings-eyebrow">PREFERENCES & PRIVACY</span>
        <h2>Settings</h2>
        <p>Review your account and choose how CareAI feels to use.</p>
      </header>

      <section className="settings-card settings-profile-card" aria-labelledby="settings-profile-title">
        <div className="settings-card-heading">
          <span className="settings-card-icon"><span aria-hidden="true">{email?.charAt(0).toUpperCase()}</span></span>
          <div><span className="settings-eyebrow">SIGNED-IN ACCOUNT</span><h3 id="settings-profile-title">Profile</h3></div>
        </div>
        <div className="settings-profile-value"><span>Email address</span><strong>{email}</strong></div>
      </section>

      <section className="settings-card" aria-labelledby="settings-appearance-title">
        <div className="settings-card-heading">
          <span className="settings-card-icon settings-icon-blue"><IconSun size={19} /></span>
          <div><span className="settings-eyebrow">YOUR WORKSPACE</span><h3 id="settings-appearance-title">Appearance</h3></div>
        </div>
        <p className="settings-description">Choose the theme used throughout CareAI.</p>
        <div className="settings-theme-options" role="group" aria-label="Color theme">
          <button className={`settings-theme-option ${theme === "light" ? "is-selected" : ""}`} type="button" aria-pressed={theme === "light"} onClick={() => onThemeChange("light")}>
            <span className="settings-theme-preview settings-theme-preview-light"><span /><i /><i /><i /></span>
            <span><strong>Light</strong><small>Bright and clear</small></span>
            <span className="settings-radio" aria-hidden="true" />
          </button>
          <button className={`settings-theme-option ${theme === "dark" ? "is-selected" : ""}`} type="button" aria-pressed={theme === "dark"} onClick={() => onThemeChange("dark")}>
            <span className="settings-theme-preview settings-theme-preview-dark"><span /><i /><i /><i /></span>
            <span><strong>Dark</strong><small>Easy on the eyes</small></span>
            <span className="settings-radio" aria-hidden="true" />
          </button>
        </div>
      </section>

      <section className="settings-card settings-sound-card" aria-labelledby="settings-sound-title">
        <div className="settings-card-heading">
          <span className="settings-card-icon settings-icon-teal">{soundEnabled ? <IconVolume size={19} /> : <IconVolumeMute size={19} />}</span>
          <div><span className="settings-eyebrow">INTERFACE AUDIO</span><h3 id="settings-sound-title">Sound and haptics</h3></div>
        </div>
        <p className="settings-description">Control CareAI’s interface sounds and supported vibration feedback.</p>
        <button className={`settings-toggle-row ${soundEnabled ? "is-on" : ""}`} type="button" role="switch" aria-checked={soundEnabled} onClick={onToggleSound}>
          <span><strong>Interface sounds</strong><small>{soundEnabled ? "Sounds are enabled" : "Sounds are muted"}</small></span>
          <span className="settings-switch" aria-hidden="true"><i /></span>
        </button>
      </section>

      <section className="settings-card settings-privacy-card" aria-labelledby="settings-privacy-title">
        <div className="settings-card-heading">
          <span className="settings-card-icon settings-icon-green"><IconShield size={19} /></span>
          <div><span className="settings-eyebrow">DATA & SAFETY</span><h3 id="settings-privacy-title">Privacy information</h3></div>
        </div>
        <p className="settings-description">Consultation history and indexed-document details are saved in this browser. Uploaded documents are stored by the local CareAI server. CareAI provides educational information and does not issue formal diagnoses or treatment orders.</p>
        <button className="settings-privacy-link" type="button" onClick={onOpenPrivacy}>Read CareAI Safety & Principles <span aria-hidden="true">›</span></button>
      </section>
    </main>
  );
}
