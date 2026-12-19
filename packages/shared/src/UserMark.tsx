import type { TokenMarker } from "./contracts";
import { MARKER_COLORS, USER_MARKS } from "./userMarks";

export function UserMark({ marker }: { marker?: TokenMarker | null }) {
  if (!marker || !Number.isInteger(marker.color_id) || !Number.isInteger(marker.mark_id)) return null;
  const color = MARKER_COLORS[marker.color_id];
  const path = USER_MARKS[marker.mark_id];
  if (!color || !path) return null;

  return (
    <svg className="user-mark" aria-hidden="true" viewBox="-2 -2 64 44" width="32" height="24"
      fill="none" style={{ flexShrink: 0 }}>
      <path d={path} color={color} stroke="currentColor"
        strokeWidth={marker.mark_id >= 16 && marker.mark_id <= 18 ? 8 : 4.5}
        strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
