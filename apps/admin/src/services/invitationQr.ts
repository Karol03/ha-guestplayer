import QRCode from "qrcode";

export function renderInvitationQr(url: string): Promise<string> {
  return QRCode.toDataURL(url, { margin: 4, width: 240 });
}
