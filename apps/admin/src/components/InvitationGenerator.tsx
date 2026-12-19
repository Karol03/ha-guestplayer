import { useEffect, useId, useLayoutEffect, useRef, useState, type FormEvent } from "react";
import type {
  InvitationCreateRequest,
  InvitationPrivilege,
  InvitationCreateResponse,
} from "@guestplayer/shared";
import { buildInvitationUrl } from "../services/invitationUrl";
import { MAX_DEVICES_PER_INVITATION } from "../invitationLimits";
import { renderInvitationQr } from "../services/invitationQr";
import { privilegeLabels } from "./invitationOverviewModel";

const privileges = Object.keys(privilegeLabels) as InvitationPrivilege[];

function localInputValue(date: Date): string {
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

interface InvitationGeneratorProps {
  onGenerate: (body: InvitationCreateRequest) => Promise<InvitationCreateResponse>;
}

type QrResult = { url: string; image: string | null };

export function InvitationGenerator({ onGenerate }: InvitationGeneratorProps) {
  const now = new Date();
  const [startAt, setStartAt] = useState(localInputValue(now));
  const [endAt, setEndAt] = useState(localInputValue(new Date(now.getTime() + 86400000)));
  const [usageLimit, setUsageLimit] = useState("1");
  const [selected, setSelected] = useState<InvitationPrivilege[]>([]);
  const [result, setResult] = useState<InvitationCreateResponse | null>(null);
  const [qr, setQr] = useState<QrResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const resultHeading = useRef<HTMLHeadingElement>(null);
  const sharingWarningId = useId();
  const invitationUrl = result?.token && result.public_url ? buildInvitationUrl(result.token, result.public_url) : "";
  const currentQr = qr?.url === invitationUrl ? qr : null;

  useLayoutEffect(() => {
    if (result) resultHeading.current?.focus();
  }, [result]);

  useEffect(() => {
    if (!invitationUrl) return;
    let active = true;
    async function renderQr() {
      try {
        const image = await renderInvitationQr(invitationUrl);
        if (active) setQr({ url: invitationUrl, image });
      } catch {
        if (active) setQr({ url: invitationUrl, image: null });
      }
    }
    void renderQr();
    return () => { active = false; };
  }, [invitationUrl]);

  function togglePrivilege(privilege: InvitationPrivilege) {
    setSelected((current) => current.includes(privilege)
      ? current.filter((item) => item !== privilege)
      : [...current, privilege]);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || result) return;
    setError("");
    const current = new Date();
    const start = new Date(Math.max(new Date(startAt).getTime(), current.getTime()));
    const end = new Date(endAt);
    if (!Number.isFinite(start.getTime()) || !Number.isFinite(end.getTime())) {
      setError("Enter a valid start and end date.");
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
    if (!Number.isInteger(limit) || limit < 1 || limit > MAX_DEVICES_PER_INVITATION) {
      setError(`Usage limit must be between 1 and ${MAX_DEVICES_PER_INVITATION}.`);
      return;
    }
    if (selected.length === 0) {
      setError("Select at least one privilege.");
      return;
    }
    setBusy(true);
    try {
      setResult(await onGenerate({
        start_at: start.toISOString(),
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

  if (result) {
    return (
      <div className="token-result">
        <h3 ref={resultHeading} tabIndex={-1}>Invitation created</h3>
        {currentQr?.image && <>
          <img src={currentQr.image} alt="Invitation link QR code" />
          <div>
            <a className="action-button" href={currentQr.image} download="guestplayer-invitation.png"
              aria-describedby={sharingWarningId}>Download QR code (PNG)</a>
          </div>
        </>}
        {currentQr?.image === null && <p className="error" role="alert">The invitation was created, but the QR code could not be rendered.</p>}
        <p id={sharingWarningId}>
          Anyone who sees the link or QR image can use this invitation. Expiration, usage limits, and revocation still apply.
          {" "}Share it only where intended viewers can see it.
        </p>
        <label>Invitation link<input readOnly value={invitationUrl} onFocus={(event) => event.currentTarget.select()} /></label>
        <label>Invitation token<input className="token-value" readOnly value={result.token} onFocus={(event) => event.currentTarget.select()} /></label>
      </div>
    );
  }

  return (
    <form className="generator" noValidate onSubmit={(event) => void submit(event)}>
      <div className="form-grid">
        <label>Start date<input type="datetime-local" value={startAt} onChange={(event) => setStartAt(event.target.value)} required disabled={busy} /></label>
        <label>End date<input type="datetime-local" value={endAt} onChange={(event) => setEndAt(event.target.value)} required disabled={busy} /></label>
        <label>Usage limit<input type="number" min="1" max={MAX_DEVICES_PER_INVITATION} value={usageLimit} onChange={(event) => setUsageLimit(event.target.value)} required disabled={busy} /></label>
      </div>
      <fieldset disabled={busy}>
        <legend>Privileges</legend>
        <p>Select at least one privilege.</p>
        <div className="checkbox-grid">
          {privileges.map((privilege) => (
            <label key={privilege}>
              <input
                type="checkbox"
                checked={selected.includes(privilege)}
                onChange={() => togglePrivilege(privilege)}
              />
              {privilegeLabels[privilege]}
            </label>
          ))}
        </div>
      </fieldset>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="dialog-actions">
        <button className="action-button primary" type="submit" disabled={busy || selected.length === 0}>{busy ? "Generating..." : "Generate invitation"}</button>
      </div>
    </form>
  );
}
