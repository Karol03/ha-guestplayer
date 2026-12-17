import { useEffect, useState, type FormEvent } from "react";
import QRCode from "qrcode";
import type {
  InvitationCreateRequest,
  InvitationPrivilege,
  InvitationCreateResponse,
} from "@guestplayer/shared";
import { buildInvitationUrl } from "../services/invitationUrl";

const privileges: Array<{ value: InvitationPrivilege; label: string }> = [
  { value: "playback_control", label: "Playback control" },
  { value: "track_navigation", label: "Track navigation" },
  { value: "seek", label: "Seek" },
  { value: "volume", label: "Volume" },
  { value: "search", label: "Search" },
  { value: "queue_add", label: "Add to queue" },
  { value: "queue_visibility", label: "Queue visibility" },
  { value: "queue_edit", label: "Reorder queue" },
  { value: "queue_clear", label: "Remove items and clear queue" },
];

function localInputValue(date: Date): string {
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

interface InvitationGeneratorProps {
  onGenerate: (body: InvitationCreateRequest) => Promise<InvitationCreateResponse>;
}

export function InvitationGenerator({ onGenerate }: InvitationGeneratorProps) {
  const now = new Date();
  const [startAt, setStartAt] = useState(localInputValue(now));
  const [endAt, setEndAt] = useState(localInputValue(new Date(now.getTime() + 86400000)));
  const [usageLimit, setUsageLimit] = useState("1");
  const [selected, setSelected] = useState<InvitationPrivilege[]>([]);
  const [result, setResult] = useState<InvitationCreateResponse | null>(null);
  const [qrDataUrl, setQrDataUrl] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const invitationUrl = result?.token && result.public_url ? buildInvitationUrl(result.token, result.public_url) : "";

  useEffect(() => {
    if (!invitationUrl) {
      setQrDataUrl("");
      return;
    }
    void QRCode.toDataURL(invitationUrl, { margin: 2, width: 240 })
      .then(setQrDataUrl)
      .catch(() => setError("The invitation was created, but the QR code could not be rendered."));
  }, [invitationUrl]);

  function togglePrivilege(privilege: InvitationPrivilege) {
    setSelected((current) => current.includes(privilege)
      ? current.filter((item) => item !== privilege)
      : [...current, privilege]);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setResult(null);
    const start = new Date(startAt);
    const end = new Date(endAt);
    const current = new Date();
    const currentMinute = new Date(current);
    currentMinute.setSeconds(0, 0);
    if (start < currentMinute) {
      setError("Start date must not be earlier than now.");
      return;
    }
    if (end <= start) {
      setError("End date must be after the start date.");
      return;
    }
    const maxEnd = new Date(current);
    maxEnd.setFullYear(maxEnd.getFullYear() + 1);
    if (end > maxEnd) {
      setError("End date must be no more than one year ahead.");
      return;
    }
    const limit = Number(usageLimit);
    if (!Number.isInteger(limit) || limit < 1 || limit > 16) {
      setError("Usage limit must be between 1 and 16.");
      return;
    }
    setBusy(true);
    try {
      setResult(await onGenerate({
        start_at: (start < current ? current : start).toISOString(),
        end_at: end.toISOString(),
        usage_limit: limit,
        privileges: selected,
      }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Invitation generation failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="generator" onSubmit={(event) => void submit(event)}>
      <div className="form-grid">
        <label>Start date<input type="datetime-local" value={startAt} onChange={(event) => setStartAt(event.target.value)} required /></label>
        <label>End date<input type="datetime-local" value={endAt} onChange={(event) => setEndAt(event.target.value)} required /></label>
        <label>Usage limit<input type="number" min="1" max="16" value={usageLimit} onChange={(event) => setUsageLimit(event.target.value)} required /></label>
      </div>
      <fieldset>
        <legend>Privileges</legend>
        <div className="checkbox-grid">
          {privileges.map((privilege) => (
            <label key={privilege.value}>
              <input
                type="checkbox"
                checked={selected.includes(privilege.value)}
                onChange={() => togglePrivilege(privilege.value)}
              />
              {privilege.label}
            </label>
          ))}
        </div>
      </fieldset>
      <button type="submit" disabled={busy}>{busy ? "Generating…" : "Generate invitation"}</button>
      {error && <p className="error" role="alert">{error}</p>}
      {result && (
        <div className="token-result" aria-live="polite">
          <h3>Invitation link</h3>
          {qrDataUrl && <img src={qrDataUrl} alt="Invitation link QR code" />}
          <code className="token-text">{invitationUrl}</code>
          <label>Invitation token<input className="token-value" readOnly value={result.token} onFocus={(event) => event.currentTarget.select()} /></label>
        </div>
      )}
    </form>
  );
}
