import type { AdminInvitation } from "@guestplayer/shared";

interface InvitationListProps {
  invitations: AdminInvitation[];
  onDeactivate: (invitation: AdminInvitation) => void;
  onDelete: (invitation: AdminInvitation) => void;
  busyId: string | null;
}

export function InvitationList({ invitations, onDeactivate, onDelete, busyId }: InvitationListProps) {
  if (invitations.length === 0) {
    return <p role="status">No invitations are available.</p>;
  }
  const now = Date.now();
  return (
    <div className="table-wrap">
      <table>
        <caption className="sr-only">Invitations</caption>
        <thead><tr><th>Status</th><th>Start</th><th>End</th><th>Usage</th><th>Privileges</th><th>Actions</th></tr></thead>
        <tbody>
          {invitations.map((invitation) => {
            const start = new Date(invitation.start_at);
            const active = invitation.status === "active";
            const full = invitation.status === "full";
            const busy = busyId === invitation.id;
            return (
              <tr key={invitation.id}>
                <td><span className={`status status-${invitation.status}`}>{full ? "Full" : active ? "Active" : "Inactive"}</span></td>
                <td>{start.toLocaleString()}</td>
                <td>{new Date(invitation.end_at).toLocaleString()}</td>
                <td>{invitation.usage_count} / {invitation.usage_limit}</td>
                <td>{invitation.privileges.length ? invitation.privileges.join(", ") : "None"}</td>
                <td>
                  {(active || full || invitation.deactivated_at || start.getTime() > now) && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => (active ? onDeactivate : onDelete)(invitation)}
                    >
                      {active ? (busy ? "Deactivating…" : "Deactivate") : (busy ? "Deleting…" : "Delete")}
                    </button>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
