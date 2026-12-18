import { fireEvent, render, screen, within } from "@testing-library/react";
import type { AdminDevice, AdminInvitation } from "@guestplayer/shared";
import { DeviceDetails } from "./AdminItemDetails";
import { InvitationOverview } from "./InvitationOverview";

const now = Date.parse("2026-12-18T12:00:00Z");
const invitation: AdminInvitation = {
  id: "first", status: "active", start_at: "2026-12-18T11:00:00Z", end_at: "2026-12-18T13:00:00Z",
  usage_count: 7, usage_limit: 16, privileges: ["volume"], created_at: "2026-12-18T10:00:00Z",
};
const device: AdminDevice = {
  id: "device", name: "Pixel 8", key: "key-1", invitation_id: "first", active: true,
  created_at: new Date(2026, 11, 18, 8, 5).toISOString(),
  device_summary: { model: "Pixel 8", system: "Android", system_version: "15", browser: "Chrome", browser_version: "131" },
};

test("groups every device by invitation and displays recorded usage and local status", () => {
  const onDevice = vi.fn();
  render(<InvitationOverview
    data={{
      invitations: [
        invitation,
        { ...invitation, id: "future", status: "inactive", start_at: "2026-12-19T13:00:00Z", end_at: "2026-12-20T13:00:00Z" },
        { ...invitation, id: "past", status: "inactive", end_at: "2026-12-18T12:00:00Z" },
      ],
      devices: [
        ...Array.from({ length: 17 }, (_, i) => ({ ...device, id: `device-${i}`, key: `key-${i}`, active: i !== 0 })),
        { ...device, id: "unmatched", invitation_id: "gone", name: "Legacy device", device_summary: null },
      ],
    }}
    loading={false} error="" onRetry={vi.fn()} onInvitation={vi.fn()} onDevice={onDevice} now={now}
  />);
  const group = within(screen.getByRole("article", { name: "Invitation first" }));
  expect(group.getByText("7 / 16")).toBeVisible();
  expect(group.getAllByRole("button", { name: /Pixel 8/ })).toHaveLength(17);
  fireEvent.click(group.getByRole("button", { name: "Pixel 8, Deactivated" }));
  expect(onDevice).toHaveBeenCalledWith("device-0");
  expect(within(screen.getByRole("article", { name: "Invitation future" })).getByText("Scheduled")).toBeVisible();
  expect(within(screen.getByRole("article", { name: "Invitation past" })).getByText("Expired")).toBeVisible();
  expect(within(screen.getByRole("region", { name: "Devices without a matching invitation" })).getByRole("button", { name: /Legacy device/ })).toBeVisible();
});

test("keeps failed overview reads distinct from an empty overview and offers retry", () => {
  const retry = vi.fn();
  render(<InvitationOverview data={null} loading={false} error="Could not load"
    onRetry={retry} onInvitation={vi.fn()} onDevice={vi.fn()} />);
  expect(screen.getByRole("alert")).toHaveTextContent("Could not load");
  expect(screen.queryByText("No invitations are available.")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(retry).toHaveBeenCalledOnce();
});

test("shows device versions, local join time and the key for duplicate models", () => {
  const { rerender } = render(<DeviceDetails device={device} />);
  expect(screen.getByText("Android 15 · Chrome 131")).toBeVisible();
  expect(screen.getByText("08:05 18-12-2026")).toBeVisible();
  expect(screen.getByText("key-1")).toBeVisible();
  rerender(<DeviceDetails device={{
    ...device, name: "Legacy label", key: "legacy-key", device_summary: null,
    created_at: "2026-02-30T09:05:00Z",
  }} />);
  expect(screen.getByText("Legacy label")).toBeVisible();
  expect(screen.getByText("legacy-key")).toBeVisible();
  expect(screen.getByText("Unknown join time")).toBeVisible();
});
