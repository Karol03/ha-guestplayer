import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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
  };
  const { rerender } = render(<DeviceList devices={[]} onDeactivate={onDeactivate} busyId={null} />);
  expect(screen.getByText("No devices are registered.")).toBeInTheDocument();
  rerender(<DeviceList devices={[device]} onDeactivate={onDeactivate} busyId={null} />);
  fireEvent.click(screen.getByRole("button", { name: "Deactivate" }));
  expect(onDeactivate).toHaveBeenCalledWith(device);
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
      busyId={null}
    />,
  );
  expect(screen.getByText("inactive")).toBeInTheDocument();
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
  const onDeactivate = vi.fn();
  render(<InvitationList invitations={[invitation]} onDeactivate={onDeactivate} busyId={null} />);
  fireEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(onDeactivate).toHaveBeenCalledWith(invitation);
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
