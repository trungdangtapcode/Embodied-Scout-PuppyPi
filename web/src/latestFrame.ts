/** Bounded HTTP reads, one replaceable pending trigger, source-ordered delivery. */
export function latestFrameReader(
  read: (
    id: string,
    signal: AbortSignal,
  ) => Promise<{
    blob: Blob;
    capturedAt: string | null;
    frameId: string;
    order?: { session: string; sequence: number };
    transferMs?: number;
    hostAgeAtResponseMs?: number;
    bodyReadyAt?: number;
  }>,
  received: (frame: {
    id: string;
    blob: Blob;
    capturedAt: string | null;
    transferMs?: number;
    hostAgeAtResponseMs?: number;
    bodyReadyAt?: number;
  }) => void,
  failed: (error: unknown) => void,
  timeoutMs: number | (() => number),
  capacity = 1,
) {
  if (![1, 2].includes(capacity)) throw new Error("Image read capacity must be 1 or 2");
  let pending: string | null = null;
  const active = new Map<string, AbortController>();
  let delivered = "";
  let deliveredOrder: { session: string; sequence: number } | null = null;
  let closed = false;
  let replacements = 0,
    olderResponses = 0,
    duplicateResponses = 0,
    failures = 0,
    peak = 0;
  async function readOne(id: string) {
    const controller = new AbortController();
    active.set(id, controller);
    peak = Math.max(peak, active.size);
    const timer = setTimeout(() => controller.abort(), typeof timeoutMs === "function" ? timeoutMs() : timeoutMs);
    try {
      const frame = await read(id, controller.signal);
      const captured = frame.capturedAt === null ? null : Date.parse(frame.capturedAt);
      if (captured !== null && !Number.isFinite(captured))
        throw new Error("Invalid camera timestamp");
      if (
        capacity === 2 &&
        (!frame.order ||
          !Number.isSafeInteger(frame.order.sequence) ||
          frame.order.sequence < 0 ||
          !frame.order.session)
      )
        throw new Error("Missing verified source frame order");
      if (frame.order && deliveredOrder && frame.order.session !== deliveredOrder.session)
        throw new Error("Camera session changed; reconnect before controlling");
      const older = !!(
        frame.order &&
        deliveredOrder &&
        frame.order.sequence <= deliveredOrder.sequence
      );
      if (frame.frameId === delivered) duplicateResponses++;
      else if (older) olderResponses++;
      // Frame timestamps can be conservative clock estimates. Source session /
      // sequence orders actual frames even when those estimates vary with RTT.
      if (!closed && !controller.signal.aborted && frame.frameId !== delivered && !older) {
        delivered = frame.frameId;
        if (frame.order) deliveredOrder = frame.order;
        received({ ...frame, id: frame.frameId });
      }
    } catch (error) {
      if (!closed) {
        failures++;
        failed(error);
      }
    } finally {
      clearTimeout(timer);
      active.delete(id);
      pump();
    }
  }
  function pump() {
    if (closed || active.size >= capacity || pending === null) return;
    const id = pending;
    pending = null;
    if (!active.has(id) && id !== delivered) void readOne(id);
  }
  return {
    offer(id: string) {
      if (closed || active.has(id) || id === delivered) return;
      if (pending !== null && pending !== id) replacements++;
      pending = id;
      pump();
    },
    metrics() {
      return {
        inFlight: active.size,
        capacity,
        pending: pending === null ? 0 : 1,
        replacements,
        olderResponses,
        duplicateResponses,
        failures,
        peak,
      };
    },
    close() {
      closed = true;
      pending = null;
      for (const controller of active.values()) controller.abort();
    },
  };
}
