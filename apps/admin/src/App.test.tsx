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

test("generates and displays the invitation token", async () => {
  const onGenerate = vi.fn().mockResolvedValue({
    invitation: {
      id: "invitation-1",
      status: "active",
      start_at: new Date(Date.now() + 60000).toISOString(),
      end_at: new Date(Date.now() + 86400000).toISOString(),
      usage_count: 0,
      usage_limit: 1,
      privileges: [],
      created_at: new Date().toISOString(),
    },
    token: "token-text",
    public_url: "https://music.example",
  });
  render(<InvitationGenerator onGenerate={onGenerate} />);
  const toLocalInput = (date: Date) => {
    const offset = date.getTimezoneOffset() * 60000;
    return new Date(date.getTime() - offset).toISOString().slice(0, 16);
  };
  fireEvent.change(screen.getByLabelText("Start date"), {
    target: { value: toLocalInput(new Date(Date.now() + 60 * 60 * 1000)) },
  });
  fireEvent.change(screen.getByLabelText("End date"), {
    target: { value: toLocalInput(new Date(Date.now() + 2 * 60 * 60 * 1000)) },
  });
  fireEvent.click(screen.getByRole("button", { name: "Generate invitation" }));
  await waitFor(() => expect(
    screen.getByText("https://music.example/invitation#token=token-text"),
  ).toBeInTheDocument());
  await waitFor(() => expect(screen.getByAltText("Invitation link QR code")).toBeInTheDocument());
  expect(screen.getByLabelText("Invitation token")).toHaveValue("token-text");
});

test("percent-encodes special characters in the invitation URL", () => {
  expect(buildInvitationUrl("a+b/c=", "https://music.example/")).toBe(
    "https://music.example/invitation#token=a%2Bb%2Fc%3D",
  );
});
