import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { postFastInvitation, type DashboardInvitation } from "./dashboard/ingressClient";
import { renderInvitationQr } from "./services/invitationQr";
import "./styles/admin.css";

const root = document.getElementById("root")!;
const popup = root.hasAttribute("data-popup");
const pageUrl = new URL(location.href);
const endpoint = new URL(popup ? "../../../api/v1/admin/invitations/fast" : "../../api/v1/admin/invitations/fast", pageUrl);

function consumeOpen(): boolean {
  if (popup) {
    const marker = "data-guestplayer-qr-opened";
    const frame = window.frameElement;
    if (history.state?.guestPlayerQrOpened || frame?.hasAttribute(marker)) return false;
    // The iframe card can reassign src after reconnecting, not just reload the current entry.
    frame?.setAttribute(marker, "");
    history.replaceState({ ...history.state, guestPlayerQrOpened: true }, "");
    return true;
  }
  if (pageUrl.searchParams.get("generate") !== "1") return false;
  pageUrl.searchParams.delete("generate");
  history.replaceState(history.state, "", pageUrl);
  return true;
}

const generateOnOpen = consumeOpen();
const reopenMessage = "Reopen the popup to generate a new invitation.";

function InvitationPage() {
  const active = useRef<AbortController | null>(null);
  const [result, setResult] = useState<DashboardInvitation | null>(null);
  const [image, setImage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(generateOnOpen);

  const generate = useCallback(async () => {
    if (active.current) return;
    const request = active.current = new AbortController();
    const { signal } = request;
    setResult(null);
    setImage("");
    setError("");
    setBusy(true);
    try {
      const context = await fetch(`${endpoint.href}/context`, {
        mode: "same-origin", credentials: "same-origin", redirect: "error", cache: "no-store", signal,
      });
      if (!context.ok) throw new Error("Open this page through GuestPlayer Ingress as an authorized Home Assistant user.");
      const data = await context.json() as { user_id?: unknown };
      if (typeof data.user_id !== "string" || !data.user_id) {
        throw new Error("Could not verify the Home Assistant user.");
      }
      signal.throwIfAborted();
      const invitation = await postFastInvitation(endpoint, data.user_id, signal);
      signal.throwIfAborted();
      setResult(invitation);
      try {
        const qr = await renderInvitationQr(invitation.url);
        if (!signal.aborted) setImage(qr);
      } catch {
        if (!signal.aborted) setError("Could not render the QR code. You can still copy the invitation link.");
      }
    } catch (cause) {
      if (!signal.aborted) setError(cause instanceof Error ? cause.message : "Could not generate an invitation.");
    } finally {
      if (active.current === request) {
        active.current = null;
        setBusy(false);
      }
    }
  }, []);

  useEffect(() => {
    function clear() {
      active.current?.abort();
      active.current = null;
      setBusy(false);
      setResult(null);
      setImage("");
      setError("");
    }
    if (generateOnOpen) void generate();
    window.addEventListener("pagehide", clear);
    return () => {
      active.current?.abort();
      window.removeEventListener("pagehide", clear);
    };
  }, [generate]);

  return <main className={`admin admin-main${popup ? " qr-popup" : ""}`}>
    <div className="token-result">
      {!popup && <button className="action-button primary" type="button" disabled={busy} onClick={() => void generate()}>
        Generate guest invitation
      </button>}
      {busy && <p role="status">Generating guest invitation...</p>}
      {popup && !busy && !result && !error && <p role="status">{reopenMessage}</p>}
      {image && <img src={image} alt="Guest invitation QR code" onError={() => {
        setImage("");
        setError("Could not render the QR code. You can still copy the invitation link.");
      }} />}
      {error && <p className="error" role="alert">{error}</p>}
      {result && <>
        <label><span className={popup ? "sr-only" : undefined}>Invitation link</span>
          <input readOnly value={result.url} onFocus={(event) => event.currentTarget.select()} />
        </label>
        {!popup && <>
          <p>Expires: <time dateTime={result.expiresAt}>{new Date(result.expiresAt).toLocaleString()}</time></p>
          <p>Share this invitation only where intended viewers can see it.</p>
        </>}
      </>}
    </div>
  </main>;
}

createRoot(root).render(<InvitationPage />);
