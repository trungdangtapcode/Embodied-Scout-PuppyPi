import { useLayoutEffect, useState } from "preact/hooks";

/** Repaint once at an absolute monotonic deadline, even between late packets. */
export function useBeforeDeadline(deadline: number) {
  const [, refresh] = useState(0);
  const available = performance.now() < deadline;
  useLayoutEffect(() => {
    if (!available || !Number.isFinite(deadline)) return;
    let timer: number | undefined;
    const check = () => {
      const left = deadline - performance.now();
      if (left > 0) timer = window.setTimeout(check, Math.ceil(left));
      else refresh((revision) => revision + 1);
    };
    check();
    return () => window.clearTimeout(timer);
  }, [available, deadline]);
  return available;
}
