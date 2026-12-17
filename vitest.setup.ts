import "@testing-library/jest-dom";

globalThis.fetch = vi.fn(async () => ({
  ok: true,
  json: async () => ({ items: [], revision: 0, state: { status: "stopped", track_id: null } })
})) as typeof fetch;

class TestSocket {
  onmessage: ((event: MessageEvent) => void) | null = null;
  close() {}
}

vi.stubGlobal("WebSocket", TestSocket);
