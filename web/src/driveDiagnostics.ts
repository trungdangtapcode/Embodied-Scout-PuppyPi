import type { ControlTrace } from "./types";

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

/** Local monotonic durations; no phone/server wall-clock subtraction. */
export class DriveDiagnostics {
  readonly clientId = crypto.randomUUID();
  readonly started = performance.now();
  intent: {
    id: string;
    inputAt: number;
    inputToSend: number | null;
    hostReply: number | null;
    adapterReply: number | null;
    afterAckPaint: number | null;
    frameAtAck: string | null;
    motionReply: number | null;
    motionSampleUnixMs: number | null;
    motionPaint: number | null;
  } | null = null;
  paints: number[] = [];
  lastPaintId: string | null = null;
  armReply: number | null = null;
  lastPaintCapturedMs = NaN;
  lastPaintAt = 0;

  begin() {
    this.intent = {
      id: crypto.randomUUID(),
      inputAt: performance.now(),
      inputToSend: null,
      hostReply: null,
      adapterReply: null,
      afterAckPaint: null,
      frameAtAck: null,
      motionReply: null,
      motionSampleUnixMs: null,
      motionPaint: null,
    };
    return this.intent.id;
  }
  resetForArm() {
    this.intent = null;
    this.armReply = null;
  }
  sent() {
    if (this.intent && this.intent.inputToSend === null)
      this.intent.inputToSend = performance.now() - this.intent.inputAt;
  }
  status(trace: ControlTrace | null | undefined) {
    const intent = this.intent;
    if (!intent || trace?.intent_id !== intent.id) return;
    if (intent.hostReply === null) intent.hostReply = performance.now() - intent.inputAt;
    if (trace.first_adapter_ack_ms !== null && intent.adapterReply === null) {
      intent.adapterReply = performance.now() - intent.inputAt;
      intent.frameAtAck = this.lastPaintId;
    }
    if (
      trace.first_motion_threshold_ms != null &&
      trace.first_motion_sample_unix_ms != null &&
      intent.motionReply === null
    ) {
      intent.motionReply = performance.now() - intent.inputAt;
      intent.motionSampleUnixMs = trace.first_motion_sample_unix_ms;
      this.qualifyMotionPaint();
    }
  }
  painted(id: string, capturedAt?: string | null) {
    if (id === this.lastPaintId) return;
    this.lastPaintId = id;
    const now = performance.now();
    this.lastPaintCapturedMs = capturedAt ? Date.parse(capturedAt) : NaN;
    this.lastPaintAt = now;
    this.paints.push(now);
    this.trim(now);
    const intent = this.intent;
    if (
      intent?.adapterReply !== null &&
      intent?.adapterReply !== undefined &&
      intent.afterAckPaint === null &&
      id !== intent.frameAtAck
    )
      intent.afterAckPaint = now - intent.inputAt;
    this.qualifyMotionPaint();
  }
  qualifyMotionPaint() {
    const intent = this.intent;
    // Only compare capture and diagnostic receipt times on the same Gazebo
    // host clock. The reported duration still uses client monotonic time.
    if (
      intent &&
      intent.motionSampleUnixMs !== null &&
      intent.motionPaint === null &&
      this.lastPaintCapturedMs >= intent.motionSampleUnixMs &&
      this.lastPaintAt >= intent.inputAt
    )
      intent.motionPaint = this.lastPaintAt - intent.inputAt;
  }
  trim(now: number) {
    this.paints = this.paints.filter((value) => now - value <= 5000).slice(-256);
  }
  snapshot() {
    const now = performance.now();
    this.trim(now);
    const duration = this.paints.length ? (now - this.paints[0]) / 1000 : 0;
    return {
      displayFps: duration > 0 && this.paints.length > 1 ? (this.paints.length - 1) / duration : 0,
      inputToSendMs: this.intent?.inputToSend ?? null,
      inputToHostReplyMs: this.intent?.hostReply ?? null,
      inputToAdapterReplyMs: this.intent?.adapterReply ?? null,
      inputToNewPaintMs: this.intent?.afterAckPaint ?? null,
      inputToMotionReplyMs: this.intent?.motionReply ?? null,
      inputToMotionFrameMs: this.intent?.motionPaint ?? null,
      intentId: this.intent?.id ?? null,
      armReplyMs: this.armReply,
    };
  }
}
