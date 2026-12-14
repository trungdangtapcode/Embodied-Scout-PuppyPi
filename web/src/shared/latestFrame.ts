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

export type FrameOrder = { session: string; sequence: number };
type FrameRead = {
  blob: Blob;
  capturedAt: string | null;
  frameId: string;
  order?: FrameOrder;
  release?: () => void;
};

/** Bounded HTTP reads, one replaceable pending trigger, source-ordered delivery. */
export function latestFrameReader<Frame extends FrameRead>(
  read: (id: string, signal: AbortSignal, identify: (order: FrameOrder) => void) => Promise<Frame | null>,
  received: (frame: Frame & { id: string }) => void,
  failed: (error: unknown) => void,
  timeoutMs: number | (() => number),
  capacity = 1,
) {
  if (![1, 2].includes(capacity)) throw new Error("Image read capacity must be 1 or 2");
  let pending: string | null = null;
  type Transfer = { controller: AbortController; order?: FrameOrder; superseded: boolean };
  const active = new Map<string | symbol, Transfer>();
  let delivered = "";
  let deliveredOrder: FrameOrder | null = null;
  let selectedSession: string | null = null;
  let sourceGeneration = 0;
  let closed = false;
  let replacements = 0,
    supersededReads = 0,
    olderResponses = 0,
    duplicateResponses = 0,
    failures = 0,
    peak = 0;
  function retireOlder(transfer: Transfer) {
    // Only a decoded response proves this in-flight body is unusable.
    // Neither a notification nor a newer header establishes that.
    const order = transfer.order;
    if (!order || !deliveredOrder || transfer.controller.signal.aborted ||
        order.session !== deliveredOrder.session || order.sequence >= deliveredOrder.sequence) return;
    transfer.superseded = true;
    supersededReads++;
    transfer.controller.abort();
  }
  async function readOne(id: string) {
    const generation = sourceGeneration;
    const controller = new AbortController();
    // Two delayed polls must not share a lock. Only real notifications
    // have a stable identity. Both responses still require source ordering.
    const requestKey = id || Symbol();
    const transfer: Transfer = { controller, superseded: false };
    active.set(requestKey, transfer);
    peak = Math.max(peak, active.size);
    const timer = setTimeout(() => controller.abort(), typeof timeoutMs === "function" ? timeoutMs() : timeoutMs);
    let frame: Frame | null = null;
    let transferred = false;
    try {
      frame = await read(id, controller.signal, (order) => {
        if (capacity !== 2 || !order.session || !Number.isSafeInteger(order.sequence) ||
            order.sequence < 0 || active.get(requestKey) !== transfer) return;
        transfer.order = order;
        retireOlder(transfer);
      });
      if (closed || controller.signal.aborted || !frame) return;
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
        for (const other of active.values()) if (other !== transfer) retireOlder(other);
      }
    } catch (error) {
      if (!closed && generation === sourceGeneration && !transfer.superseded) {
        failures++;
        failed(error);
      }
    } finally {
      if (!transferred) frame?.release?.();
      clearTimeout(timer);
      active.delete(requestKey);
      pump();
    }
  }
  function pump() {
    if (closed || active.size >= capacity || pending === null) return;
    const id = pending;
    pending = null;
    if (!id || (!active.has(id) && id !== delivered)) void readOne(id);
  }
  return {
    selectSession(session: string | null) {
      if (session === selectedSession) return;
      selectedSession = session;
      sourceGeneration++;
      pending = null;
      delivered = "";
      deliveredOrder = null;
      for (const { controller } of active.values()) controller.abort();
    },
    offer(id: string) {
      if (closed || active.has(id) || id === delivered) return;
      if (pending !== null && pending !== id) replacements++;
      pending = id;
      pump();
    },
    pollLatest() {
      // A missed poll can fill the one empty pending slot. A real
      // notification wins, including one arriving before a read finishes.
      if (closed || pending !== null) return;
      pending = "";
      pump();
    },
    metrics() {
      return {
        inFlight: active.size,
        capacity,
        pending: pending === null ? 0 : 1,
        replacements,
        supersededReads,
        olderResponses,
        duplicateResponses,
        failures,
        peak,
      };
    },
    close() {
      closed = true;
      pending = null;
      for (const { controller } of active.values()) controller.abort();
    },
  };
}
