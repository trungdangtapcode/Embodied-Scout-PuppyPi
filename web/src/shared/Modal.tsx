import type { ComponentChildren } from "preact";
import { useEffect, useRef } from "preact/hooks";
import { X } from "lucide-preact";
import { t } from "./i18n";

export function Modal({
  title,
  onClose,
  children,
  className,
  canClose,
}: {
  title: string;
  onClose: () => void;
  children: ComponentChildren;
  className?: string;
  canClose?: () => boolean;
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
    <dialog
      class={className}
      ref={ref}
      onCancel={(event) => {
        if (canClose && !canClose()) event.preventDefault();
      }}
      onClose={() => {
        if (mounted.current) onClose();
      }}
      aria-label={title}
    >
      <div class="modal-head">
        <h2>{title}</h2>
        <button
          type="button"
          class="icon-button"
          onClick={() => {
            if (!canClose || canClose()) ref.current?.close();
          }}
          aria-label={t("Close")}
        >
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
