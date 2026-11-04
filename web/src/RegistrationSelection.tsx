import { useRef, useState } from "preact/hooks";
import { t } from "./i18n";
import { registrationBlob } from "./registrationApi";
import type { RegistrationFlow } from "./useRegistration";
export function RegistrationSelection({ flow }: { flow: RegistrationFlow }) {
  const {
    image,
    selected,
    prompt,
    tool,
    busy,
    phase,
    sourceReady,
    sourceKey,
    maskKey,
    markSourceLoaded,
    markMaskLoaded,
    setError,
    sendPrompt,
  } = flow;
  const [drag, setDrag] = useState<number[] | null>(null);
  const dragStart = useRef<number[] | null>(null);
  const coordinate = (event: PointerEvent, svg: SVGSVGElement) => {
    const matrix = svg.getScreenCTM(),
      image = flow.image;
    if (!matrix || !image) return null;
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    return p.x >= 0 && p.y >= 0 && p.x < image.width && p.y < image.height ? [p.x, p.y] : null;
  };
  return (
    <svg
      class="registration-source"
      viewBox={image ? `0 0 ${image.width} ${image.height}` : "0 0 1 1"}
      aria-label={t("Select object on frozen image")}
      role="img"
      onPointerDown={(event) => {
        if (busy || phase !== "select" || sourceReady !== sourceKey || event.button !== 0) return;
        const p = coordinate(event, event.currentTarget);
        if (!p) return;
        if (tool !== "box") {
          sendPrompt({
            ...prompt,
            points: [...prompt.points, p],
            labels: [...prompt.labels, tool === "include" ? 1 : 0],
          });
        } else {
          dragStart.current = p;
          event.currentTarget.setPointerCapture(event.pointerId);
          setDrag([...p, ...p]);
        }
      }}
      onPointerMove={(event) => {
        if (dragStart.current) {
          const p = coordinate(event, event.currentTarget);
          if (p) setDrag([...dragStart.current, ...p]);
        }
      }}
      onPointerUp={(event) => {
        const start = dragStart.current;
        dragStart.current = null;
        setDrag(null);
        if (!start) return;
        if (event.currentTarget.hasPointerCapture(event.pointerId))
          event.currentTarget.releasePointerCapture(event.pointerId);
        const end = coordinate(event, event.currentTarget);
        if (!end) {
          setError(t("Keep the selection inside the frozen image."));
          return;
        }
        const box = [
          Math.min(start[0], end[0]),
          Math.min(start[1], end[1]),
          Math.max(start[0], end[0]),
          Math.max(start[1], end[1]),
        ];
        if (box[2] > box[0] && box[3] > box[1]) sendPrompt({ ...prompt, box });
      }}
      onPointerCancel={() => {
        dragStart.current = null;
        setDrag(null);
      }}
    >
      {image && (
        <image
          key={sourceKey}
          href={registrationBlob(image.canonical_sha)}
          width={image.width}
          height={image.height}
          onLoad={() => markSourceLoaded(sourceKey)}
          onError={() => setError(t("Frozen image failed to load."))}
        />
      )}
      {image && selected && (
        <>
          <defs>
            <mask
              id="registration-mask"
              maskUnits="userSpaceOnUse"
              width={image.width}
              height={image.height}
              style={{ maskType: "luminance" }}
            >
              <image
                key={maskKey}
                href={registrationBlob(selected.mask_sha)}
                width={image.width}
                height={image.height}
                onLoad={() => markMaskLoaded(maskKey)}
                onError={() => setError(t("Model mask failed to load."))}
              />
            </mask>
          </defs>
          <rect
            width={image.width}
            height={image.height}
            mask="url(#registration-mask)"
            class="registration-mask"
          />
        </>
      )}
      {(drag || prompt.box) &&
        (() => {
          const b = drag || prompt.box!;
          return (
            <rect
              class="registration-box"
              x={Math.min(b[0], b[2])}
              y={Math.min(b[1], b[3])}
              width={Math.abs(b[2] - b[0])}
              height={Math.abs(b[3] - b[1])}
            />
          );
        })()}
      {prompt.points.map((p, i) => (
        <circle
          cx={p[0]}
          cy={p[1]}
          r={Math.max(4, (image?.width ?? 960) / 120)}
          class={prompt.labels[i] ? "registration-include" : "registration-exclude"}
        />
      ))}
    </svg>
  );
}
