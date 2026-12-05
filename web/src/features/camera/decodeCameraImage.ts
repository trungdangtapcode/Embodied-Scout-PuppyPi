export class CameraImageDecodeError extends Error {
  constructor(readonly frameId: string) {
    super("The camera image could not be decoded.");
  }
}

/** The returned URL is owned by the caller until release. */
export async function decodeCameraImage(blob: Blob, frameId: string, signal: AbortSignal) {
  signal.throwIfAborted();
  const image = new Image();
  const url = URL.createObjectURL(blob);
  let released = false;
  const release = () => {
    if (released) return;
    released = true;
    image.removeAttribute("src");
    URL.revokeObjectURL(url);
  };
  let rejectAbort: (error: unknown) => void;
  const cancelled = new Promise<never>((_, reject) => {
    rejectAbort = reject;
  });
  const abort = () => {
    release();
    rejectAbort(signal.reason);
  };
  signal.addEventListener("abort", abort, { once: true });
  try {
    image.src = url;
    await Promise.race([image.decode(), cancelled]);
    signal.throwIfAborted();
  } catch {
    release();
    signal.throwIfAborted();
    throw new CameraImageDecodeError(frameId);
  } finally {
    signal.removeEventListener("abort", abort);
  }
  return { url, release };
}
