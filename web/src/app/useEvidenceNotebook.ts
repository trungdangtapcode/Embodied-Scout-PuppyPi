import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import { api } from "../shared/api";
import type { Checklist, ObjectRecord, Report } from "../shared/types";

type Notebook = {
  objects: ObjectRecord[];
  checklists: Checklist[];
  reports: Report[];
};

export function useEvidenceNotebook(onError: (message: string) => void) {
  const [notebook, setNotebook] = useState<Notebook>({
    objects: [],
    checklists: [],
    reports: [],
  });
  const mounted = useRef(false);
  const pending = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    if (!mounted.current) return;
    const request = new AbortController();
    pending.current?.abort();
    pending.current = request;
    const deadline = setTimeout(() => request.abort(), 5000);
    const options = { signal: request.signal };
    try {
      const [objects, checklists, reports] = await Promise.all([
        api<ObjectRecord[]>("/objects", options),
        api<Checklist[]>("/checklists", options),
        api<Report[]>("/reports", options),
      ]);
      if (pending.current === request)
        setNotebook({ objects, checklists, reports });
    } catch (error) {
      if (pending.current === request) throw error;
    } finally {
      clearTimeout(deadline);
      request.abort();
      if (pending.current === request) pending.current = null;
    }
  }, []);
  useEffect(() => {
    mounted.current = true;
    void refresh().catch((error) => onError(error.message));
    return () => {
      mounted.current = false;
      const request = pending.current;
      pending.current = null;
      request?.abort();
    };
  }, [refresh, onError]);
  return { ...notebook, refresh };
}
