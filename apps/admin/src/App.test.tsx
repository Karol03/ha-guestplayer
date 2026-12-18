import { fireEvent, render, screen, within } from "@testing-library/react";
import type { AdminInvitation } from "@guestplayer/shared";
import { App } from "./App";

beforeAll(() => {
  HTMLDialogElement.prototype.showModal ??= function () { this.open = true; };
  HTMLDialogElement.prototype.close ??= function () { this.open = false; };
});

afterEach(() => vi.unstubAllGlobals());

function fixture() {
  const invitation: AdminInvitation = {
    id: "invitation-1", status: "active", usage_count: 1, usage_limit: 2, privileges: ["volume"],
    start_at: new Date(Date.now() - 3_600_000).toISOString(),
    end_at: new Date(Date.now() + 3_600_000).toISOString(),
    created_at: new Date().toISOString(),
  };
  let items = [invitation];
  let failRead = false;
  const fetchAdmin = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.endsWith("/config")) return Response.json({ configuration: { public_player_enabled: true } });
    if (url.endsWith("/health")) return Response.json({}, { status: 503 });
    if (url.endsWith("/invitations")) return failRead ? Response.json({}, { status: 500 }) : Response.json({ items });
    if (url.endsWith("/invitations/invitation-1/deactivate") && init?.method === "POST") {
      items = [{ ...invitation, status: "inactive", deactivated_at: new Date().toISOString() }];
    }
    if (url.endsWith("/invitations/invitation-1") && init?.method === "DELETE") {
      items = [];
      failRead = true;
    }
    return Response.json({ items: [] });
  });
  vi.stubGlobal("fetch", fetchAdmin);
  return { fetchAdmin, allowReads: () => { failRead = false; } };
}

