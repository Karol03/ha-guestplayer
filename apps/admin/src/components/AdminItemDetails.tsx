import { Fragment, type ReactNode } from "react";
import type { AdminDevice, AdminInvitation } from "@guestplayer/shared";
import { AdminIcon } from "./AdminDialog";
import { deviceDescription, deviceIcon, formatJoined, privilegeLabels } from "./invitationOverviewModel";

export function DetailList({ rows }: { rows: Array<[string, ReactNode]> }) {
  return <dl className="detail-list">
    {rows.map(([label, value]) => <Fragment key={label}><dt>{label}</dt><dd>{value}</dd></Fragment>)}
  </dl>;
}

export function DeviceSummary({ device }: { device: AdminDevice }) {
  return <>
    <AdminIcon name={deviceIcon(device)} />
    <span>{deviceDescription(device)}</span>
    <span className="device-joined">{formatJoined(device)}</span>
  </>;
}

export function InvitationPermissions({ privileges }: { privileges: AdminInvitation["privileges"] }) {
  return privileges.length
    ? <ul className="permission-list">{privileges.map((privilege) => (
      <li key={privilege}>{privilegeLabels[privilege] ?? privilege}</li>
    ))}</ul>
    : <p>None</p>;
}

export type AdminAction = "deactivate-device" | "deactivate-invitation" | "delete-invitation";

export const actionLabels: Record<AdminAction, string> = {
  "deactivate-device": "Deactivate device",
  "deactivate-invitation": "Deactivate invitation",
  "delete-invitation": "Delete invitation",
};

export const actionTone = (action: AdminAction) => action === "deactivate-invitation" ? "caution" : "danger";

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
    "delete-invitation": "Are you sure you want to delete this invitation?",
  };
  return <>
    {action === "deactivate-device" && <p><strong>{target}</strong></p>}
    <p>{consequences[action]}</p>
    {error && <p className="error" role="alert">{error}</p>}
    {pending && <p role="status">Saving access change...</p>}
    <div className="dialog-actions">
      <button type="button" className="action-button" onClick={onCancel} disabled={pending}>Cancel</button>
      <button type="button" className={`action-button ${actionTone(action)}`} onClick={onConfirm} disabled={pending}>{actionLabels[action]}</button>
    </div>
  </>;
}
