import type { ReactNode } from "react";
import type { AdminDevice } from "@guestplayer/shared";
import type { AdminOverview } from "../services/useAdminOverview";
import { AdminIcon } from "./AdminDialog";
import { deviceIcon, deviceName, deviceState, formatValidity, groupInvitations, invitationStatus } from "./invitationOverviewModel";

function DeviceTiles({ devices, onDevice }: { devices: AdminDevice[]; onDevice: (id: string) => void }) {
  return (
    <div className="device-grid">
      {devices.map((device) => {
        const name = deviceName(device);
        const state = deviceState(device);
        return (
          <button type="button" className="device-tile" key={device.id}
            aria-label={`${name}, ${state}`} title={name} onClick={() => onDevice(device.id)}>
            <AdminIcon name={deviceIcon(device)} />
            <span>{name}</span>
            <span className="badge" data-state={state}>{state}</span>
          </button>
        );
      })}
    </div>
  );
}

export function InvitationOverview({ data, partial = false, awaitingRefresh, loading, error, onRetry, onInvitation, onDevice, now = Date.now(), children }: {
  data: AdminOverview | null;
  partial?: boolean;
  awaitingRefresh?: ReadonlySet<string>;
  loading: boolean;
  error: string;
  onRetry: () => void;
  onInvitation: (id: string) => void;
  onDevice: (id: string) => void;
  now?: number;
  children?: ReactNode;
}) {
  const { groups, unmatched } = data ? groupInvitations(data) : { groups: [], unmatched: [] };
  return (
    <section aria-labelledby="invitation-overview">
      <h2 className="overview-heading" id="invitation-overview">Invitations</h2>
      {loading && <p className="overview-feedback" role="status">{data ? "Refreshing invitations..." : "Loading invitations..."}</p>}
      {error && <div className="overview-feedback">
        <p className="error" role="alert">{data ? `Could not refresh the overview: ${error}` : error}</p>
        <button type="button" className="action-button" onClick={onRetry}>Retry</button>
      </div>}
      {partial && <p className="overview-feedback">Only confirmed new invitations are shown until the overview loads.</p>}
      {data && !error && !loading && groups.length === 0 && <p className="overview-feedback">No invitations are available.</p>}
      <div className="invitation-grid">
        {groups.map(({ invitation, devices }) => {
          const status = awaitingRefresh?.has(invitation.id) ? "Awaiting refresh" : invitationStatus(invitation, now);
          return (
            <article key={invitation.id} className="invitation-card" aria-label={`Invitation ${invitation.id}`}>
              <div className="invitation-line">
                <time dateTime={invitation.start_at} title={formatValidity(invitation.start_at)}>{formatValidity(invitation.start_at, true)}</time>
                <span aria-hidden="true">&rarr;</span><span className="sr-only">to</span>
                <time dateTime={invitation.end_at} title={formatValidity(invitation.end_at)}>{formatValidity(invitation.end_at, true)}</time>
                <span className="invitation-usage" aria-label={`${invitation.usage_count} of ${invitation.usage_limit} uses`}>
                  {invitation.usage_count} / {invitation.usage_limit}
                </span>
                <button type="button" className="icon-button" aria-label={`Invitation details: ${invitation.id}`}
                  onClick={() => onInvitation(invitation.id)}><AdminIcon name="more" /></button>
              </div>
              <p className="invitation-status"><span className="badge" data-state={status}>{status}</span></p>
              {devices.length ? <DeviceTiles devices={devices} onDevice={onDevice} />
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
