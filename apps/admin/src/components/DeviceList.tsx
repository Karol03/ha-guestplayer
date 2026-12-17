import type { AdminDevice } from "@guestplayer/shared";

interface DeviceListProps {
  devices: AdminDevice[];
  onDeactivate: (device: AdminDevice) => void;
  busyId: string | null;
}

export function DeviceList({ devices, onDeactivate, busyId }: DeviceListProps) {
  if (devices.length === 0) {
    return <p role="status">No devices are registered.</p>;
  }
  return (
    <div className="table-wrap">
      <table>
        <caption className="sr-only">Registered devices</caption>
        <thead><tr><th>Name</th><th>Key</th><th>Invitation</th><th>Status</th><th>Actions</th></tr></thead>
        <tbody>
          {devices.map((device) => (
            <tr key={device.id}>
              <td>{device.name}</td>
              <td><code>{device.key}</code></td>
              <td>{device.invitation_id ?? "—"}</td>
              <td><span className={`status status-${device.active ? "active" : "inactive"}`}>{device.active ? "Active" : "Inactive"}</span></td>
              <td>
                {device.active && (
                  <button
                    type="button"
                    disabled={busyId === device.id}
                    onClick={() => onDeactivate(device)}
                  >
                    {busyId === device.id ? "Deactivating…" : "Deactivate"}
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
