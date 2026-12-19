import { useEffect, useRef, useState, type FormEvent } from "react";
import type {
  FastInvitationPreset,
  FastInvitationSettings as PresetSettings,
  InvitationPrivilege,
} from "@guestplayer/shared";
import { getConfig, saveConfig } from "../services/adminApi";
import { MAX_DEVICES_PER_INVITATION } from "../invitationLimits";
import { AdminDialog, AdminIcon } from "./AdminDialog";
import { privilegeLabels } from "./invitationOverviewModel";

const maxLifetime = 525_600;
const maxUses = MAX_DEVICES_PER_INVITATION;
const privileges = Object.keys(privilegeLabels) as InvitationPrivilege[];

function toDraft(preset: FastInvitationPreset) {
  return {
    lifetime: preset.settings?.lifetime_minutes.toString() ?? "",
    uses: preset.settings?.usage_limit.toString() ?? "",
    privileges: preset.settings?.privileges ?? [],
  };
}

export function FastInvitationSettings({ fallbackFocus }: { fallbackFocus: () => HTMLElement | null }) {
  const [open, setOpen] = useState(false);
  const [needsSetup, setNeedsSetup] = useState(false);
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

  function showSettings(fromSwitch = false) {
    if (inFlight.current) return;
    if (saved) setDraft(toDraft(saved));
    else if (error) setLoadAttempt((attempt) => attempt + 1);
    setError("");
    setMessage("");
    setNeedsSetup(fromSwitch);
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
    const lifetime = Number(draft.lifetime);
    const uses = Number(draft.uses);
    if (!Number.isInteger(lifetime) || lifetime < 1 || lifetime > maxLifetime) {
      setError("Lifetime must be a whole number between 1 and 525,600 minutes.");
      return;
    }
    if (!Number.isInteger(uses) || uses < 1 || uses > maxUses) {
      setError(`Usage limit must be a whole number between 1 and ${maxUses}.`);
      return;
    }
    if (draft.privileges.length === 0) {
      setError("Select at least one privilege.");
      return;
    }
    const settings: PresetSettings = { lifetime_minutes: lifetime, usage_limit: uses, privileges: draft.privileges };
    await persist({ enabled: saved.enabled, settings }, "Fast invitation settings saved.");
  }

  async function toggleEnabled() {
    if (!saved || inFlight.current || open) return;
    if (!saved.settings) {
      showSettings(true);
      return;
    }
    await persist({ enabled: !saved.enabled, settings: saved.settings });
  }

  async function persist(next: FastInvitationPreset, successMessage = "") {
    inFlight.current = true;
    setError("");
    setSaving(true);
    try {
      await saveConfig({ fast_invitation: next });
      setSaved(next);
      setDraft(toDraft(next));
      setMessage(successMessage);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save fast invitation settings.");
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  }

  return <>
    <div className="footer-card">
      <div className="footer-copy">
        <button className="footer-properties" type="button" aria-label="Dashboard invitation properties"
          aria-haspopup="dialog" disabled={saving} onClick={() => showSettings()}>
          <span className="footer-mark"><AdminIcon name="plus" /></span>
          <span>
            <strong>Dashboard invitation</strong>
            <span className="footer-state">{saved ? saved.enabled ? "Dashboard generation enabled" : "Dashboard generation disabled"
              : error ? "Dashboard invitation setting unavailable" : "Loading dashboard invitation setting..."}</span>
          </span>
        </button>
        {!open && saved && error && <p className="error" role="alert">{error}</p>}
      </div>
      <button className="player-switch" type="button" role="switch" aria-label="Dashboard invitation"
        aria-checked={saved?.enabled ?? false} disabled={!saved || saving} onClick={() => void toggleEnabled()} />
    </div>
    {open && <AdminDialog title="Dashboard invitation" fallbackFocus={fallbackFocus}
      onClose={() => { if (!inFlight.current) setOpen(false); }}>
      {needsSetup && !saved?.settings && <p>Save these properties before turning on dashboard invitations.</p>}
      {!saved ? error ? <p className="error" role="alert">{error}</p> : <p role="status">Loading fast invitation settings...</p>
        : <form className="generator" noValidate onSubmit={(event) => void submit(event)}>
          <div className="form-grid">
            <label>Lifetime (minutes)
              <input type="number" min="1" max={maxLifetime} value={draft.lifetime} disabled={saving}
                onChange={(event) => setDraft({ ...draft, lifetime: event.target.value })} />
            </label>
            <label>Usage limit
              <input type="number" min="1" max={maxUses} value={draft.uses} disabled={saving}
                onChange={(event) => setDraft({ ...draft, uses: event.target.value })} />
            </label>
          </div>
          <fieldset disabled={saving}>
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
