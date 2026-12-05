import { useEffect, useRef, useState } from "preact/hooks";
import type { ComponentChildren } from "preact";
import Panzoom, { type PanzoomObject } from "@panzoom/panzoom";
import { Maximize, Minus, Plus } from "lucide-preact";
import { t } from "./i18n";

type SelectionEvents = {
  start: (event: PointerEvent) => void;
  move: (event: PointerEvent) => void;
  end: (event: PointerEvent) => void;
  cancel: () => void;
};

/** Presentation transforms only: frozen pixels and model prompts stay unchanged. */
export function ImageViewport({
  identity,
  width,
  height,
  navigate,
  selectionEnabled,
  selection,
  actions,
  children,
}: {
  identity: string;
  width: number;
  height: number;
  navigate: boolean;
  selectionEnabled: boolean;
  selection: SelectionEvents;
  actions: ComponentChildren;
  children: ComponentChildren;
}) {
  const viewport = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const panzoom = useRef<PanzoomObject | null>(null);
  const pointers = useRef(new Map<number, PointerEvent>());
  const gesture = useRef<"select" | "navigate" | null>(null);
  const current = useRef({ navigate, selectionEnabled, selection });
  current.current = { navigate, selectionEnabled, selection };
  const [fit, setFit] = useState({ width: 0, height: 0 });
  const [scale, setScale] = useState(1);
  const geometry = useRef({ width: 0, height: 0, landscape: false });
  const sized = fit.width > 0 && fit.height > 0;
  const cancel = () => {
    current.current.selection.cancel();
    const active = [...pointers.current];
    pointers.current.clear();
    gesture.current = null;
    for (const [id, event] of active) {
      panzoom.current?.handleUp(event);
      if (viewport.current?.hasPointerCapture(id)) viewport.current.releasePointerCapture(id);
    }
    panzoom.current?.setOptions({ disablePan: false });
  };
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      const ratio = Math.min(entry.contentRect.width / width, entry.contentRect.height / height);
      setFit({ width: width * ratio, height: height * ratio });
    });
    observer.observe(viewport.current!);
    return () => observer.disconnect();
  }, [width, height]);
  useEffect(() => {
    if (!sized) return;
    const element = content.current!;
    // The tight, fitted parent preserves whole-image fit at 1x. The outer
    // viewport clips zoomed pixels; original Panzoom owns focal zoom/containment.
    const instance = Panzoom(element, {
      noBind: true,
      minScale: 1,
      maxScale: 8,
      contain: "outside",
      overflow: "visible",
      panOnlyWhenZoomed: true,
      pinchAndPan: true,
      animate: false,
      handleStartEvent: (event) => event.preventDefault(),
    });
    panzoom.current = instance;
    geometry.current = { ...fit, landscape: matchMedia("(orientation: landscape)").matches };
    const changed = () => setScale(instance.getScale());
    element.addEventListener("panzoomchange", changed);
    const wheel = (event: WheelEvent) => {
      cancel();
      instance.zoomWithWheel(event);
    };
    viewport.current!.addEventListener("wheel", wheel, { passive: false });
    const host = viewport.current!;
    setScale(1);
    return () => {
      cancel();
      host.removeEventListener("wheel", wheel);
      element.removeEventListener("panzoomchange", changed);
      instance.destroy();
      instance.resetStyle();
      panzoom.current = null;
    };
  }, [identity, sized]);
  useEffect(() => {
    const instance = panzoom.current;
    if (!instance || !sized) return;
    const old = geometry.current;
    const landscape = matchMedia("(orientation: landscape)").matches;
    cancel();
    if (landscape !== old.landscape) instance.reset({ animate: false });
    else if (old.width && old.height) {
      // Keep the viewed source region when status/candidate UI changes size.
      const position = instance.getPan();
      instance.pan((position.x * fit.width) / old.width, (position.y * fit.height) / old.height, {
        force: true,
        animate: false,
      });
    }
    geometry.current = { ...fit, landscape };
  }, [fit.width, fit.height]);
  useEffect(() => {
    cancel();
  }, [navigate, selectionEnabled]);
  useEffect(() => {
    const visibility = () => {
      if (document.hidden) cancel();
    };
    window.addEventListener("blur", cancel);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      window.removeEventListener("blur", cancel);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, []);
  const fitImage = () => {
    cancel();
    panzoom.current?.reset({ animate: false });
  };
  const zoom = (direction: number) => {
    cancel();
    if (direction > 0) panzoom.current?.zoomIn({ animate: false });
    else panzoom.current?.zoomOut({ animate: false });
  };
  return (
    <>
      <div class="registration-canvas-tools">
        <div class="registration-adjust">{actions}</div>
        <div class="image-zoom-tools" aria-label={t("Image view controls")}>
          <button
            aria-label={t("Zoom out")}
            title={t("Zoom out")}
            disabled={scale <= 1.001}
            onClick={() => zoom(-1)}
          >
            <Minus size={18} />
          </button>
          <output aria-label={t("Image zoom")} title={t("Magnification relative to fitted image")}>
            {scale.toFixed(1)}×
          </output>
          <button
            aria-label={t("Zoom in")}
            title={t("Zoom in")}
            disabled={scale >= 7.999}
            onClick={() => zoom(1)}
          >
            <Plus size={18} />
          </button>
          <button aria-label={t("Fit image")} title={t("Fit image")} onClick={fitImage}>
            <Maximize size={18} />
          </button>
        </div>
      </div>
      <div
        ref={viewport}
        data-fit-width={fit.width}
        data-fit-height={fit.height}
        data-source-width={width}
        data-source-height={height}
        class={`image-viewport ${navigate ? "image-navigation" : "image-selection"}`}
        aria-label={t("Frozen image viewport")}
        onPointerDown={(event) => {
          if (event.button !== 0 || !panzoom.current) return;
          event.preventDefault();
          pointers.current.set(event.pointerId, event);
          event.currentTarget.setPointerCapture(event.pointerId);
          if (pointers.current.size > 1) {
            current.current.selection.cancel();
            gesture.current = "navigate";
          } else {
            gesture.current = navigate ? "navigate" : selectionEnabled ? "select" : null;
            if (gesture.current === "select") current.current.selection.start(event);
          }
          panzoom.current.setOptions({ disablePan: gesture.current !== "navigate" });
          panzoom.current.handleDown(event);
        }}
        onPointerMove={(event) => {
          if (!pointers.current.has(event.pointerId)) return;
          pointers.current.set(event.pointerId, event);
          panzoom.current?.handleMove(event);
          if (gesture.current === "select") current.current.selection.move(event);
        }}
        onPointerUp={(event) => {
          if (!pointers.current.has(event.pointerId)) return;
          if (
            gesture.current === "select" &&
            pointers.current.size === 1 &&
            current.current.selectionEnabled
          )
            current.current.selection.end(event);
          panzoom.current?.handleUp(event);
          pointers.current.delete(event.pointerId);
          if (event.currentTarget.hasPointerCapture(event.pointerId))
            event.currentTarget.releasePointerCapture(event.pointerId);
          // After a pinch, the remaining finger keeps navigating until released.
          if (!pointers.current.size) {
            gesture.current = null;
            panzoom.current?.setOptions({ disablePan: false });
          } else if (gesture.current === "navigate") {
            for (const pointer of pointers.current.values()) panzoom.current?.handleDown(pointer);
          }
        }}
        onPointerCancel={cancel}
        onLostPointerCapture={(event) => {
          if (pointers.current.has(event.pointerId)) cancel();
        }}
        onDblClick={(event) => {
          if (!navigate) return;
          cancel();
          if ((panzoom.current?.getScale() ?? 1) > 1) fitImage();
          else panzoom.current?.zoomToPoint(3, event, { animate: false });
        }}
      >
        <div
          class="image-pan-bounds"
          style={{ width: `${fit.width}px`, height: `${fit.height}px` }}
        >
          <div class="image-pan-content" ref={content}>
            {children}
          </div>
        </div>
      </div>
    </>
  );
}
