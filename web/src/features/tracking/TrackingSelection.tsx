import { useRef, useState } from "preact/hooks";
import type { ComponentChildren } from "preact";
import { Hand } from "lucide-preact";
import { ImageViewport } from "../../shared/ImageViewport";
import { evidence } from "../../shared/api";
import { t } from "../../shared/i18n";
import { trackingMaskUrl, type TrackingPromptTool, type TrackingSession } from "./trackingTypes";

type Props = {
  session: TrackingSession;
  points: number[][];
  labels: number[];
  box: number[] | null;
  tool: TrackingPromptTool;
  enabled: boolean;
  candidate: number;
  sourceKey: string;
  maskKey: string;
  actions?: ComponentChildren;
  onSourceReady: (key: string) => void;
  onMaskReady: (key: string) => void;
  onPoints: (points: number[][], labels: number[]) => void;
  onBox: (box: number[] | null) => void;
  onError: (message: string) => void;
};

/** Frozen source only; Panzoom transforms presentation, never source prompt coordinates. */
export function TrackingSelection(props: Props) {
  const { session, points, labels, box, tool, enabled, candidate, sourceKey, maskKey } = props;
  const svg = useRef<SVGSVGElement>(null),
    start = useRef<number[] | null>(null);
  const [sourceLoaded, setSourceLoaded] = useState("");
  const [navigate, setNavigate] = useState(false);
  const [draftBox, setDraftBox] = useState<number[] | null>(null);
  const anchor = session.anchor,
    selected = session.preview?.candidates[candidate];
  const latest = useRef(props);
  latest.current = props;
  const maskId = `tracking-selection-${session.id.replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const coordinate = (event: PointerEvent) => {
    const matrix = svg.current?.getScreenCTM();
    if (!matrix) return null;
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    return p.x >= 0 && p.y >= 0 && p.x < anchor.width && p.y < anchor.height ? [p.x, p.y] : null;
  };
  const extent = (a: number[], b: number[]) => [
    Math.min(a[0], b[0]),
    Math.min(a[1], b[1]),
    Math.max(a[0], b[0]),
    Math.max(a[1], b[1]),
  ];
  const cancel = () => {
    start.current = null;
    setDraftBox(null);
  };
  const visibleBox = draftBox ?? box;
  return (
    <div class="tracking-selection">
      <ImageViewport
        identity={sourceKey}
        width={anchor.width}
        height={anchor.height}
        navigate={navigate}
        selectionEnabled={enabled && sourceLoaded === sourceKey}
        actions={
          <button
            aria-label={t("Move image")}
            aria-pressed={navigate}
            onClick={() => setNavigate(!navigate)}
          >
            <Hand size={18} />
          </button>
        }
        selection={{
          start(event) {
            start.current = coordinate(event);
          },
          move(event) {
            const p = coordinate(event);
            if (tool === "box" && start.current && p) setDraftBox(extent(start.current, p));
          },
          end(event) {
            const p = coordinate(event),
              first = start.current;
            cancel();
            if (!p || !first) return;
            if (tool === "box") {
              const value = extent(first, p);
              if (value[2] - value[0] >= 1 && value[3] - value[1] >= 1) props.onBox(value);
            } else props.onPoints([...points, p], [...labels, tool === "point" ? 1 : 0]);
          },
          cancel,
        }}
      >
        <svg
          ref={svg}
          viewBox={`0 0 ${anchor.width} ${anchor.height}`}
          role="img"
          aria-label={t("Frozen target selection image")}
        >
          <image
            key={sourceKey}
            href={evidence(anchor.image_sha)}
            width={anchor.width}
            height={anchor.height}
            onLoad={() => {
              if (latest.current.sourceKey !== sourceKey) return;
              setSourceLoaded(sourceKey);
              props.onSourceReady(sourceKey);
            }}
            onError={() => {
              if (latest.current.sourceKey === sourceKey) {
                setSourceLoaded("");
                props.onSourceReady("");
                props.onError(t("Failed to load frozen tracking source."));
              }
            }}
          />
          {selected && (
            <>
              <defs>
                <mask
                  id={maskId}
                  maskUnits="userSpaceOnUse"
                  x="0"
                  y="0"
                  width={anchor.width}
                  height={anchor.height}
                  style={{ maskType: "luminance" }}
                >
                  <image
                    key={maskKey}
                    href={trackingMaskUrl(selected.mask_sha)}
                    width={anchor.width}
                    height={anchor.height}
                    onLoad={() => {
                      if (latest.current.maskKey === maskKey) props.onMaskReady(maskKey);
                    }}
                    onError={() => {
                      if (latest.current.maskKey === maskKey) {
                        props.onMaskReady("");
                        props.onError(t("Failed to load selected tracking mask."));
                      }
                    }}
                  />
                </mask>
              </defs>
              <rect
                width={anchor.width}
                height={anchor.height}
                mask={`url(#${maskId})`}
                class="tracking-tint"
              />
            </>
          )}
          {visibleBox && (
            <rect
              x={visibleBox[0]}
              y={visibleBox[1]}
              width={Math.max(0, visibleBox[2] - visibleBox[0])}
              height={Math.max(0, visibleBox[3] - visibleBox[1])}
              class="tracking-prompt-box"
            />
          )}
          {points.map((p, i) => (
            <circle
              key={i}
              cx={p[0]}
              cy={p[1]}
              r="6"
              class={labels[i] ? "tracking-positive" : "tracking-negative"}
            />
          ))}
        </svg>
      </ImageViewport>
      <div class="tracking-selection-caption">
        <span>{t("Frozen source · points and box are operator input")}</span>
        {props.actions && <div class="tracking-selection-actions">{props.actions}</div>}
      </div>
    </div>
  );
}
