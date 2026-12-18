import { useCallback, useEffect, useRef, useState } from "react";
import type { AdminDevice, AdminInvitation } from "@guestplayer/shared";
import { getDevices, getInvitations } from "./adminApi";

const REFRESH_INTERVAL_MS = 5_000;

export interface AdminOverview {
  invitations: AdminInvitation[];
  devices: AdminDevice[];
}

export function useAdminOverview() {
  const [snapshot, setData] = useState<AdminOverview | null>(null);
  const [created, setCreated] = useState<AdminInvitation[]>([]);
  const [awaitingRefresh, setAwaitingRefresh] = useState<ReadonlySet<string>>(() => new Set());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const revision = useRef(0);
  const pendingReads = useRef(0);

  const refresh = useCallback(async (background = false) => {
    if (background && pendingReads.current > 0) return;
    const request = ++revision.current;
    pendingReads.current += 1;
    if (!background) {
      setLoading(true);
      setError("");
    }
    const reads = [getInvitations(), getDevices()] as const;
    // Report failures promptly, but don't start another poll while either read is still pending.
    void Promise.allSettled(reads).then(() => { pendingReads.current -= 1; });
    try {
      const [invitations, devices] = await Promise.all(reads);
      if (request === revision.current) {
        setData({ invitations: invitations.items, devices: devices.items });
        setCreated([]);
        setAwaitingRefresh(new Set());
        setError("");
      }
    } catch (cause) {
      if (!background && request === revision.current) {
        setError(cause instanceof Error ? cause.message : "Could not load administration data.");
      }
    } finally {
      if (!background && request === revision.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    let timer: number | undefined;
    function syncPolling() {
      window.clearInterval(timer);
      if (document.visibilityState === "visible") {
        timer = window.setInterval(() => void refresh(true), REFRESH_INTERVAL_MS);
      }
    }
    function onVisibilityChange() {
      syncPolling();
      if (document.visibilityState === "visible") void refresh(true);
    }

    void refresh();
    syncPolling();
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      revision.current += 1;
    };
  }, [refresh]);

  function rememberCreated(invitation: AdminInvitation) {
    setCreated((current) => [invitation, ...current]);
  }

  function removeDeletedInvitation(id: string) {
    setCreated((current) => current.filter((invitation) => invitation.id !== id));
    setData((current) => current && {
      invitations: current.invitations.filter((invitation) => invitation.id !== id),
      devices: current.devices.filter((device) => device.invitation_id !== id),
    });
  }

  function markAwaitingRefresh(id: string) {
    setAwaitingRefresh((current) => new Set(current).add(id));
  }

  // Only an authoritative read can establish the full list and resolve deactivation.
  const data = created.length ? {
    invitations: [...created, ...(snapshot?.invitations ?? []).filter(({ id }) => !created.some((item) => item.id === id))],
    devices: snapshot?.devices ?? [],
  } : snapshot;
  return {
    data, partial: snapshot === null && created.length > 0, setData,
    rememberCreated, removeDeletedInvitation, awaitingRefresh, markAwaitingRefresh, loading, error, refresh,
  };
}
