import type { AdminDevice } from '@guestplayer/shared';

interface DeviceListProps {
  devices: AdminDevice[];
  onDeactivate: (device: AdminDevice) => void;
  busyId: string | null;
}

function formatDetail(name: string | null, version: string | null) {
  return name ? `${name}${version ? ` ${version}` : ''}` : 'Unknown';
}

function formatJoined(device: AdminDevice) {
  const { invitation_id, created_at } = device;
  if (!invitation_id || !/^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/.test(created_at)) {
    return '—';
  }
  const date = new Date(created_at);
  const calendarDate = new Date(`${created_at.slice(0, 10)}T00:00:00Z`);
  if (
    !Number.isFinite(date.getTime()) ||
    calendarDate.getUTCDate() !== Number(created_at.slice(8, 10))
  ) {
    return '—';
  }
  const pad = (part: number) => String(part).padStart(2, '0');
  return `${pad(date.getHours())}:${pad(date.getMinutes())} ${pad(date.getDate())}-${pad(date.getMonth() + 1)}-${String(date.getFullYear()).padStart(4, '0')}`;
}

export function DeviceList({ devices, onDeactivate, busyId }: DeviceListProps) {
  if (devices.length === 0) {
    return <p role="status">No devices are registered.</p>;
  }
  return (
    <div className="table-wrap">
      <table>
        <caption className="sr-only">Registered devices</caption>
        <thead>
          <tr>
            <th>Name</th>
            <th>Joined</th>
            <th>Key</th>
            <th>Invitation</th>
            <th>Status</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {devices.map((device) => (
            <tr key={device.id}>
              <td>
                {device.device_summary ? (
                  <>
                    <div>{device.device_summary.model ?? 'Unknown'}</div>
                    <div>
                      {formatDetail(
                        device.device_summary.system,
                        device.device_summary.system_version,
                      )}
                      {' · '}
                      {formatDetail(
                        device.device_summary.browser,
                        device.device_summary.browser_version,
                      )}
                    </div>
                  </>
                ) : (
                  device.name
                )}
              </td>
              <td>{formatJoined(device)}</td>
              <td>
                <code>{device.key}</code>
              </td>
              <td>{device.invitation_id ?? '—'}</td>
              <td>
                <span className={`status status-${device.active ? 'active' : 'inactive'}`}>
                  {device.active ? 'Active' : 'Inactive'}
                </span>
              </td>
              <td>
                {device.active && (
                  <button
                    type="button"
                    disabled={busyId === device.id}
                    onClick={() => onDeactivate(device)}
                  >
                    {busyId === device.id ? 'Deactivating…' : 'Deactivate'}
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
