// The token goes in the URL fragment: browsers never send it to the server, so it cannot end up
// in access logs of the add-on or of a reverse proxy in front of it.
export function buildInvitationUrl(token: string, publicUrl: string): string {
  const base = publicUrl.trim().replace(/\/+$/, "");
  return `${base}/invitation#token=${encodeURIComponent(token)}`;
}
