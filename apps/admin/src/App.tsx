import { useCallback, useRef, useState } from "react";
import type { InvitationCreateRequest } from "@guestplayer/shared";
import { HealthControl, PlayerAvailability } from "./components/AdminControls";
import { AdminDialog, AdminIcon } from "./components/AdminDialog";
import { AccessConfirmation, DeviceDetails, InvitationDetails, actionLabels, type AdminAction } from "./components/AdminItemDetails";
import { InvitationGenerator } from "./components/InvitationGenerator";
import { InvitationOverview } from "./components/InvitationOverview";
import { deviceName, invitationAction } from "./components/invitationOverviewModel";
import { createInvitation, deactivateDevice, deactivateInvitation, deleteInvitation } from "./services/adminApi";
import { useAdminOverview } from "./services/useAdminOverview";

type Selection = { kind: "device" | "invitation"; id: string; action?: AdminAction };
type Notice = { text: string; error?: boolean; selection?: Selection };

export function App() {
  const { data, partial, setData, rememberCreated, removeDeletedInvitation, awaitingRefresh,
    markAwaitingRefresh, loading, error, refresh } = useAdminOverview();
  const [selection, setSelection] = useState<Selection | null>(null);
  const [pending, setPending] = useState(false);
  const [accessNotice, setAccessNotice] = useState<Notice | null>(null);
  const [creation, setCreation] = useState<"open" | "parked" | null>(null);
  const [creationNotice, setCreationNotice] = useState<Notice | null>(null);
  const inFlight = useRef(false);
  const creating = useRef(false);
  const creationParked = useRef(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const fallbackFocus = useCallback(() => heading.current, []);

  const device = selection?.kind === "device" ? data?.devices.find((item) => item.id === selection.id) : undefined;
  const invitation = selection?.kind === "invitation" ? data?.invitations.find((item) => item.id === selection.id) : undefined;
  const staleInvitation = invitation ? awaitingRefresh.has(invitation.id) : false;
  const availableAction = invitation && !staleInvitation && invitationAction(invitation);
  const action = selection?.action;
  const inlineError = accessNotice?.error && accessNotice.selection === selection ? accessNotice.text : "";

  function showCreation() {
    creationParked.current = false;
    setCreationNotice(null);
    setCreation("open");
  }

  function closeCreation() {
    creationParked.current = creating.current;
    setCreation(creating.current ? "parked" : null);
    if (creating.current) {
      setCreationNotice({ text: "Invitation creation is pending. Open New invitation to check its progress." });
    }
  }

  async function generate(body: InvitationCreateRequest) {
    if (creating.current) throw new Error("Invitation creation is already in progress.");
    creating.current = true;
    setCreationNotice(null);
    try {
      const result = await createInvitation(body);
      rememberCreated(result.invitation);
      if (creationParked.current) {
        setCreationNotice({ text: "Invitation created. Open New invitation to view sharing details." });
      }
      void refresh();
      return result;
    } catch (cause) {
      if (creationParked.current) {
        setCreationNotice({ text: "Invitation creation failed. Open New invitation to review the error.", error: true });
      }
      throw cause;
    } finally {
      creating.current = false;
    }
  }

  async function confirmAction() {
    if (!selection || !action || inFlight.current) return;
    const { id } = selection;
    inFlight.current = true;
    setPending(true);
    setAccessNotice(null);
    try {
      switch (action) {
        case "deactivate-device": await deactivateDevice(id); break;
        case "deactivate-invitation": await deactivateInvitation(id); break;
        case "delete-invitation": await deleteInvitation(id); break;
      }
      if (action === "deactivate-invitation") {
        markAwaitingRefresh(id);
      } else if (action === "delete-invitation") {
        removeDeletedInvitation(id);
      } else {
        setData((current) => current && {
          ...current, devices: current.devices.map((item) => item.id === id ? { ...item, active: false } : item),
        });
      }
      setAccessNotice({ text: action === "deactivate-device" ? "Device deactivated."
        : action === "deactivate-invitation" ? "Invitation deactivated." : "Invitation deleted." });
      setSelection((current) => current === selection ? null : current);
      void refresh();
    } catch (cause) {
      setAccessNotice({
        text: cause instanceof Error ? cause.message : "Could not save the access change.",
        error: true, selection,
      });
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  const dialogTitle = action ? `${actionLabels[action]}?`
    : selection?.kind === "device" ? "Device details" : "Invitation details";

  return (
    <div className="admin">
      <header className="admin-header">
        <span className="brand-mark"><AdminIcon name="audio" /></span>
        <div>
          <h1 ref={heading} tabIndex={-1}>GuestPlayer <span className="sr-only">Admin</span></h1>
          <p>Administration</p>
        </div>
        <HealthControl fallbackFocus={fallbackFocus} />
      </header>
      <main className="admin-main">
        {pending && !action && <p className="overview-feedback" role="status">Saving access change...</p>}
        {[accessNotice && !inlineError ? accessNotice : null, creationNotice].map((notice, index) => notice && (
          <p key={index} className={notice.error ? "overview-feedback error" : "overview-feedback"}
            role={notice.error ? "alert" : "status"}>{notice.text}</p>
        ))}
        <InvitationOverview data={data} partial={partial} awaitingRefresh={awaitingRefresh}
          loading={loading} error={error} onRetry={() => void refresh()}
          onInvitation={(id) => setSelection({ kind: "invitation", id })} onDevice={(id) => setSelection({ kind: "device", id })}>
          <button type="button" className="new-invitation" onClick={showCreation}>
            <span className="new-mark"><AdminIcon name="plus" /></span>
            New invitation
          </button>
        </InvitationOverview>
      </main>
      <PlayerAvailability />
      {creation && <AdminDialog title="New invitation" open={creation === "open"}
        fallbackFocus={fallbackFocus} onClose={closeCreation}>
        <InvitationGenerator onGenerate={generate} />
      </AdminDialog>}
      {selection && (
        <AdminDialog title={dialogTitle} fallbackFocus={fallbackFocus} onClose={() => setSelection(null)}>
          {action ? <AccessConfirmation action={action} target={device ? `${deviceName(device)} (${device.key})` : `Invitation ${selection.id}`}
              pending={pending} error={inlineError} onCancel={() => setSelection({ kind: selection.kind, id: selection.id })}
              onConfirm={() => void confirmAction()} />
            : device ? <>
              <DeviceDetails device={device} />
              {device.active && <div className="dialog-actions">
                <button type="button" className="action-button danger" disabled={pending}
                  onClick={() => setSelection({ ...selection, action: "deactivate-device" })}>Deactivate device</button>
              </div>}
            </> : invitation ? <>
              <InvitationDetails invitation={invitation} awaitingRefresh={staleInvitation} />
              {availableAction && <div className="dialog-actions">
                <button type="button" className="action-button danger" disabled={pending}
                  onClick={() => setSelection({ ...selection, action: `${availableAction}-invitation` })}>{availableAction === "delete" ? "Delete invitation" : "Deactivate invitation"}</button>
              </div>}
            </> : <p>This record is no longer available.</p>}
        </AdminDialog>
      )}
    </div>
  );
}
