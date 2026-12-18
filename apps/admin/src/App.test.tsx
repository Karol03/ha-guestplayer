import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { AdminInvitation } from "@guestplayer/shared";
import { DeviceList } from "./components/DeviceList";
import { InvitationGenerator } from "./components/InvitationGenerator";
import { InvitationList } from "./components/InvitationList";
import { buildInvitationUrl } from "./services/invitationUrl";
import { App } from "./App";

test("renders administrator settings", () => {
  render(<App />);
  expect(screen.getByText("GuestPlayer Admin")).toBeInTheDocument();
});

test("renders device empty state and confirms deactivation", () => {
  const onDeactivate = vi.fn();
  const device = {
    id: "device-1",
    name: "Living room",
    key: "key-1",
    invitation_id: null,
    active: true,
    created_at: "2026-12-16T20:00:00Z",
    device_summary: null,
  };
  const { rerender } = render(<DeviceList devices={[]} onDeactivate={onDeactivate} busyId={null} />);
  expect(screen.getByText("No devices are registered.")).toBeInTheDocument();
  rerender(<DeviceList devices={[device]} onDeactivate={onDeactivate} busyId={null} />);
  expect(screen.getAllByRole('cell', { name: '—' })).toHaveLength(2);
  fireEvent.click(screen.getByRole("button", { name: "Deactivate" }));
  expect(onDeactivate).toHaveBeenCalledWith(device);
});

test("shows the model and versions on separate lines and the original local join time", () => {
  const device = {
    id: 'device-1',
    name: 'Pixel 8',
    key: 'key-1',
    invitation_id: 'invitation-1',
    active: true,
    created_at: new Date(2026, 11, 17, 0, 5).toISOString(),
    device_summary: {
      model: 'Pixel 8',
      system: 'Android',
      system_version: '15',
      browser: 'Chrome',
      browser_version: '131.0.6778.81',
    },
  };
  render(<DeviceList devices={[device]} onDeactivate={vi.fn()} busyId={null} />);
  const details = screen.getByText('Android 15 · Chrome 131.0.6778.81');
  expect(details.previousElementSibling).toHaveTextContent('Pixel 8');
  expect(screen.getByRole('columnheader', { name: 'Joined' })).toBeVisible();
  expect(screen.getByRole('cell', { name: '00:05 17-12-2026' })).toBeVisible();
});

test('keeps recognizable details, legacy labels, and valid historical join times', () => {
  const base = {
    name: 'Legacy label',
    invitation_id: 'invitation-1',
    active: true,
    created_at: new Date(2026, 0, 2, 9, 5).toISOString(),
    device_summary: null,
  };
  render(
    <DeviceList
      devices={[
        { ...base, id: 'legacy', key: 'legacy-key' },
        { ...base, id: 'invalid', key: 'invalid-key', created_at: '2026-01-02T09:05:00' },
        {
          ...base,
          id: 'partial',
          key: 'partial-key',
          device_summary: {
            model: null, system: 'iOS', system_version: null,
            browser: 'Safari', browser_version: '18.2',
          },
        },
        {
          ...base,
          id: 'unknown',
          key: 'unknown-key',
          created_at: '2026-02-30T09:05:00Z',
          device_summary: {
            model: null, system: null, system_version: null,
            browser: null, browser_version: null,
          },
        },
      ]}
      onDeactivate={vi.fn()}
      busyId={null}
    />,
  );
  expect(screen.getAllByRole('cell', { name: 'Legacy label' })).toHaveLength(2);
  expect(screen.getAllByRole('cell', { name: '09:05 02-01-2026' })).toHaveLength(2);
  expect(screen.getAllByRole('cell', { name: '—' })).toHaveLength(2);
  expect(screen.getByText('iOS · Safari 18.2').previousElementSibling).toHaveTextContent('Unknown');
  expect(screen.getByText('Unknown · Unknown').previousElementSibling).toHaveTextContent('Unknown');
});