test("keeps invitation deactivation distinct from deletion and refresh errors distinct from successful changes", async () => {
  const { fetchAdmin, allowReads } = fixture();
  render(<App />);
  const opener = await screen.findByRole("button", { name: "Invitation details: invitation-1" });
  const dialog = () => within(screen.getByRole("dialog"));
  fireEvent.click(opener);
  fireEvent.click(dialog().getByRole("button", { name: "Deactivate invitation" }));
  expect(dialog().getByText(/Existing devices keep access/)).toBeVisible();
  fireEvent.click(dialog().getByRole("button", { name: "Cancel" }));
  expect(fetchAdmin.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
  fireEvent.click(dialog().getByRole("button", { name: "Deactivate invitation" }));
  fireEvent.click(dialog().getByRole("button", { name: "Deactivate invitation" }));
  expect(await screen.findByText("Invitation deactivated.")).toBeVisible();
  fireEvent.click(opener);
  expect(dialog().queryByRole("button", { name: "Deactivate invitation" })).not.toBeInTheDocument();
  fireEvent.click(dialog().getByRole("button", { name: "Delete invitation" }));
  expect(dialog().getByText(/Permanently delete this invitation/)).toBeVisible();
  fireEvent.click(dialog().getByRole("button", { name: "Delete invitation" }));
  expect(await screen.findByText("Invitation deleted.")).toBeVisible();
  expect(await screen.findByRole("alert")).toHaveTextContent("Could not refresh the overview");
  expect(screen.queryByRole("button", { name: /Invitation details:/ })).not.toBeInTheDocument();
  allowReads();
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(await screen.findByText("No invitations are available.")).toBeVisible();
  expect(fetchAdmin.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(1);
});

test("a rejected invitation deletion leaves the invitation and its devices unchanged and can be retried", async () => {
  const invitation = {
    id: "full", status: "full", usage_count: 1, usage_limit: 1, privileges: ["volume"],
    start_at: new Date(Date.now() - 3_600_000).toISOString(),
    end_at: new Date(Date.now() + 3_600_000).toISOString(),
  };
  const device = { id: "device", name: "Guest phone", key: "key", active: true, invitation_id: "full" };
  let finish!: (response: Response) => void;
  const fetchAdmin = vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "DELETE") return new Promise<Response>((resolve) => { finish = resolve; });
    if (url.endsWith("/config")) return Response.json({ configuration: { public_player_enabled: true } });
    return Response.json({ items: url.endsWith("/invitations") ? [invitation] : url.endsWith("/devices") ? [device] : [] });
  });
  vi.stubGlobal("fetch", fetchAdmin);

  render(<App />);
  const card = await screen.findByRole("article", { name: "Invitation full" });
  fireEvent.click(within(card).getByRole("button", { name: /Invitation details/ }));
  const remove = () => within(screen.getByRole("dialog")).getByRole("button", { name: "Delete invitation" });
  fireEvent.click(remove());
  fireEvent.click(remove());
  expect(remove()).toBeDisabled();
  fireEvent.click(remove());
  expect(fetchAdmin.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(1);
  finish(Response.json({ error: { message: "Deletion was rejected" } }, { status: 409 }));

  expect(await within(screen.getByRole("dialog")).findByRole("alert")).toHaveTextContent("Deletion was rejected");
  expect(remove()).toBeEnabled();
  expect(screen.queryByText("Invitation deleted.")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Close dialog" }));
  expect(within(card).getByText("Full")).toBeVisible();
  expect(within(card).getByRole("button", { name: "Guest phone, Active" })).toBeVisible();
});

test.each([false, true])("shows a confirmed invitation after a failed refresh (initial read fails: %s)", async (initialFailure) => {
  const result = {
    invitation: {
      id: "created", status: "active", start_at: new Date().toISOString(),
      end_at: new Date(Date.now() + 3_600_000).toISOString(), usage_count: 0, usage_limit: 1, privileges: ["volume"],
    },
    token: "new-token", public_url: "https://music.example",
  };
  let created = false;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url.endsWith("/config")) return Response.json({ configuration: { public_player_enabled: true } });
    if (url.endsWith("/invitations") && init?.method === "POST") {
      created = true;
      return Response.json(result);
    }
    if (url.endsWith("/invitations") && (created || initialFailure)) return Response.json({}, { status: 502 });
    return Response.json({ items: [] });
  }));
  render(<App />);
  if (initialFailure) await screen.findByRole("alert");
  else await screen.findByText("No invitations are available.");
  fireEvent.click(screen.getByRole("button", { name: "New invitation" }));
  fireEvent.click(screen.getByLabelText("Volume"));
  fireEvent.click(screen.getByRole("button", { name: "Generate invitation" }));
  expect(await screen.findByLabelText("Invitation link")).toHaveValue("https://music.example/invitation#token=new-token");
  expect(await screen.findByAltText("Invitation link QR code")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Close dialog" }));
  expect(screen.queryByDisplayValue(/new-token/)).not.toBeInTheDocument();
  expect(screen.getByRole("article", { name: "Invitation created" })).toBeVisible();
  expect(screen.getByRole("button", { name: "Retry" })).toBeVisible();
  if (initialFailure) expect(screen.getByText(/Only confirmed new invitations/)).toBeVisible();
});

