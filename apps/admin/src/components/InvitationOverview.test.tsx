import { fireEvent, render, screen, within } from "@testing-library/react";
import type { AdminDevice, AdminInvitation } from "@guestplayer/shared";
import { DeviceSummary } from "./AdminItemDetails";
import { InvitationOverview } from "./InvitationOverview";

const now = Date.parse("2026-12-18T12:00:00Z");
const invitation: AdminInvitation = {
  id: "first", source: "addon", status: "active", start_at: "2026-12-18T11:00:00Z", end_at: "2026-12-18T13:00:00Z",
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
        { ...device, id: "unmatched", invitation_id: "gone", name: "Legacy device", device_summary: null, active: false },
      ],
    }}
    loading={false} error="" onRetry={vi.fn()} onPermissions={vi.fn()} onInvitationAction={vi.fn()} onDevice={onDevice} now={now}
  />);
  const group = within(screen.getByRole("article", { name: "Invitation first" }));
  expect(group.getByText("7 / 16")).toBeVisible();
  const tiles = group.getAllByRole("button", { name: "Pixel 8 · Android 15 · Chrome 08:05 18-12-2026" });
  expect(tiles).toHaveLength(17);
  expect(tiles[0].children).toHaveLength(3);
  expect(tiles[0].querySelector("svg")).toBeVisible();
  expect(tiles[0]).toBeDisabled();
  fireEvent.click(tiles[0]);
  expect(onDevice).not.toHaveBeenCalled();
  fireEvent.click(tiles[1]);
  expect(onDevice).toHaveBeenCalledWith("device-1");
  expect(within(screen.getByRole("article", { name: "Invitation future" })).getByText("Scheduled")).toBeVisible();
  expect(within(screen.getByRole("article", { name: "Invitation past" })).getByText("Expired")).toBeVisible();
  expect(within(screen.getByRole("region", { name: "Devices without a matching invitation" })).getByRole("button", { name: /Legacy device/ })).toBeEnabled();
});

test("shows distinct stable marks on same-name devices including unmatched records", () => {
  const data = {
    invitations: [invitation],
    devices: [
      { ...device, marker: { color_id: 0, mark_id: 0 } },
      { ...device, id: "unmatched", invitation_id: null, active: false, marker: { color_id: 1, mark_id: 16 } },
      { ...device, id: "tokenless", marker: null },
    ],
  };
  const overview = <InvitationOverview data={data} loading={false} error="" onRetry={vi.fn()}
    onPermissions={vi.fn()} onInvitationAction={vi.fn()} onDevice={vi.fn()} now={now} />;
  const { container, rerender } = render(overview);
  const getMarks = () => Array.from(container.querySelectorAll("svg.user-mark"));
  const [first, second] = getMarks();
  expect(getMarks()).toHaveLength(2);
  expect(first).toHaveAttribute("width", "32");
  expect(second).toHaveAttribute("height", "24");
  expect(second.querySelector("path")).toHaveAttribute("stroke-width", "8");
  expect(second.querySelector("path")).toHaveAttribute("color", "#442366");
  rerender(overview);
  expect(getMarks().map(mark => mark.outerHTML)).toEqual([first.outerHTML, second.outerHTML]);
});

test("distinguishes dashboard invitations without replacing their status or actions", () => {
  const onPermissions = vi.fn();
  render(<InvitationOverview data={{
    invitations: [
      invitation, { ...invitation, id: "quick", source: "dashboard" },
      { ...invitation, id: "legacy", source: "unknown" },
    ],
    devices: [],
  }} loading={false} error="" onRetry={vi.fn()} onPermissions={onPermissions}
    onInvitationAction={vi.fn()} onDevice={vi.fn()} now={now} />);

  const quick = screen.getByRole("article", { name: "Invitation quick" });
  expect(quick).toHaveClass("invitation-card--dashboard");
  expect(within(quick).getByText("Dashboard invitation")).toBeVisible();
  expect(within(quick).getByText("Active")).toBeVisible();
  fireEvent.click(within(quick).getByRole("button", { name: "Permissions: quick" }));
  expect(onPermissions).toHaveBeenCalledWith("quick");
  for (const id of ["first", "legacy"]) {
    const card = screen.getByRole("article", { name: `Invitation ${id}` });
    expect(card).not.toHaveClass("invitation-card--dashboard");
    expect(within(card).queryByText("Dashboard invitation")).not.toBeInTheDocument();
  }
});

test("keeps failed overview reads distinct from an empty overview and offers retry", () => {
  const retry = vi.fn();
  render(<InvitationOverview data={null} loading={false} error="Could not load"
    onRetry={retry} onPermissions={vi.fn()} onInvitationAction={vi.fn()} onDevice={vi.fn()} />);
  expect(screen.getByRole("alert")).toHaveTextContent("Could not load");
  expect(screen.queryByText("No invitations are available.")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(retry).toHaveBeenCalledOnce();
});

test("shows the system version and local join time without browser version or extra details", () => {
  const { rerender, container } = render(<DeviceSummary device={device} />);
  expect(screen.getByText("Pixel 8 · Android 15 · Chrome")).toBeVisible();
  expect(screen.getByText("08:05 18-12-2026")).toBeVisible();
  expect(container).not.toHaveTextContent(/131|key-1|Active|first/);
  rerender(<DeviceSummary device={{
    ...device, device_summary: { model: null, system: "Android", system_version: null, browser: null, browser_version: "131" },
  }} />);
  expect(screen.getByText("Unknown · Android · Unknown")).toBeVisible();
  rerender(<DeviceSummary device={{
    ...device, name: "Legacy label", key: "legacy-key", device_summary: null,
    created_at: "2026-02-30T09:05:00Z",
  }} />);
  expect(screen.getByText("Legacy label")).toBeVisible();
  expect(screen.getByText("Unknown join time")).toBeVisible();
});
