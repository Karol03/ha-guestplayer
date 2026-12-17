import { useLayoutEffect, useRef } from "react";
import type { ReactNode } from "react";

const VISIBLE_ROWS = 8;

export function SongList({ children, label }: { children: ReactNode[]; label?: string }) {
  const ref = useRef<HTMLOListElement>(null);
  const scrollable = children.length > VISIBLE_ROWS;

  useLayoutEffect(() => {
    const list = ref.current;
    if (!list || !scrollable) return;

    const rows = Array.from(list.children).slice(0, VISIBLE_ROWS);
    const measure = () => {
      const height = rows.reduce((total, row) => total + row.getBoundingClientRect().height, 0);
      if (height > 0) list.style.setProperty("--list-height", `${height}px`);
    };
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    rows.forEach(row => observer.observe(row));
    return () => observer.disconnect();
  }, [children, scrollable]);

  return <ol ref={ref} aria-label={label} className={scrollable ? "songs scrollable" : "songs"}>{children}</ol>;
}
