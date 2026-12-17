interface Handlers {
  onMessage: (value: { type?: string } & Record<string, unknown>) => void;
  onOpen: () => void;
  onClose: (code: number) => void;
}

const MAX_DELAY_MS = 15000;

// Reconnects with exponential backoff until closed or the server rejects the session (4401).
export function connectPlayback(handlers: Handlers): { close: () => void } {
  let socket: WebSocket | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let delay = 1000;
  let stopped = false;
  const open = () => {
    socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/v1/playback/ws`);
    socket.onopen = () => {
      delay = 1000;
      socket?.send(JSON.stringify({ type: "subscribe" }));
      handlers.onOpen();
    };
    socket.onmessage = event => handlers.onMessage(JSON.parse(event.data));
    socket.onclose = event => {
      handlers.onClose(event.code);
      if (stopped || event.code === 4401) return;
      timer = setTimeout(open, delay);
      delay = Math.min(delay * 2, MAX_DELAY_MS);
    };
  };
  open();
  return { close: () => { stopped = true; clearTimeout(timer); socket?.close(); } };
}
