import { fireEvent, render, screen } from "@testing-library/react";
import { HealthControl, PlayerAvailability } from "./AdminControls";

afterEach(() => vi.unstubAllGlobals());

test.each([
  [Response.json({ service: "ok", music_assistant: { status: "connected" } }), "Healthy"],
  [Response.json({ service: "ok", music_assistant: { status: "auth_failed" } }), "Degraded"],
  [Response.json({}, { status: 503 }), "Unavailable"],
])("reports health in text without replacing the overview", async (response, label) => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
  render(<><HealthControl fallbackFocus={() => null} /><p>Invitations overview</p></>);
  expect(await screen.findByRole("button", { name: `Health check: ${label}` })).toBeVisible();
  expect(screen.getByText("Invitations overview")).toBeVisible();
});

test("does not commit or repeat a pending save, and retains the saved state on rejection", async () => {
  let finish!: (response: Response) => void;
  const save = vi.fn(() => new Promise<Response>((resolve) => { finish = resolve; }));
  vi.stubGlobal("fetch", vi.fn(async (_url: string, init?: RequestInit) =>
    init?.method === "PUT" ? save() : Response.json({ configuration: { public_player_enabled: false } }),
  ));
  render(<PlayerAvailability />);
  const toggle = await screen.findByRole("switch", { name: "Guest player" });
  expect(toggle).not.toBeChecked();
  fireEvent.click(toggle);
  expect(toggle).toBeDisabled();
  expect(toggle).not.toBeChecked();
  fireEvent.click(toggle);
  expect(save).toHaveBeenCalledOnce();
  finish(Response.json({ error: { message: "Configuration could not be saved" } }, { status: 500 }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Configuration could not be saved");
  expect(toggle).not.toBeChecked();
  expect(toggle).toBeEnabled();
});
