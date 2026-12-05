export const frameSession = (id: string) => id.slice(0, Math.max(0, id.lastIndexOf(":")));

/** Conservative age using the full request interval and local monotonic time. */
export function frameAgeBound(
  hostAgeMs: number | undefined,
  requestMs: number | undefined,
  bodyReadyAt: number | undefined,
  now = performance.now(),
): number {
  if (
    hostAgeMs === undefined ||
    requestMs === undefined ||
    bodyReadyAt === undefined ||
    ![hostAgeMs, requestMs, bodyReadyAt, now].every(Number.isFinite) ||
    hostAgeMs < 0 ||
    requestMs < 0 ||
    now < bodyReadyAt
  )
    return Infinity;
  return hostAgeMs + requestMs + now - bodyReadyAt;
}

type FrameRead = {
  blob: Blob;
  capturedAt: string | null;
  frameId: string;
  order?: { session: string; sequence: number };
  release?: () => void;
};

/** Bounded HTTP reads, one replaceable pending trigger, source-ordered delivery. */
export function latestFrameReader<Frame extends FrameRead>(
  read: (id: string, signal: AbortSignal) => Promise<Frame>,
  received: (frame: Frame & { id: string }) => void,
  failed: (error: unknown) => void,
  timeoutMs: number | (() => number),
  capacity = 1,
) {
  if (![1, 2].includes(capacity)) throw new Error("Image read capacity must be 1 or 2");
  let pending: string | null = null;
  const active = new Map<string, AbortController>();
  let delivered = "";
  let deliveredOrder: { session: string; sequence: number } | null = null;
  let selectedSession: string | null = null;
  let sourceGeneration = 0;
  let closed = false;
  let replacements = 0,
    olderResponses = 0,
    duplicateResponses = 0,
    failures = 0,
    peak = 0;
  async function readOne(id: string) {
    const generation = sourceGeneration;
    const controller = new AbortController();
    active.set(id, controller);
    peak = Math.max(peak, active.size);
    const timer = setTimeout(() => controller.abort(), typeof timeoutMs === "function" ? timeoutMs() : timeoutMs);
    let frame: Frame | undefined;
    let transferred = false;
    try {
      frame = await read(id, controller.signal);
      if (closed || controller.signal.aborted) return;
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
      if (selectedSession !== null && frame.order?.session !== selectedSession) {
        olderResponses++;
        return;
      }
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
      if (frame.frameId !== delivered && !older) {
        delivered = frame.frameId;
        if (frame.order) deliveredOrder = frame.order;
        transferred = true;
        received({ ...frame, id: frame.frameId });
      }
    } catch (error) {
      if (!closed && generation === sourceGeneration) {
        failures++;
        failed(error);
      }
    } finally {
      if (!transferred) frame?.release?.();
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
    selectSession(session: string | null) {
      if (session === selectedSession) return;
      selectedSession = session;
      sourceGeneration++;
      pending = null;
      delivered = "";
      deliveredOrder = null;
      for (const controller of active.values()) controller.abort();
    },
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
