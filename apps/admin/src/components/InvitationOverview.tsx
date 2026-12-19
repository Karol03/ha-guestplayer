import type { ReactNode } from "react";
import { MARKER_COLORS, USER_MARKS, UserMark, type AdminDevice } from "@guestplayer/shared";
import type { AdminOverview } from "../services/useAdminOverview";
import { MAX_INVITATION_GROUPS } from "../invitationLimits";
import { AdminIcon } from "./AdminDialog";
import { actionLabels, actionTone, DeviceSummary, type AdminAction } from "./AdminItemDetails";
import { formatValidity, groupInvitations, invitationAction, invitationStatus } from "./invitationOverviewModel";

function DeviceTiles({ devices, onDevice, disableInactive = false }: {
  devices: AdminDevice[];
  onDevice: (id: string) => void;
  disableInactive?: boolean;
}) {
  return (
    <div className="device-grid">
      {devices.map((device) => (
        <button type="button" className="device-tile" key={device.id} disabled={disableInactive && !device.active}
          onClick={() => onDevice(device.id)}>
          <DeviceSummary device={device} />
          <UserMark marker={device.marker} />
        </button>
      ))}
    </div>
  );
}

type InvitationAccessAction = Exclude<AdminAction, "deactivate-device">;

export function InvitationOverview({ data, partial = false, awaitingRefresh, loading, error, onRetry, onPermissions,
  onInvitationAction, onDevice, pending, now = Date.now(), children }: {
  data: AdminOverview | null;
  partial?: boolean;
  awaitingRefresh?: ReadonlySet<string>;
  loading: boolean;
  error: string;
  onRetry: () => void;
  onPermissions: (id: string) => void;
  onInvitationAction: (id: string, action: InvitationAccessAction) => void;
  onDevice: (id: string) => void;
  pending?: boolean;
  now?: number;
  children?: ReactNode;
}) {
  const { groups, unmatched } = data ? groupInvitations(data) : { groups: [], unmatched: [] };
  const usedMarkers = data?.devices.filter(device => device.marker).length ?? 0;
  const markerCapacity = MARKER_COLORS.length * USER_MARKS.length;
  return (
    <section aria-labelledby="invitation-overview">
      <h2 className="overview-heading" id="invitation-overview">Invitations</h2>
      {loading && <p className="overview-feedback" role="status">{data ? "Refreshing invitations..." : "Loading invitations..."}</p>}
      {error && <div className="overview-feedback">
        <p className="error" role="alert">{data ? `Could not refresh the overview: ${error}` : error}</p>
        <button type="button" className="action-button" onClick={onRetry}>Retry</button>
      </div>}
      {partial && <p className="overview-feedback">Only confirmed new invitations are shown until the overview loads.</p>}
      {data && !partial && <p className="overview-feedback">
        Invitation groups: {groups.length} / {MAX_INVITATION_GROUPS}.{" "}
        Token markers: {usedMarkers} / {markerCapacity}.
        {groups.length >= MAX_INVITATION_GROUPS && " Remove an invitation before creating another."}
        {usedMarkers >= markerCapacity && " New devices cannot join until a token record is permanently removed."}
      </p>}
      {data && !error && !loading && groups.length === 0 && <p className="overview-feedback">No invitations are available.</p>}
      <div className="invitation-grid">
        {groups.map(({ invitation, devices }) => {
          const dashboard = invitation.source === "dashboard";
          const stale = awaitingRefresh?.has(invitation.id);
          const status = stale ? "Awaiting refresh" : invitationStatus(invitation, now);
          const availableAction = !stale && invitationAction(invitation, now);
          const action = availableAction ? `${availableAction}-invitation` as const : null;
          return (
            <article key={invitation.id}
              className={`invitation-card${dashboard ? " invitation-card--dashboard" : ""}`}
              aria-label={`Invitation ${invitation.id}`}>
              <div className="invitation-line">
                <time dateTime={invitation.start_at} title={formatValidity(invitation.start_at)}>{formatValidity(invitation.start_at, true)}</time>
                <span aria-hidden="true">&rarr;</span><span className="sr-only">to</span>
                <time dateTime={invitation.end_at} title={formatValidity(invitation.end_at)}>{formatValidity(invitation.end_at, true)}</time>
                <span className="invitation-usage" aria-label={`${invitation.usage_count} of ${invitation.usage_limit} uses`}>
                  {invitation.usage_count} / {invitation.usage_limit}
                </span>
                <button type="button" className="icon-button" aria-label={`Permissions: ${invitation.id}`} title="Permissions"
                  onClick={() => onPermissions(invitation.id)}><AdminIcon name="shield" /></button>
                {action && <button type="button" className={`icon-button ${actionTone(action)}`} disabled={pending}
                  aria-label={`${actionLabels[action]}: ${invitation.id}`} title={actionLabels[action]}
                  onClick={() => onInvitationAction(invitation.id, action)}>
                  <AdminIcon name={availableAction === "delete" ? "trash" : "ban"} />
                </button>}
              </div>
              <p className="invitation-status">
                <span className="badge" data-state={status}>{status}</span>
                {dashboard && <span className="invitation-source">Dashboard invitation</span>}
              </p>
              {devices.length ? <DeviceTiles devices={devices} onDevice={onDevice} disableInactive />
                : <p className="waiting-state">{partial ? "Device list unavailable" : "Waiting for devices to join"}</p>}
            </article>
          );
        })}
        {children}
      </div>
      {unmatched.length > 0 && (
        <section className="invitation-card unmatched-devices" aria-labelledby="unmatched-devices">
          <h3 id="unmatched-devices">Devices without a matching invitation</h3>
          <DeviceTiles devices={unmatched} onDevice={onDevice} />
        </section>
      )}
    </section>
  );
}
