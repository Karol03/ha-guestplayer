import { fireEvent, render, screen } from "@testing-library/react";
import type { InvitationCreateResponse } from "@guestplayer/shared";
import QRCode from "qrcode";
import { InvitationGenerator } from "./InvitationGenerator";
import { buildInvitationUrl } from "../services/invitationUrl";

test("keeps the original form defaults and validates before creation", async () => {
  const create = vi.fn();
  render(<InvitationGenerator onGenerate={create} />);
  const generate = screen.getByRole("button", { name: "Generate invitation" });
  const limit = screen.getByLabelText("Usage limit");
  expect(limit).toHaveValue(1);
  expect(generate).toBeDisabled();
  fireEvent.click(screen.getByLabelText("Volume"));
  fireEvent.change(limit, { target: { value: "17" } });
  fireEvent.click(generate);
  expect(await screen.findByRole("alert")).toHaveTextContent("between 1 and 16");
  expect(limit).toHaveValue(17);
  expect(screen.getByLabelText("Volume")).toBeChecked();
  expect(create).not.toHaveBeenCalled();
});

test("clamps a past start date and preserves the form when the server rejects creation", async () => {
  const now = new Date("2026-12-17T12:34:56Z");
  vi.setSystemTime(now);
  try {
    const create = vi.fn().mockRejectedValue(new Error("A public URL is required"));
    render(<InvitationGenerator onGenerate={create} />);
    const start = screen.getByLabelText("Start date");
    const past = new Date(now.getTime() - 3_600_000);
    const localPast = new Date(past.getTime() - past.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
    fireEvent.change(start, { target: { value: localPast } });
    fireEvent.click(screen.getByLabelText("Volume"));
    fireEvent.click(screen.getByRole("button", { name: "Generate invitation" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("A public URL is required");
    expect(create).toHaveBeenCalledWith(expect.objectContaining({ start_at: now.toISOString(), privileges: ["volume"] }));
    expect(start).toHaveValue(localPast);
    expect(screen.getByLabelText("Volume")).toBeChecked();
  } finally {
    vi.useRealTimers();
  }
});

test("preserves the link and token when QR rendering fails and prevents repeat creation", async () => {
  const qr = vi.spyOn(QRCode, "toDataURL").mockRejectedValue(new Error("QR unavailable"));
  const result: InvitationCreateResponse = {
    token: "sample-token", public_url: "https://music.example",
    invitation: { id: "created", status: "active", usage_count: 0, usage_limit: 1, privileges: ["volume"],
      created_at: "2026-12-18T10:00:00Z", start_at: "2026-12-18T10:00:00Z", end_at: "2026-12-19T10:00:00Z" },
  };
  let finish!: (value: InvitationCreateResponse) => void;
  const create = vi.fn(() => new Promise<InvitationCreateResponse>((resolve) => { finish = resolve; }));
  try {
    render(<InvitationGenerator onGenerate={create} />);
    fireEvent.click(screen.getByLabelText("Volume"));
    fireEvent.click(screen.getByRole("button", { name: "Generate invitation" }));
    const pending = screen.getByRole("button", { name: /Generating/ });
    expect(pending).toBeDisabled();
    fireEvent.submit(pending.closest("form")!);
    expect(create).toHaveBeenCalledOnce();
    finish(result);
    expect(await screen.findByRole("alert")).toHaveTextContent("QR code could not be rendered");
    const link = "https://music.example/invitation#token=sample-token";
    expect(screen.getByLabelText("Invitation link")).toHaveValue(link);
    expect(screen.getByLabelText("Invitation token")).toHaveValue("sample-token");
    expect(qr).toHaveBeenCalledWith(link, expect.anything());
  } finally {
    qr.mockRestore();
  }
});

test("percent-encodes special characters in the invitation URL", () => {
  expect(buildInvitationUrl("a+b/c=", "https://music.example/")).toBe(
    "https://music.example/invitation#token=a%2Bb%2Fc%3D",
  );
});
