import { act, fireEvent, render, screen } from "@testing-library/react";
import type { InvitationCreateResponse } from "@guestplayer/shared";
import QRCode from "qrcode";
import { InvitationGenerator } from "./InvitationGenerator";
import { buildInvitationUrl } from "../services/invitationUrl";

const invitationResult: InvitationCreateResponse = {
  token: "sample-token", public_url: "https://music.example",
  invitation: { id: "created", status: "active", usage_count: 0, usage_limit: 1, privileges: ["volume"],
    created_at: "2026-12-18T10:00:00Z", start_at: "2026-12-18T10:00:00Z", end_at: "2026-12-19T10:00:00Z" },
};

function generateFromForm() {
  fireEvent.click(screen.getByLabelText("Volume"));
  fireEvent.click(screen.getByRole("button", { name: "Generate invitation" }));
}

test("keeps the original form defaults and validates before creation", async () => {
  const create = vi.fn();
  render(<InvitationGenerator onGenerate={create} />);
  const generate = screen.getByRole("button", { name: "Generate invitation" });
  const limit = screen.getByLabelText("Usage limit");
  expect(limit).toHaveValue(1);
  expect(generate).toBeDisabled();
  fireEvent.click(screen.getByLabelText("Volume"));
  fireEvent.change(limit, { target: { value: "33" } });
  fireEvent.click(generate);
  expect(await screen.findByRole("alert")).toHaveTextContent("between 1 and 32");
  expect(limit).toHaveValue(33);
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

test("downloads the standalone PNG for each current invitation link", async () => {
  const firstUrl = "https://music.example/invitation#token=sample-token";
  const secondUrl = "https://music.example/invitation#token=second-token";
  const firstPng = "data:image/png;base64,Zmlyc3Q=";
  const secondPng = "data:image/png;base64,c2Vjb25k";
  const qr = vi.spyOn(QRCode, "toDataURL").mockResolvedValueOnce(firstPng).mockResolvedValueOnce(secondPng);
  try {
    const first = render(<InvitationGenerator onGenerate={async () => invitationResult} />);
    generateFromForm();
    const firstDownload = await screen.findByRole("link", { name: "Download QR code (PNG)" });
    expect(firstDownload).toHaveAttribute("download", "guestplayer-invitation.png");
    expect(firstDownload).toHaveAttribute("href", firstPng);
    expect(firstDownload).toHaveAccessibleDescription(/share it only where intended viewers can see it/i);
    expect(screen.getByAltText("Invitation link QR code")).toHaveAttribute("src", firstPng);
    expect(screen.getByLabelText("Invitation link")).toHaveValue(firstUrl);
    expect(qr).toHaveBeenNthCalledWith(1, firstUrl, expect.anything());
    first.unmount();

    render(<InvitationGenerator onGenerate={async () => ({ ...invitationResult, token: "second-token" })} />);
    generateFromForm();
    const secondDownload = await screen.findByRole("link", { name: "Download QR code (PNG)" });
    expect(secondDownload).toHaveAttribute("href", secondPng);
    expect(screen.getByAltText("Invitation link QR code")).toHaveAttribute("src", secondPng);
    expect(screen.getByLabelText("Invitation link")).toHaveValue(secondUrl);
    expect(qr).toHaveBeenNthCalledWith(2, secondUrl, expect.anything());
  } finally {
    qr.mockRestore();
  }
});

test("reports the group limit without returning sharing details", async () => {
  const create = vi.fn().mockRejectedValue(new Error("The limit of 16 invitation groups was reached."));
  render(<InvitationGenerator onGenerate={create} />);
  generateFromForm();
  expect(await screen.findByRole("alert")).toHaveTextContent("16 invitation groups");
  expect(screen.queryByLabelText("Invitation link")).not.toBeInTheDocument();
  expect(screen.queryByAltText("Invitation link QR code")).not.toBeInTheDocument();
});

test("preserves the link and token when QR rendering fails and prevents repeat creation", async () => {
  const qr = vi.spyOn(QRCode, "toDataURL").mockRejectedValue(new Error("QR unavailable"));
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
    finish(invitationResult);
    expect(await screen.findByRole("alert")).toHaveTextContent("QR code could not be rendered");
    const link = "https://music.example/invitation#token=sample-token";
    const linkInput = screen.getByLabelText<HTMLInputElement>("Invitation link");
    expect(linkInput).toHaveValue(link);
    linkInput.focus();
    expect(linkInput.selectionStart).toBe(0);
    expect(linkInput.selectionEnd).toBe(link.length);
    expect(screen.getByLabelText("Invitation token")).toHaveValue("sample-token");
    expect(screen.queryByAltText("Invitation link QR code")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Download QR code (PNG)" })).not.toBeInTheDocument();
    expect(screen.getByText(/Anyone who sees the link or QR image can use this invitation/)).toBeVisible();
    expect(qr).toHaveBeenCalledWith(link, expect.anything());
  } finally {
    qr.mockRestore();
  }
});

test("never exposes a QR render that finishes after its result was closed", async () => {
  let finishFirst!: (image: string) => void;
  const qr = vi.spyOn(QRCode, "toDataURL")
    .mockImplementationOnce(() => new Promise<string>((resolve) => { finishFirst = resolve; }))
    .mockRejectedValueOnce(new Error("QR unavailable"));
  try {
    const first = render(<InvitationGenerator onGenerate={async () => invitationResult} />);
    generateFromForm();
    expect(await screen.findByLabelText("Invitation link")).toHaveValue("https://music.example/invitation#token=sample-token");
    expect(screen.queryByRole("link", { name: "Download QR code (PNG)" })).not.toBeInTheDocument();
    first.unmount();

    render(<InvitationGenerator onGenerate={async () => ({ ...invitationResult, token: "new-token" })} />);
    generateFromForm();
    expect(await screen.findByRole("alert")).toHaveTextContent("QR code could not be rendered");
    await act(async () => finishFirst("data:image/png;base64,Zmlyc3Q="));
    expect(screen.getByLabelText("Invitation link")).toHaveValue("https://music.example/invitation#token=new-token");
    expect(screen.queryByAltText("Invitation link QR code")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Download QR code (PNG)" })).not.toBeInTheDocument();
  } finally {
    qr.mockRestore();
  }
});

test("percent-encodes special characters in the invitation URL", () => {
  expect(buildInvitationUrl("a+b/c=", "https://music.example/")).toBe(
    "https://music.example/invitation#token=a%2Bb%2Fc%3D",
  );
});
