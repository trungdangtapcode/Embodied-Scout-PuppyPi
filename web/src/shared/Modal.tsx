import type { ComponentChildren } from "preact";
import { useEffect, useRef } from "preact/hooks";
import { X } from "lucide-preact";
import { t } from "./i18n";

export function Modal({ title, onClose, children, className }: {
  title: string;
  onClose: () => void;
  children: ComponentChildren;
  className?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    ref.current?.showModal();
    return () => {
      mounted.current = false;
      ref.current?.close();
    };
  }, []);
  return (
    <dialog class={className} ref={ref} onClose={() => { if (mounted.current) onClose(); }} aria-label={title}>
      <div class="modal-head">
        <h2>{title}</h2>
        <button class="icon-button" onClick={() => ref.current?.close()} aria-label={t("Close")}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
