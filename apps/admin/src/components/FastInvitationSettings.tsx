import { useEffect, useRef, useState, type FormEvent } from "react";
import type {
  FastInvitationPreset,
  FastInvitationSettings as PresetSettings,
  InvitationPrivilege,
} from "@guestplayer/shared";
import { getConfig, saveConfig } from "../services/adminApi";
import { AdminDialog, AdminIcon } from "./AdminDialog";
import { privilegeLabels } from "./invitationOverviewModel";

const maxLifetime = 525_600;
const maxUses = 16;
const privileges = Object.keys(privilegeLabels) as InvitationPrivilege[];

function toDraft(preset: FastInvitationPreset) {
  return {
    enabled: preset.enabled,
    lifetime: preset.settings?.lifetime_minutes.toString() ?? "",
    uses: preset.settings?.usage_limit.toString() ?? "",
    privileges: preset.settings?.privileges ?? [],
  };
}

export function FastInvitationSettings({ fallbackFocus }: { fallbackFocus: () => HTMLElement | null }) {
  const [open, setOpen] = useState(false);
  const [saved, setSaved] = useState<FastInvitationPreset | null>(null);
  const [draft, setDraft] = useState(() => toDraft({ enabled: false, settings: null }));
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loadAttempt, setLoadAttempt] = useState(0);
  const inFlight = useRef(false);

  useEffect(() => {
    let active = true;
    void getConfig().then(({ configuration }) => {
      if (!active) return;
      const preset = configuration?.fast_invitation;
      if (!preset) throw new Error("Fast invitation settings are unavailable.");
      setSaved(preset);
      setDraft(toDraft(preset));
    }).catch((cause) => {
      if (active) setError(cause instanceof Error ? cause.message : "Could not load fast invitation settings.");
    });
    return () => { active = false; };
  }, [loadAttempt]);

  function showSettings() {
    if (saved) setDraft(toDraft(saved));
    else if (error) setLoadAttempt((attempt) => attempt + 1);
    setError("");
    setMessage("");
    setOpen(true);
  }

  function togglePrivilege(privilege: InvitationPrivilege) {
    setDraft((current) => ({
      ...current,
      privileges: current.privileges.includes(privilege)
        ? current.privileges.filter((item) => item !== privilege)
        : [...current.privileges, privilege],
    }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!saved || inFlight.current) return;
    setError("");
    setMessage("");
    let next: FastInvitationPreset;
    if (draft.enabled) {
      const lifetime = Number(draft.lifetime);
      const uses = Number(draft.uses);
      if (!Number.isInteger(lifetime) || lifetime < 1 || lifetime > maxLifetime) {
        setError("Lifetime must be a whole number between 1 and 525,600 minutes.");
        return;
      }
      if (!Number.isInteger(uses) || uses < 1 || uses > maxUses) {
        setError("Usage limit must be a whole number between 1 and 16.");
        return;
      }
      if (draft.privileges.length === 0) {
        setError("Select at least one privilege.");
        return;
      }
      const settings: PresetSettings = { lifetime_minutes: lifetime, usage_limit: uses, privileges: draft.privileges };
      next = { enabled: true, settings };
    } else {
      next = { enabled: false, settings: saved.settings };
    }

    inFlight.current = true;
    setSaving(true);
    try {
      await saveConfig({ fast_invitation: next });
      setSaved(next);
      setDraft(toDraft(next));
      setMessage("Fast invitation settings saved.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save fast invitation settings.");
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  }

  return <>
    <div className="footer-card">
      <span className="footer-mark"><AdminIcon name="plus" /></span>
      <div className="footer-copy">
        <strong>Dashboard invitation</strong>
        <p>{saved ? saved.enabled ? "Dashboard generation enabled" : "Dashboard generation disabled"
          : error ? "Dashboard invitation setting unavailable" : "Loading dashboard invitation setting..."}</p>
      </div>
      <button className="player-switch" type="button" role="switch" aria-label="Dashboard invitation"
        aria-haspopup="dialog" aria-checked={saved?.enabled ?? false} onClick={showSettings} />
    </div>
    {open && <AdminDialog title="Dashboard invitation" fallbackFocus={fallbackFocus}
      onClose={() => { if (!inFlight.current) setOpen(false); }}>
      <p>These settings apply to future invitations created from a Home Assistant dashboard.</p>
      <p className="overview-feedback">
        Open the <a href="./qr/" target="_blank" rel="noopener">invitation page <code>/admin/qr/</code></a> through GuestPlayer Ingress.
        For a popup that generates on open, add <code>?generate=1</code>.
      </p>
      {!saved ? error ? <p className="error" role="alert">{error}</p> : <p role="status">Loading fast invitation settings...</p>
        : <form className="generator" noValidate onSubmit={(event) => void submit(event)}>
          <p role="status">Fast invitations are {saved.enabled ? "enabled" : "disabled"}.</p>
          <label>
            <input type="checkbox" role="switch" checked={draft.enabled} disabled={saving}
              onChange={(event) => setDraft({ ...draft, enabled: event.target.checked })} />
            Enable fast invitations
          </label>
          <div className="form-grid">
            <label>Lifetime (minutes)
              <input type="number" min="1" max={maxLifetime} value={draft.lifetime} disabled={!draft.enabled || saving}
                onChange={(event) => setDraft({ ...draft, lifetime: event.target.value })} />
            </label>
            <label>Usage limit
              <input type="number" min="1" max={maxUses} value={draft.uses} disabled={!draft.enabled || saving}
                onChange={(event) => setDraft({ ...draft, uses: event.target.value })} />
            </label>
          </div>
          <fieldset disabled={!draft.enabled || saving}>
            <legend>Privileges</legend>
            <div className="checkbox-grid">
              {privileges.map((privilege) => (
                <label key={privilege}>
                  <input type="checkbox" checked={draft.privileges.includes(privilege)}
                    onChange={() => togglePrivilege(privilege)} />
                  {privilegeLabels[privilege]}
                </label>
              ))}
            </div>
          </fieldset>
          {error && <p className="error" role="alert">{error}</p>}
          {message && <p role="status">{message}</p>}
          <div className="dialog-actions">
            <button type="submit" className="action-button primary" disabled={saving}>
              {saving ? "Saving..." : "Save fast invitation settings"}
            </button>
          </div>
        </form>}
    </AdminDialog>}
  </>;
}
