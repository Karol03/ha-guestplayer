import { useEffect, useRef, useState, type FormEvent } from "react";
import type { AutoCleaningSettings as Settings } from "@guestplayer/shared";
import { getConfig, saveAutoCleaning, type AutoCleaningChange } from "../services/adminApi";
import { AdminDialog, AdminIcon } from "./AdminDialog";

const maxDelay = 525_600;

function delayDraft(settings: Settings | null) {
  return {
    addon: settings?.delay_minutes?.toString() ?? "",
    dashboard: settings?.dashboard_delay_minutes?.toString() ?? "",
  };
}

function validDelay(delay: number) {
  return Number.isInteger(delay) && delay >= 1 && delay <= maxDelay;
}

export function AutoCleaningSettings({ fallbackFocus }: { fallbackFocus: () => HTMLElement | null }) {
  const [saved, setSaved] = useState<Settings | null>(null);
  const [draft, setDraft] = useState(() => delayDraft(null));
  const [open, setOpen] = useState(false);
  const [needsSetup, setNeedsSetup] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loadAttempt, setLoadAttempt] = useState(0);
  const inFlight = useRef(false);

  useEffect(() => {
    let active = true;
    void getConfig().then(({ configuration }) => {
      if (!active) return;
      if (!configuration?.auto_cleaning) throw new Error("Auto-cleaning settings are unavailable.");
      setSaved(configuration.auto_cleaning);
      setDraft(delayDraft(configuration.auto_cleaning));
    }).catch((cause) => {
      if (active) setError(cause instanceof Error ? cause.message : "Could not load Auto-cleaning settings.");
    });
    return () => { active = false; };
  }, [loadAttempt]);

  function showProperties(fromSwitch = false) {
    if (inFlight.current) return;
    setDraft(delayDraft(saved));
    if (!saved && error) setLoadAttempt((attempt) => attempt + 1);
    setNeedsSetup(fromSwitch);
    setError("");
    setMessage("");
    setOpen(true);
  }

  async function persist(change: AutoCleaningChange, successMessage = "") {
    if (inFlight.current) return;
    inFlight.current = true;
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const { auto_cleaning: next } = await saveAutoCleaning(change);
      setSaved(next);
      setDraft(delayDraft(next));
      setMessage(successMessage);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save Auto-cleaning settings.");
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!saved || inFlight.current) return;
    const addon = Number(draft.addon);
    const dashboard = Number(draft.dashboard);
    const invalid = !validDelay(addon) ? "add-on" : !validDelay(dashboard) ? "dashboard" : null;
    if (invalid) {
      setMessage("");
      setError(`Enter a whole number between 1 and 525,600 minutes for the ${invalid} invitation delay.`);
      return;
    }
    void persist({ delay_minutes: addon, dashboard_delay_minutes: dashboard }, "Auto-cleaning settings saved.");
  }

  const missingDelay = saved?.delay_minutes === null || saved?.dashboard_delay_minutes === null;

  function toggle() {
    if (!saved || open || inFlight.current) return;
    if (missingDelay) {
      showProperties(true);
      return;
    }
    void persist({ enabled: !saved.enabled });
  }

  return <>
    <div className="footer-card">
      <div className="footer-copy">
        <button className="footer-properties" type="button" aria-label="Auto-cleaning properties"
          aria-haspopup="dialog" disabled={saving} onClick={() => showProperties()}>
          <span className="footer-mark"><AdminIcon name="trash" /></span>
          <span>
            <strong>Auto-cleaning</strong>
            <span className="footer-state">{saved ? saved.enabled ? "Auto-cleaning enabled" : "Auto-cleaning disabled"
              : error ? "Auto-cleaning settings unavailable" : "Loading Auto-cleaning settings..."}</span>
          </span>
        </button>
        {!open && saved && error && <p className="error" role="alert">{error}</p>}
      </div>
      <button className="player-switch" type="button" role="switch" aria-label="Auto-cleaning"
        aria-checked={saved?.enabled ?? false} aria-busy={saving} disabled={!saved || saving} onClick={toggle} />
    </div>
    {open && <AdminDialog title="Auto-cleaning" fallbackFocus={fallbackFocus}
      onClose={() => {
        if (!inFlight.current) {
          setOpen(false);
          if (saved) setError("");
        }
      }}>
      <p>Invitations with no associated devices can be deleted before they expire. The delay starts at creation.</p>
      {needsSetup && missingDelay && <p>Save both delays before turning on Auto-cleaning.</p>}
      {!saved ? error ? <p className="error" role="alert">{error}</p> : <p role="status">Loading Auto-cleaning settings...</p>
        : <form className="generator" noValidate onSubmit={submit}>
          <div className="form-grid">
            <label>Add-on invitation delay (minutes)
              <input type="number" min="1" max={maxDelay} step="1" value={draft.addon} disabled={saving}
                onChange={(event) => setDraft({ ...draft, addon: event.target.value })} />
            </label>
            <label>Dashboard invitation delay (minutes)
              <input type="number" min="1" max={maxDelay} step="1" value={draft.dashboard} disabled={saving}
                onChange={(event) => setDraft({ ...draft, dashboard: event.target.value })} />
            </label>
          </div>
          {error && <p className="error" role="alert">{error}</p>}
          {message && <p role="status">{message}</p>}
          <div className="dialog-actions">
            <button type="submit" className="action-button" disabled={saving}>
              {saving ? "Saving..." : "Save Auto-cleaning settings"}
            </button>
          </div>
        </form>}
    </AdminDialog>}
  </>;
}
