const paths = {
  previous: "M16 4 0 16l16 12V4M32 4 16 16l16 12Z",
  next: "M0 4l16 12L0 28ZM16 4l16 12-16 12Z",
  play: "M6 1 30 16 6 31Z",
  pause: "M6 1h7v30H6ZM19 1h7v30h-7Z",
  stop: "M6 6h20v20H6Z",
  volume: "M2 11h6l9-8v26l-9-8H2Z",
  up: "M6 19 16 9l10 10-3 3-7-7-7 7Z",
  down: "M6 13 16 23l10-10-3-3-7 7-7-7Z",
  remove: "m8 5 8 8 8-8 3 3-8 8 8 8-3 3-8-8-8 8-3-3 8-8-8-8Z",
  add: "M14 5h4v9h9v4h-9v9h-4v-9H5v-4h9Z",
};

export function PlayerIcon({ name, muted }: { name: keyof typeof paths; muted?: boolean }) {
  return <svg viewBox="0 0 32 32" aria-hidden="true">
    <path d={paths[name]} />
    {name === "volume" && !muted && <path d="M21 10q6 6 0 12m4-16q9 10 0 20" fill="none" stroke="currentColor" strokeWidth="2" />}
  </svg>;
}