test("renders invitation status and usage", () => {
  render(
    <InvitationList
      invitations={[{
        id: "invitation-1",
        status: "inactive",
        start_at: new Date(Date.now() - 86400000).toISOString(),
        end_at: new Date(Date.now() + 86400000).toISOString(),
        usage_count: 2,
        usage_limit: 2,
        privileges: ["volume"],
        created_at: "2026-12-16T20:00:00Z",
      }]}
      onDeactivate={vi.fn()}
      onDelete={vi.fn()}
      busyId={null}
    />,
  );
  expect(screen.getByText("Inactive")).toBeInTheDocument();
  expect(screen.getByText("2 / 2")).toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

test("offers deletion for an invitation that has not started", () => {
  const now = Date.now();
  const invitation = {
    id: "scheduled",
    status: "inactive" as const,
    start_at: new Date(now + 86400000).toISOString(),
    end_at: new Date(now + 2 * 86400000).toISOString(),
    usage_count: 0,
    usage_limit: 1,
    privileges: [],
    created_at: new Date(now).toISOString(),
  };
  const onDelete = vi.fn();
  render(<InvitationList invitations={[invitation]} onDeactivate={vi.fn()} onDelete={onDelete} busyId={null} />);
  fireEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(onDelete).toHaveBeenCalledWith(invitation);
});

test("deactivates without deleting, then offers only confirmed deletion", async () => {
  const invitation: AdminInvitation = {
    id: "invitation-1",
    status: "active",
    start_at: new Date(Date.now() - 86400000).toISOString(),
    end_at: new Date(Date.now() + 86400000).toISOString(),
    usage_count: 1,
    usage_limit: 2,
    privileges: ["volume"],
    created_at: new Date().toISOString(),
  };
  let items = [invitation];
  const adminFetch = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.endsWith("/config")) return Response.json({ configuration: { public_player_enabled: true } });
    if (url.endsWith("/invitations")) return Response.json({ items });
    if (url.endsWith("/invitations/invitation-1/deactivate") && init?.method === "POST") {
      items = [{ ...invitation, status: "inactive", deactivated_at: new Date().toISOString() }];
    }
    if (url.endsWith("/invitations/invitation-1") && init?.method === "DELETE") items = [];
    return Response.json({ items: [] });
  });
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
  vi.stubGlobal("fetch", adminFetch);
  try {
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Deactivate" }));
    expect(confirm).toHaveBeenLastCalledWith(expect.stringContaining("Stop new devices from joining"));
    expect(await screen.findByText("Inactive")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Deactivate" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(confirm).toHaveBeenLastCalledWith(expect.stringContaining("Permanently delete"));
    expect(await screen.findByText("No invitations are available.")).toBeVisible();
  } finally {
    vi.unstubAllGlobals();
    confirm.mockRestore();
  }
});

test("generates an invitation starting now when the selected start is in the past", async () => {
  const now = new Date("2026-12-17T12:34:56Z");
  vi.setSystemTime(now);
  try {
    const onGenerate = vi.fn().mockResolvedValue({
      token: "token-text",
      public_url: "https://music.example",
    });
    render(<InvitationGenerator onGenerate={onGenerate} />);
    const past = new Date(now.getTime() - 60 * 60 * 1000);
    const offset = past.getTimezoneOffset() * 60000;
    fireEvent.change(screen.getByLabelText("Start date"), {
      target: { value: new Date(past.getTime() - offset).toISOString().slice(0, 16) },
    });
    fireEvent.click(screen.getByLabelText("Volume"));
    fireEvent.click(screen.getByRole("button", { name: "Generate invitation" }));
    expect(onGenerate).toHaveBeenCalledWith(expect.objectContaining({
      start_at: now.toISOString(),
      privileges: ["volume"],
    }));
    await waitFor(() => expect(
      screen.getByText("https://music.example/invitation#token=token-text"),
    ).toBeInTheDocument());
    await waitFor(() => expect(screen.getByAltText("Invitation link QR code")).toBeInTheDocument());
    expect(screen.getByLabelText("Invitation token")).toHaveValue("token-text");
  } finally {
    vi.useRealTimers();
  }
});

test("requires a privilege to generate an invitation", () => {
  const onGenerate = vi.fn();
  render(<InvitationGenerator onGenerate={onGenerate} />);
  const generate = screen.getByRole("button", { name: "Generate invitation" });
  const volume = screen.getByLabelText("Volume");
  expect(generate).toBeDisabled();
  fireEvent.click(volume);
  expect(generate).toBeEnabled();
  fireEvent.click(volume);
  expect(generate).toBeDisabled();
  fireEvent.submit(generate.closest("form")!);
  expect(onGenerate).not.toHaveBeenCalled();
});

test("percent-encodes special characters in the invitation URL", () => {
  expect(buildInvitationUrl("a+b/c=", "https://music.example/")).toBe(
    "https://music.example/invitation#token=a%2Bb%2Fc%3D",
  );
});
