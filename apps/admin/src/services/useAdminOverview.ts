import { useCallback, useEffect, useRef, useState } from "react";
import type { AdminDevice, AdminInvitation } from "@guestplayer/shared";
import { getDevices, getInvitations } from "./adminApi";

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

  const refresh = useCallback(async () => {
    const request = ++revision.current;
    setLoading(true);
    setError("");
    try {
      const [invitations, devices] = await Promise.all([getInvitations(), getDevices()]);
      if (request === revision.current) {
        setData({ invitations: invitations.items, devices: devices.items });
        setCreated([]);
        setAwaitingRefresh(new Set());
      }
    } catch (cause) {
      if (request === revision.current) {
        setError(cause instanceof Error ? cause.message : "Could not load administration data.");
      }
    } finally {
      if (request === revision.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    return () => { revision.current += 1; };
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
