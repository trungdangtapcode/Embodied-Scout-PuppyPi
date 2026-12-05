import { useEffect, useState } from "preact/hooks";
import { ApiError, api } from "../shared/api";
import { t } from "../shared/i18n";

type SessionStatus = "checking" | "paired" | "unpaired" | "unavailable";
const sessionCheckDeadlineMs = 5000;

/** Check authentication independently of a robot's camera and control state. */
export function useOperatorSession() {
  const [status, setStatus] = useState<SessionStatus>("checking");
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const deadline = setTimeout(() => controller.abort(), sessionCheckDeadlineMs);
    let active = true;
    void api<{ paired: boolean }>("/session", { signal: controller.signal, cache: "no-store" })
      .then((result) => {
        if (active)
          setStatus(
            result?.paired === true && !controller.signal.aborted ? "paired" : "unavailable",
          );
      })
      .catch((error: unknown) => {
        if (active)
          setStatus(
            !controller.signal.aborted && error instanceof ApiError && error.status === 401
              ? "unpaired"
              : "unavailable",
          );
      })
      .finally(() => clearTimeout(deadline));
    return () => {
      active = false;
      clearTimeout(deadline);
      controller.abort();
    };
  }, [revision]);

  return {
    status,
    setStatus,
    retry: () => {
      setStatus("checking");
      setRevision((value) => value + 1);
    },
  };
}

export function OperatorSessionCheck({
  checking,
  onRetry,
}: {
  checking: boolean;
  onRetry: () => void;
}) {
  if (checking) return <p role="status">{t("Connecting…")}</p>;
  return (
    <>
      <p role="alert" class="notice-inline">
        {t("Could not verify your session. Check the host connection.")}
      </p>
      <button class="button secondary wide" type="button" onClick={onRetry}>
        {t("Retry connection")}
      </button>
    </>
  );
}
