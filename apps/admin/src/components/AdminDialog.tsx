import { useId, useLayoutEffect, useRef, type ReactNode } from "react";

export function AdminDialog({ title, children, onClose, fallbackFocus, open = true }: {
  title: string;
  children: ReactNode;
  onClose: () => void;
  fallbackFocus: () => HTMLElement | null;
  open?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const previousTitle = useRef(title);
  const titleId = useId();

  useLayoutEffect(() => {
    if (!open) return;
    const dialog = ref.current!;
    const opener = document.activeElement;
    dialog.showModal();
    closeRef.current?.focus();
    return () => {
      dialog.close();
      queueMicrotask(() => {
        if (document.querySelector("dialog[open]")) return;
        if (opener instanceof HTMLElement && opener.isConnected && opener !== document.body && !opener.matches(":disabled")) {
          opener.focus();
        } else {
          fallbackFocus()?.focus();
        }
      });
    };
  }, [fallbackFocus, open]);

  useLayoutEffect(() => {
    if (previousTitle.current !== title) titleRef.current?.focus();
    previousTitle.current = title;
  }, [title]);

  return (
    <dialog
      className="admin-dialog"
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <header className="dialog-heading">
        <h2 id={titleId} ref={titleRef} tabIndex={-1}>{title}</h2>
        <button type="button" className="icon-button" aria-label="Close dialog" ref={closeRef} onClick={onClose}>
          <AdminIcon name="close" />
        </button>
      </header>
      <div className="dialog-body">{children}</div>
    </dialog>
  );
}

const icons = {
  close: "M18 6 6 18M6 6l12 12",
  audio: "M2 10v4m4-8v12m4-15v18m4-15v12m4-8v4m4-6v8",
  activity: "M2 12h5l3-8 4 16 3-8h5",
  device: "M8 3h8a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm4 14h.01",
  computer: "M4 5h16v11H4zM2 19h20",
  tablet: "M6 3h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm6 14h.01",
  shield: "M12 22s7-3 7-10V5l-7-3-7 3v7c0 7 7 10 7 10z",
  ban: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0zM5 5l14 14",
  trash: "M3 6h18M9 6V3h6v3m4 0-1 15H6L5 6m5 4v7m4-7v7",
  plus: "M12 5v14M5 12h14",
  headphones: "M3 14v-2a9 9 0 0 1 18 0v2M3 14h4v6H5a2 2 0 0 1-2-2zm18 0h-4v6h2a2 2 0 0 0 2-2z",
};

export function AdminIcon({ name }: { name: keyof typeof icons }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d={icons[name]} />
    </svg>
  );
}
