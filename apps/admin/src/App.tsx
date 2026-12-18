import { useEffect, useState } from "react";
import type { AdminDevice, AdminInvitation } from "@guestplayer/shared";
import { DeviceList } from "./components/DeviceList";
import { InvitationGenerator } from "./components/InvitationGenerator";
import { InvitationList } from "./components/InvitationList";
import {
  createInvitation,
  deactivateDevice,
  deactivateInvitation,
  deleteInvitation,
  getDevices,
  getConfig,
  getInvitations,
  saveConfig,
} from "./services/adminApi";
import { ADMIN_API_BASE } from "./services/apiClient";

export function App() {
  const [health, setHealth] = useState<Record<string, unknown> | null>(null);
  const [devices, setDevices] = useState<AdminDevice[]>([]);
  const [invitations, setInvitations] = useState<AdminInvitation[]>([]);
  const [playerEnabled, setPlayerEnabled] = useState(true);
  const [message, setMessage] = useState("");
  const [loadError, setLoadError] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  async function load() {
    setLoadError("");
    try {
      const [healthResponse, deviceResponse, invitationResponse, config] = await Promise.all([
        fetch(`${ADMIN_API_BASE}/health`),
        getDevices(),
        getInvitations(),
        getConfig(),
      ]);
      setPlayerEnabled(config.configuration.public_player_enabled);
      setHealth(healthResponse.ok ? await healthResponse.json() : { error: healthResponse.status });
      setDevices(deviceResponse.items);
      setInvitations(invitationResponse.items);
    } catch (cause) {
      setLoadError(cause instanceof Error ? cause.message : "Could not load administration data.");
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => { void load(); }, []);
  async function handleDeviceDeactivate(device: AdminDevice) {
    if (!window.confirm(`Deactivate device "${device.name}"?`)) return;
    setBusyId(device.id);
    try {
      await deactivateDevice(device.id);
      await load();
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "Device deactivation failed.");
    } finally {
      setBusyId(null);
    }
  }
  async function handleInvitationAction(invitation: AdminInvitation, action: "deactivate" | "delete") {
    const deleting = action === "delete";
    if (!window.confirm(deleting
      ? "Permanently delete this invitation and all devices that joined through it?"
      : "Stop new devices from joining through this invitation? Existing devices keep access until expiry or revocation. An invitation with no devices is removed.",
    )) return;
    setBusyId(invitation.id);
    try {
      await (deleting ? deleteInvitation : deactivateInvitation)(invitation.id);
      await load();
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : deleting ? "Invitation deletion failed." : "Invitation deactivation failed.");
    } finally {
      setBusyId(null);
    }
  }
  async function togglePlayer(enabled: boolean) {
    try {
      await saveConfig({ public_player_enabled: enabled });
      setPlayerEnabled(enabled);
      setMessage(enabled ? "Guest player enabled" : "Guest player disabled");
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "Saving the configuration failed.");
    }
  }
  return (
    <main className="admin">
      <h1>GuestPlayer Admin</h1>
      {loading && <p role="status">Loading administration...</p>}
      {loadError && <p className="error" role="alert">{loadError}</p>}
      <section><h2>Devices</h2><DeviceList devices={devices} onDeactivate={(device) => void handleDeviceDeactivate(device)} busyId={busyId} /></section>
      <section><h2>Invitations</h2><InvitationList invitations={invitations} onDeactivate={(invitation) => void handleInvitationAction(invitation, "deactivate")} onDelete={(invitation) => void handleInvitationAction(invitation, "delete")} busyId={busyId} /></section>
      <section><h2>Generate invitation</h2><InvitationGenerator onGenerate={async (body) => {
        const result = await createInvitation(body);
        await load();
        return result;
      }} /></section>
      <section><h2>Health</h2><pre aria-live="polite">{JSON.stringify(health, null, 2)}</pre></section>
      <section><h2>Guest player</h2><label><input type="checkbox" checked={playerEnabled} onChange={e => void togglePlayer(e.target.checked)} /> Guests can use the player</label><p role="status">{message}</p></section>
    </main>
  );
}