test("keeps a deleted scheduled invitation out of the partial overview when refresh fails", async () => {
  const start = new Date(Date.now() + 3_600_000);
  const end = new Date(Date.now() + 86_400_000);
  const ids = ["scheduled", "unrelated"];
  const fetchAdmin = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.endsWith("/config")) return Response.json({ configuration: { public_player_enabled: true } });
    if (url.endsWith("/invitations") && init?.method === "POST") {
      const id = ids.shift();
      return Response.json({
        invitation: {
          id, status: "inactive", start_at: start.toISOString(), end_at: end.toISOString(),
          usage_count: 0, usage_limit: 1, privileges: ["volume"],
        },
        token: `${id}-token`, public_url: "https://music.example",
      });
    }
    if (url.endsWith("/invitations/scheduled") && init?.method === "DELETE") {
      return Response.json({ status: "deleted", invitation_id: "scheduled" });
    }
    return url.endsWith("/invitations") ? Response.json({}, { status: 502 }) : Response.json({ items: [] });
  });
  vi.stubGlobal("fetch", fetchAdmin);

  render(<App />);
  await screen.findByRole("alert");
  for (const id of ["scheduled", "unrelated"]) {
    fireEvent.click(screen.getByRole("button", { name: "New invitation" }));
    fireEvent.change(screen.getByLabelText("Start date"), {
      target: { value: new Date(start.getTime() - start.getTimezoneOffset() * 60_000).toISOString().slice(0, 16) },
    });
    fireEvent.click(screen.getByLabelText("Volume"));
    fireEvent.click(screen.getByRole("button", { name: "Generate invitation" }));
    expect(await screen.findByLabelText("Invitation token")).toHaveValue(`${id}-token`);
    fireEvent.click(screen.getByRole("button", { name: "Close dialog" }));
  }
  fireEvent.click(screen.getByRole("button", { name: "Invitation details: scheduled" }));
  const remove = () => within(screen.getByRole("dialog")).getByRole("button", { name: "Delete invitation" });
  fireEvent.click(remove());
  fireEvent.click(remove());

  expect(await screen.findByText("Invitation deleted.")).toBeVisible();
  expect(await screen.findByRole("alert")).toHaveTextContent("Could not refresh the overview");
  expect(screen.getByRole("button", { name: "Retry" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "Invitation details: scheduled" })).not.toBeInTheDocument();
  expect(screen.getByRole("article", { name: "Invitation unrelated" })).toBeVisible();
  expect(fetchAdmin.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(1);
});

test.each([false, true])("reconciles invitation deactivation only after a successful refresh (retained: %s)", async (retained) => {
  const invitation = {
    id: "target", status: "active", usage_count: Number(retained), usage_limit: 2, privileges: ["volume"],
    start_at: new Date(Date.now() - 3_600_000).toISOString(),
    end_at: new Date(Date.now() + 3_600_000).toISOString(),
  };
  const device = { id: "device", name: "Guest phone", key: "key", active: true, invitation_id: "target" };
  let deactivated = false;
  let failRefresh = true;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "POST") {
      deactivated = true;
      return Response.json({ status: "deactivated", invitation_id: "target" });
    }
    if (url.endsWith("/invitations")) {
      if (deactivated && failRefresh) return Response.json({}, { status: 503 });
      return Response.json({
        items: !deactivated ? [invitation] : retained
          ? [{ ...invitation, status: "inactive", deactivated_at: new Date().toISOString() }] : [],
      });
    }
    if (url.endsWith("/config")) return Response.json({ configuration: { public_player_enabled: true } });
    return Response.json({ items: url.endsWith("/devices") && retained ? [device] : [] });
  }));
  render(<App />);
  const opener = await screen.findByRole("button", { name: "Invitation details: target" });
  fireEvent.click(opener);
  const action = () => within(screen.getByRole("dialog")).getByRole("button", { name: "Deactivate invitation" });
  fireEvent.click(action());
  fireEvent.click(action());
  expect(await screen.findByRole("alert")).toHaveTextContent("Could not refresh the overview");
  const card = screen.getByRole("article", { name: "Invitation target" });
  expect(within(card).getByText("Awaiting refresh")).toBeVisible();
  fireEvent.click(opener);
  expect(within(screen.getByRole("dialog")).queryByRole("button", { name: "Delete invitation" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Close dialog" }));

  failRefresh = false;
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  if (retained) {
    expect(await within(card).findByText("Inactive")).toBeVisible();
    expect(within(card).getByRole("button", { name: "Guest phone, Active" })).toBeVisible();
    fireEvent.click(opener);
    expect(within(screen.getByRole("dialog")).getByRole("button", { name: "Delete invitation" })).toBeEnabled();
  } else {
    expect(await screen.findByText("No invitations are available.")).toBeVisible();
    expect(card).not.toBeInTheDocument();
  }
});
