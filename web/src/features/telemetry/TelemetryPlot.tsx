import { useEffect, useRef } from "preact/hooks";
import uPlot from "../../vendor/uplot/uPlot.esm.js";
import "../../vendor/uplot/uPlot.min.css";

/** Lifecycle/event glue around the unchanged upstream renderer. */
export function TelemetryPlot({
  title,
  unit,
  points,
  syncKey,
  marker,
  windowSeconds,
  range,
}: {
  title: string;
  unit: string;
  points: [number, number | null][];
  syncKey: string;
  marker: number | null;
  windowSeconds: number;
  range: [number, number] | null;
}) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<uPlot | null>(null);
  useEffect(() => {
    const node = host.current!;
    const style = getComputedStyle(node);
    const ink = style.getPropertyValue("--secondary").trim();
    const amber = style.getPropertyValue("--instrument-amber").trim();
    const grid = style.getPropertyValue("--line").trim();
    const plot = new uPlot(
      {
        width: Math.max(180, node.clientWidth),
        height: Math.max(64, node.clientHeight - 20),
        pxAlign: 1,
        scales: { x: { time: false } },
        cursor: { drag: { x: true, y: false }, sync: { key: syncKey, scales: ["x", null] } },
        series: [
          { label: "Host receipt · seconds" },
          { label: unit, stroke: amber, width: 1.5, points: { show: false }, spanGaps: false },
        ],
        axes: [
          { stroke: ink, grid: { stroke: grid }, size: 32, font: "10px Manrope" },
          { stroke: ink, grid: { stroke: grid }, size: 42, font: "10px Manrope" },
        ],
      },
      [[], []],
      node,
    );
    chart.current = plot;
    const over = plot.over!;
    const resize = new ResizeObserver(() =>
      plot.setSize({
        width: Math.max(180, node.clientWidth),
        height: Math.max(64, node.clientHeight - 20),
      }),
    );
    resize.observe(node);
    const pointer = (event: PointerEvent) => {
      if (event.pointerType !== "touch") return;
      const rect = over.getBoundingClientRect();
      plot.setCursor({ left: event.clientX - rect.left, top: event.clientY - rect.top });
    };
    over.addEventListener("pointerdown", pointer);
    over.addEventListener("pointermove", pointer);
    return () => {
      resize.disconnect();
      over.removeEventListener("pointerdown", pointer);
      over.removeEventListener("pointermove", pointer);
      plot.destroy();
      chart.current = null;
    };
  }, [syncKey, unit]);
  useEffect(() => {
    const plot = chart.current;
    if (!plot) return;
    plot.setData([points.map((p) => p[0]), points.map((p) => p[1])]);
    if (points.length && range && range[1] > range[0]) {
      plot.setScale("x", { min: range[0], max: range[1] });
    }
    if (marker != null && points.length)
      plot.setCursor({ left: plot.valToPos(marker, "x"), top: 10 });
  }, [points, marker, windowSeconds, range]);
  return (
    <section class="telemetry-plot" aria-label={title}>
      <h3>
        {title} <small>{unit}</small>
      </h3>
      <div ref={host} class="telemetry-canvas" />
    </section>
  );
}
