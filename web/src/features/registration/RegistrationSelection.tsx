import { Camera, RotateCcw, Undo2 } from "lucide-preact";
import { ImageViewport } from "../../shared/ImageViewport";
import { useRef, useState } from "preact/hooks";
import { t } from "../../shared/i18n";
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
  const dragStart = useRef<{ point: number[]; clientX: number; clientY: number } | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const stroke = useRef<number[][]>([]);
  const [strokePreview, setStrokePreview] = useState<number[][]>([]);
  const strokeIdentity = useRef("");
  const editIdentity = `${sourceKey}:${maskKey}:${flow.editTool}:${flow.editMode}:${flow.brushRadius}`;
  const cancel = () => {
    dragStart.current = null;
    setDrag(null);
    stroke.current = [];
    setStrokePreview([]);
  };
  const coordinate = (event: PointerEvent, svg: SVGSVGElement) => {
    const matrix = svg.getScreenCTM(),
      image = flow.image;
    if (!matrix || !image) return null;
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    return p.x >= 0 && p.y >= 0 && p.x < image.width && p.y < image.height ? [p.x, p.y] : null;
  };
  return (
    <ImageViewport
      identity={image ? `${image.id}:${image.canonical_sha}` : ""}
      width={image?.width ?? 1}
      height={image?.height ?? 1}
      navigate={flow.editingMask ? flow.editTool === "move" : tool === "move"}
      selectionEnabled={
        !busy &&
        phase === "select" &&
        sourceReady === sourceKey &&
        (flow.editingMask ? flow.canApprove && !flow.editPoints.length : flow.modelReady)
      }
      actions={
        <>
          {flow.editingMask && (
            <button
              aria-label={t("Undo mask change")}
              title={t("Undo mask change")}
              disabled={busy || !flow.undoParent}
              onClick={flow.undoMask}
            >
              <Undo2 size={18} />
            </button>
          )}
          {!flow.editingMask && (
            <button
              aria-label={t("Undo point")}
              title={t("Undo point")}
              disabled={busy || !flow.modelReady || !prompt.points.length}
              onClick={() =>
                sendPrompt({
                  ...prompt,
                  points: prompt.points.slice(0, -1),
                  labels: prompt.labels.slice(0, -1),
                })
              }
            >
              <Undo2 size={18} />
            </button>
          )}
          <button
            aria-label={t(flow.editingMask ? "Cancel edit" : "Reset selection")}
            title={t(flow.editingMask ? "Cancel edit" : "Reset selection")}
            disabled={
              busy ||
              (flow.editingMask ? !flow.editPoints.length : !prompt.points.length && !prompt.box)
            }
            onClick={flow.editingMask ? () => flow.setEditPoints([]) : flow.reset}
          >
            <RotateCcw size={18} />
          </button>
          <button
            aria-label={t("Retake frame")}
            title={t("Retake frame")}
            disabled={busy || !!flow.editPoints.length}
            onClick={() => flow.setPhase("acquire")}
          >
            <Camera size={18} />
          </button>
        </>
      }
      selection={{
        start: (event) => {
          const p = svg.current && coordinate(event, svg.current);
          if (!p) return;
          dragStart.current = { point: p, clientX: event.clientX, clientY: event.clientY };
          if (flow.editingMask) {
            stroke.current = [p];
            strokeIdentity.current = editIdentity;
            setStrokePreview([p]);
          } else if (tool === "box") setDrag([...p, ...p]);
        },
        move: (event) => {
          if (flow.editingMask && dragStart.current && svg.current && flow.editTool !== "wand") {
            const p = coordinate(event, svg.current);
            const last = stroke.current.at(-1);
            if (p && last && Math.hypot(p[0] - last[0], p[1] - last[1]) >= 1) {
              if (stroke.current.length >= 2047) {
                cancel();
                setError(t("Drawing exceeds 2,048 points. Use a shorter stroke."));
                return;
              }
              stroke.current.push(p);
              setStrokePreview([...stroke.current]);
            }
            return;
          }
          if (dragStart.current && tool === "box" && svg.current) {
            const p = coordinate(event, svg.current);
            if (p) setDrag([...dragStart.current.point, ...p]);
          }
        },
        end: (event) => {
          const start = dragStart.current;
          const vertices = stroke.current;
          const identity = strokeIdentity.current;
          cancel();
          if (!start || !svg.current) return;
          const end = coordinate(event, svg.current);
          if (!end) {
            setError(t("Keep the selection inside the frozen image."));
            return;
          }
          if (flow.editingMask) {
            if (identity !== editIdentity) return;
            if (flow.editTool === "wand") {
              if (Math.hypot(event.clientX - start.clientX, event.clientY - start.clientY) <= 6)
                flow.setEditPoints([end]);
            } else if (vertices.length) {
              const points = [...vertices, end];
              if (flow.editTool !== "lasso" || points.length >= 3) flow.setEditPoints(points);
            }
            return;
          }
          if (tool === "box") {
            const box = [
              Math.min(start.point[0], end[0]),
              Math.min(start.point[1], end[1]),
              Math.max(start.point[0], end[0]),
              Math.max(start.point[1], end[1]),
            ];
            if (box[2] > box[0] && box[3] > box[1]) sendPrompt({ ...prompt, box });
          } else if (
            tool !== "move" &&
            Math.hypot(event.clientX - start.clientX, event.clientY - start.clientY) <= 6
          ) {
            sendPrompt({
              ...prompt,
              points: [...prompt.points, end],
              labels: [...prompt.labels, tool === "include" ? 1 : 0],
            });
          }
        },
        cancel,
      }}
    >
      <svg
        ref={svg}
        class="registration-source"
        viewBox={image ? `0 0 ${image.width} ${image.height}` : "0 0 1 1"}
        aria-label={t("Select object on frozen image")}
        role="img"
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
        {!flow.editingMask &&
          (drag || prompt.box) &&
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
        {!flow.editingMask &&
          prompt.points.map((p, i) => (
            <circle
              cx={p[0]}
              cy={p[1]}
              r={Math.max(4, (image?.width ?? 960) / 120)}
              class={prompt.labels[i] ? "registration-include" : "registration-exclude"}
            />
          ))}
        {flow.editingMask &&
          (() => {
            const points = strokePreview.length ? strokePreview : flow.editPoints;
            if (!points.length) return null;
            const value = points.map((p) => p.join(",")).join(" ");
            if (flow.editTool === "wand")
              return <circle class="mask-wand-seed" cx={points[0][0]} cy={points[0][1]} r={8} />;
            if (flow.editTool === "lasso")
              return <polygon class="mask-lasso-preview" points={value} />;
            return (
              <polyline
                class={`mask-brush-preview ${flow.editTool === "erase" ? "mask-erase-preview" : ""}`}
                points={value}
                stroke-width={2 * flow.brushRadius}
              />
            );
          })()}
      </svg>
    </ImageViewport>
  );
}
