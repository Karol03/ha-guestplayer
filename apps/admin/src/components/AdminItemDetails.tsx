import { Fragment, type ReactNode } from "react";
import type { AdminDevice, AdminInvitation } from "@guestplayer/shared";
import { deviceName, deviceState, formatJoined, formatValidity, invitationStatus, privilegeLabels } from "./invitationOverviewModel";

export function DetailList({ rows }: { rows: Array<[string, ReactNode]> }) {
  return <dl className="detail-list">
    {rows.map(([label, value]) => <Fragment key={label}><dt>{label}</dt><dd>{value}</dd></Fragment>)}
  </dl>;
}

function formatDetail(name: string | null, version: string | null) {
  return name ? `${name}${version ? ` ${version}` : ""}` : "Unknown";
}

export function DeviceDetails({ device }: { device: AdminDevice }) {
  const summary = device.device_summary;
  const state = deviceState(device);
  return <>
    <h3>{deviceName(device)}</h3>
    {summary && <p>{formatDetail(summary.system, summary.system_version)} &middot; {formatDetail(summary.browser, summary.browser_version)}</p>}
    <DetailList rows={[
      ["Access", <span className="badge" data-state={state}>{state}</span>],
      ["Joined", formatJoined(device)],
      ["Key", <code>{device.key}</code>],
      ["Invitation", device.invitation_id ?? "No invitation recorded"],
    ]} />
  </>;
}

export function InvitationDetails({ invitation, awaitingRefresh = false }: {
  invitation: AdminInvitation;
  awaitingRefresh?: boolean;
}) {
  const status = awaitingRefresh ? "Awaiting refresh" : invitationStatus(invitation, Date.now());
  return <>
    <DetailList rows={[
      ["Invitation ID", <code>{invitation.id}</code>],
      ["Start", formatValidity(invitation.start_at)],
      ["End", formatValidity(invitation.end_at)],
      ["Usage", `${invitation.usage_count} / ${invitation.usage_limit}`],
      ["Status", <span className="badge" data-state={status}>{status}</span>],
    ]} />
    {awaitingRefresh && <p>Refresh the overview before taking another action on this invitation.</p>}
    <h3>Permissions</h3>
    {invitation.privileges.length
      ? <ul className="permission-list">{invitation.privileges.map((privilege) => (
        <li key={privilege}>{privilegeLabels[privilege] ?? privilege}</li>
      ))}</ul>
      : <p>None</p>}
  </>;
}

export type AdminAction = "deactivate-device" | "deactivate-invitation" | "delete-invitation";

export const actionLabels: Record<AdminAction, string> = {
  "deactivate-device": "Deactivate device",
  "deactivate-invitation": "Deactivate invitation",
  "delete-invitation": "Delete invitation",
};

export function AccessConfirmation({ action, target, pending, error, onCancel, onConfirm }: {
  action: AdminAction;
  target: string;
  pending: boolean;
  error: string;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const consequences: Record<AdminAction, string> = {
    "deactivate-device": "This device will lose guest access. Its registration will still count toward the invitation's usage limit.",
    "deactivate-invitation": "Stop new devices from joining through this invitation. Existing devices keep access until expiry or revocation. An invitation with no devices is removed.",
    "delete-invitation": "Permanently delete this invitation and all devices that joined through it. Those devices will lose guest access.",
  };
  return <>
    <p><strong>{target}</strong></p>
    <p>{consequences[action]}</p>
    {error && <p className="error" role="alert">{error}</p>}
    {pending && <p role="status">Saving access change...</p>}
    <div className="dialog-actions">
      <button type="button" className="action-button" onClick={onCancel} disabled={pending}>Cancel</button>
      <button type="button" className="action-button danger" onClick={onConfirm} disabled={pending}>{actionLabels[action]}</button>
    </div>
  </>;
}
