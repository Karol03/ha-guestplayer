import { useEffect, useRef, useState } from "react";
import { getConfig, saveConfig } from "../services/adminApi";
import { getHealth, type AdminHealth } from "../services/healthApi";
import { AdminDialog, AdminIcon } from "./AdminDialog";
import { DetailList } from "./AdminItemDetails";
import { formatValidity } from "./invitationOverviewModel";

export function HealthControl({ fallbackFocus }: { fallbackFocus: () => HTMLElement | null }) {
  const [health, setHealth] = useState<AdminHealth | null>();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    let active = true;
    void getHealth().then(
      (data) => { if (active) setHealth(data); },
      () => { if (active) setHealth(null); },
    );
    return () => { active = false; };
  }, []);

  const status = health?.music_assistant?.status;
  let summary = "Loading";
  if (health !== undefined) {
    if (!health?.service || !status || status === "unknown") summary = "Unavailable";
    else summary = health.service === "ok" && status === "connected" ? "Healthy" : "Degraded";
  }
  const lastSynced = health?.music_assistant?.last_synced_at;
  const updated = health?.music_assistant?.updated_at;

  return <>
    <button className="health-button" type="button" aria-label={`Health check: ${summary}`} onClick={() => setOpen(true)}>
      <AdminIcon name="activity" /><span className="badge" data-state={summary}>{summary}</span>
    </button>
    {open && <AdminDialog title="Health check" onClose={() => setOpen(false)} fallbackFocus={fallbackFocus}>
      <p className="badge" data-state={summary} role="status">{summary}</p>
      {health ? <DetailList rows={[
        ["GuestPlayer", health.service === "ok" ? "Operational" : health.service ?? "Unknown"],
        ["Music Assistant", status?.replaceAll("_", " ") ?? "Unknown"],
        ["Last synced", lastSynced ? formatValidity(lastSynced) : "Not available"],
        ["Last checked", updated ? formatValidity(updated) : "Not available"],
      ]} /> : <p>{health === null ? "Health information could not be loaded." : "Checking service health..."}</p>}
    </AdminDialog>}
  </>;
}

export function PlayerAvailability() {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const inFlight = useRef(false);
  useEffect(() => {
    let active = true;
    void getConfig().then(({ configuration }) => {
      if (!active) return;
      if (typeof configuration?.public_player_enabled === "boolean") {
        setEnabled(configuration.public_player_enabled);
      } else {
        setError("Guest player setting unavailable.");
      }
    }).catch((cause) => {
      if (active) setError(cause instanceof Error ? cause.message : "Could not load the guest player setting.");
    });
    return () => { active = false; };
  }, []);

  async function toggle() {
    if (enabled === null || inFlight.current) return;
    inFlight.current = true;
    setSaving(true);
    setError("");
    setMessage("");
    const next = !enabled;
    try {
      await saveConfig({ public_player_enabled: next });
      setEnabled(next);
      setMessage(next ? "Guest player enabled." : "Guest player disabled.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Saving the configuration failed.");
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  }

  return <footer className="admin-footer">
    <div className="footer-card">
      <span className="footer-mark"><AdminIcon name="headphones" /></span>
      <div className="footer-copy">
        <strong>Guest player</strong>
        <p>{enabled === null ? error ? "Guest player setting unavailable" : "Loading guest player setting..."
          : enabled ? "Guests can use the player" : "Guest access is disabled"}</p>
        <p role="status">{saving ? "Saving guest player setting..." : message}</p>
        {error && <p className="error" role="alert">{error}</p>}
      </div>
      {enabled !== null && <button className="player-switch" type="button" role="switch" aria-label="Guest player"
        aria-checked={enabled} disabled={saving} onClick={() => void toggle()} />}
    </div>
  </footer>;
}
