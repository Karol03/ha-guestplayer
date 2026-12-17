import type { AdminInvitation } from "@guestplayer/shared";

interface InvitationListProps {
  invitations: AdminInvitation[];
  onDeactivate: (invitation: AdminInvitation) => void;
  busyId: string | null;
}

export function InvitationList({ invitations, onDeactivate, busyId }: InvitationListProps) {
  if (invitations.length === 0) {
    return <p role="status">No invitations are available.</p>;
  }
  return (
    <div className="table-wrap">
      <table>
        <caption className="sr-only">Invitations</caption>
        <thead><tr><th>Status</th><th>Start</th><th>End</th><th>Usage</th><th>Privileges</th><th>Actions</th></tr></thead>
        <tbody>
          {invitations.map((invitation) => (
            <tr key={invitation.id}>
              <td><span className={`status status-${invitation.status}`}>{invitation.status}</span></td>
              <td>{new Date(invitation.start_at).toLocaleString()}</td>
              <td>{new Date(invitation.end_at).toLocaleString()}</td>
              <td>{invitation.usage_count} / {invitation.usage_limit}</td>
              <td>{invitation.privileges.length ? invitation.privileges.join(", ") : "None"}</td>
              <td>
                {invitation.status === "active" && (
                  <button
                    type="button"
                    disabled={busyId === invitation.id}
                    onClick={() => onDeactivate(invitation)}
                  >
                    {busyId === invitation.id ? "Deactivating…" : "Deactivate"}
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
