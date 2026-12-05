import { v4 as randomUUID } from "uuid";
import { useEffect, useRef, useState } from "preact/hooks";
import { t } from "../../shared/i18n";
import {
  registrationApi as api,
  registrationPost as post,
  emptyPrompt,
  type Draft,
  type Prompt,
  type Overview,
  type AppendTarget,
  type ParentMask,
  type MaskOperation,
} from "./registrationApi";
import type { Robot } from "../drive/useRobot";
import type { Snapshot } from "../replay/recordings";
export type RegistrationProps = {
  robot: Robot;
  capture?: Snapshot | null;
  target?: AppendTarget | null;
  onClose: () => void;
  onSaved: () => Promise<void>;
};
export function useRegistration({ robot, capture, target, onClose, onSaved }: RegistrationProps) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const current = useRef<Draft | null>(null);
  const modelReady = !!overview?.enabled && !!overview.worker?.alive;
  const [phase, setPhase] = useState<"acquire" | "select" | "crop" | "review" | "saved">("acquire");
  const [prompt, setPrompt] = useState<Prompt>(emptyPrompt);
  const [tool, setTool] = useState<"box" | "include" | "exclude" | "move">("box");
  const [candidate, setCandidate] = useState(0);
  const [editingMask, setEditingMaskState] = useState(false);
  const [editTool, setEditToolState] = useState<"lasso" | "brush" | "erase" | "wand" | "move">(
    "lasso",
  );
  const [editMode, setEditModeState] = useState<"add" | "subtract" | "replace">("replace");
  const [editGeometry, setEditGeometry] = useState<{ key: string; points: number[][] }>({
    key: "",
    points: [],
  });
  const clearGeometry = () => setEditGeometry({ key: "", points: [] });
  const setEditingMask = (value: boolean) => {
    clearGeometry();
    setEditingMaskState(value);
  };
  const setEditTool = (value: typeof editTool) => {
    clearGeometry();
    setEditToolState(value);
  };
  const setEditMode = (value: typeof editMode) => {
    clearGeometry();
    setEditModeState(value);
  };
  const [brushRadius, setBrushRadius] = useState(12);
  const [wandTolerance, setWandTolerance] = useState(24);
  const [refining, setRefining] = useState(false);
  const refinementParent = useRef<ParentMask | null>(null);
  const [name, setName] = useState(target?.name ?? "");
  const [sameObject, setSameObject] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [sourceReady, setSourceReady] = useState("");
  const [maskReady, setMaskReady] = useState("");
  const [cropReady, setCropReady] = useState("");
  const [selectionGeneration, setSelectionGeneration] = useState(0);
  const [cropGeneration, setCropGeneration] = useState(0);
  const expectedSource = useRef("");
  const expectedMask = useRef("");
  const expectedCrop = useRef("");
  const mutation = useRef(0);
  const pending = useRef(false);
  const closed = useRef(false);
  const commitKey = useRef(randomUUID());
  const requestKey = useRef(randomUUID());
  const acceptDraft = (value: Draft) => {
    const previous = current.current?.job;
    if (
      value.job?.status === "ready" &&
      value.job.result &&
      (previous?.id !== value.job.id || previous.status !== "ready")
    ) {
      const scores = value.job.result.candidates.map(
        (c) => c.model_mask_quality_score ?? -Infinity,
      );
      setCandidate(
        value.job.request?.preferred_candidate ??
          scores.reduce((best, score, index) => (score > scores[best] ? index : best), 0),
      );
      setMaskReady("");
    }
    current.current = value;
    setDraft(value);
  };
  const run = async (work: () => Promise<void>) => {
    if (pending.current || closed.current) return;
    pending.current = true;
    mutation.current++;
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      if (!closed.current) setError((e as Error).message);
    } finally {
      pending.current = false;
      if (!closed.current) setBusy(false);
    }
  };
  const waitStopped = async () => {
    robot.disarm();
    const until = performance.now() + 2500;
    let requested = false;
    while (!closed.current && performance.now() < until) {
      const state = await api<{ control: { armed: boolean; stop_acknowledged: boolean } }>(
        "/state",
      );
      if (closed.current) return;
      if (!state.control.armed) {
        if (!requested) {
          await post("/stop?stationary_only=true");
          requested = true;
        } else if (state.control.stop_acknowledged) {
          return;
        }
      }
      await new Promise((resolve) => setTimeout(resolve, 80));
    }
    if (!closed.current)
      throw new Error(t("Stop acknowledgement unavailable. Registration remains locked."));
  };
  const freeze = async (savedCapture?: Snapshot) => {
    const active = current.current;
    if (!active) return;
    const frameId = robot.displayed.current;
    const value = await post<Draft>(`/enrollments/${active.id}/captures`, {
      revision: active.revision,
      ...(savedCapture ? { capture_id: savedCapture.id } : { frame_id: frameId }),
    });
    acceptDraft(value);
    setPrompt(emptyPrompt());
    setRefining(false);
    refinementParent.current = null;
    setEditingMask(false);
    setCandidate(0);
    setPhase("select");
  };
  useEffect(() => {
    void run(async () => {
      const state = await api<Overview>("/enrollments");
      if (closed.current) return;
      setOverview(state);
      if (!state.enabled) return;
      await waitStopped();
      if (closed.current) return;
      const existing = state.drafts.find((d) => ["editing", "paused"].includes(d.status));
      const value = existing
        ? await post<Draft>(`/enrollments/${existing.id}/resume`)
        : await post<Draft>("/enrollments", { request_key: requestKey.current });
      acceptDraft(value);
      if (capture) await freeze(capture);
      else if (value.image && !value.views.some((view) => view.image_id === value.image!.id)) {
        setPhase("select");
        if (value.job?.image_id === value.image.id) setPrompt(value.job.prompt);
      } else if (value.views.length) setPhase("review");
    });
    return () => {
      closed.current = true;
    };
  }, []);
  useEffect(() => {
    robot.pausePreview(phase !== "acquire");
    return () => robot.pausePreview(false);
  }, [phase]);
  useEffect(() => {
    let cancelled = false,
      loading = false;
    const timer = setInterval(async () => {
      if (loading || pending.current || document.hidden || closed.current) return;
      loading = true;
      const version = mutation.current;
      try {
        const state = await api<Overview>("/enrollments");
        if (!cancelled) setOverview(state);
        const active = current.current;
        if (active && active.status === "editing") {
          const result = await api<Draft>(`/enrollments/${active.id}`);
          if (
            !cancelled &&
            !pending.current &&
            mutation.current === version &&
            result.revision >= active.revision
          )
            acceptDraft(result);
        }
      } catch (e) {
        if (!cancelled) setError((e as Error).message);
      } finally {
        loading = false;
      }
    }, 300);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);
  const close = (discard = false) =>
    void run(async () => {
      const active = current.current;
      if (active && active.status === "editing") {
        await api(`/enrollments/${active.id}${discard ? "" : "/pause"}`, {
          method: discard ? "DELETE" : "POST",
        });
      }
      onClose();
    });
  const sendPrompt = (next: Prompt, explicitParent?: ParentMask | null) => {
    if (pending.current || closed.current) return;
    if ((next.box || next.points.length) && !modelReady) return;
    setPrompt(next);
    setMaskReady("");
    if (!next.box && !next.points.length) {
      void run(async () => {
        const active = current.current!;
        acceptDraft(
          await post<Draft>(`/enrollments/${active.id}/reset`, { revision: active.revision }),
        );
      });
      return;
    }
    void run(async () => {
      const active = current.current!;
      let parent = explicitParent ?? null;
      if (explicitParent === undefined && refining) {
        const previous = active.job;
        parent = previous?.status === "ready" ? { job_id: previous.id, candidate } : refinementParent.current;
        if (!parent) throw new Error(t("Choose a completed SAM mask before refinement."));
      }
      const value = await api<Draft>(`/enrollments/${active.id}/selection`, {
        method: "PUT",
        body: JSON.stringify({
          revision: active.revision,
          image_id: active.image!.id,
          ...next,
          method: parent ? "refine" : "alternatives",
          parent: parent ? { job_id: parent.job_id, candidate: parent.candidate } : null,
        }),
      });
      refinementParent.current = parent;
      setRefining(!!parent);
      acceptDraft(value);
    });
  };
  const image = draft?.image;
  const job = draft?.job;
  const currentJob = !!(
    job &&
    image &&
    job.image_id === image.id &&
    job.revision === draft?.revision
  );
  const promptMatches = !!job && JSON.stringify(job.prompt) === JSON.stringify(prompt);
  const result = currentJob && promptMatches && job?.status === "ready" ? job.result : null;
  const selectionError = currentJob ? job?.error : null;
  const failedRecipe = currentJob && job?.status === "failed" ? job.request : null;
  const retrySelection = failedRecipe?.kind === "sam" && failedRecipe.version === 2 &&
    (failedRecipe.mode === "alternatives" || (failedRecipe.mode === "refine" && failedRecipe.parent)) && job
    ? () => sendPrompt(job.prompt, failedRecipe.parent ?? null) : null;
  const selected = result?.candidates[candidate];
  const sourceKey = image ? `${image.id}:${image.canonical_sha}:${selectionGeneration}` : "";
  const maskKey =
    selected && job ? `${job.id}:${candidate}:${selected.mask_sha}:${selectionGeneration}` : "";
  const editBinding = `${maskKey}:${editingMask}:${editTool}:${editMode}`;
  const editPoints = editGeometry.key === editBinding ? editGeometry.points : [];
  const setEditPoints = (points: number[][]) => setEditGeometry({ key: editBinding, points });
  const cropKey = maskKey ? `${maskKey}:${cropGeneration}` : "";
  expectedSource.current = sourceKey;
  expectedMask.current = maskKey;
  expectedCrop.current = cropKey;
  const bbox = selected?.bbox;
  const working = currentJob && !!job && ["pending", "running"].includes(job.status);
  const canApprove = !!(
    selected?.foreground_pixels &&
    bbox &&
    sourceReady === sourceKey &&
    maskReady === maskKey &&
    !busy
  );
  const canConfirmCrop = canApprove && cropReady === cropKey;
  const chooseCandidate = (index: number) => {
    if (index === candidate) return;
    expectedMask.current = "";
    setMaskReady("");
    clearGeometry();
    setCandidate(index);
  };
  const manualMask = result?.provenance?.method === "operator_mask_edit";
  const undoParent = job?.request?.kind === "restore" ? job.request.undo : job?.request?.parent;
  const beginRefinement = () => {
    if (!canApprove || !modelReady || manualMask || !job) return;
    refinementParent.current = { job_id: job.id, candidate };
    setRefining(true);
    setEditingMask(false);
  };
  const applyEdit = (operation: MaskOperation) =>
    void run(async () => {
      const active = current.current!;
      const value = await post<Draft>(`/enrollments/${active.id}/edits`, {
        revision: active.revision,
        image_id: active.image!.id,
        parent: { job_id: active.job!.id, candidate },
        operation,
      });
      setRefining(false);
      refinementParent.current = null;
      acceptDraft(value);
      setEditPoints([]);
    });
  const undoMask = () =>
    void run(async () => {
      if (!undoParent) return;
      const active = current.current!;
      acceptDraft(
        await post<Draft>(`/enrollments/${active.id}/restore`, {
          revision: active.revision,
          image_id: active.image!.id,
          parent: { job_id: undoParent.job_id, candidate: undoParent.candidate },
        }),
      );
      setRefining(false);
      refinementParent.current = null;
    });
  const reviewMask = () => {
    if (!canApprove || (editingMask && editPoints.length)) return;
    expectedCrop.current = "";
    setCropReady("");
    setCropGeneration((value) => value + 1);
    setPhase("crop");
  };
  const refineSelection = () => {
    expectedSource.current = "";
    expectedMask.current = "";
    setSourceReady("");
    setMaskReady("");
    setSelectionGeneration((value) => value + 1);
    setPhase("select");
  };

  const reset = () => {
    setPrompt(emptyPrompt());
    setRefining(false);
    refinementParent.current = null;
    setMaskReady("");
    void run(async () => {
      const active = current.current!;
      acceptDraft(
        await post<Draft>(`/enrollments/${active.id}/reset`, { revision: active.revision }),
      );
    });
  };
  const approve = () =>
    void run(async () => {
      const active = current.current!;
      acceptDraft(
        await post<Draft>(`/enrollments/${active.id}/views`, {
          revision: active.revision,
          job_id: active.job!.id,
          candidate,
        }),
      );
      setPhase("review");
    });
  const remove = (ordinal: number) =>
    void run(async () => {
      const active = current.current!;
      acceptDraft(
        await api<Draft>(`/enrollments/${active.id}/views/${ordinal}?revision=${active.revision}`, {
          method: "DELETE",
        }),
      );
    });
  const save = () =>
    void run(async () => {
      const active = current.current!;
      await post(`/enrollments/${active.id}/commit`, {
        revision: active.revision,
        name,
        request_key: commitKey.current,
        same_object: sameObject,
        ...(target ? { object_id: target.id, gallery_revision: target.gallery_revision } : {}),
      });
      acceptDraft(await api<Draft>(`/enrollments/${active.id}`));
      setPhase("saved");
      await onSaved();
    });
  const clearDiscarded = () =>
    void run(async () => {
      await api("/enrollments/discarded", { method: "DELETE" });
      setOverview(await api<Overview>("/enrollments"));
      if (!current.current)
        acceptDraft(await post<Draft>("/enrollments", { request_key: requestKey.current }));
    });
  return {
    overview,
    draft,
    phase,
    setPhase,
    prompt,
    setPrompt,
    tool,
    setTool,
    candidate,
    setCandidate,
    name,
    setName,
    sameObject,
    setSameObject,
    busy,
    error,
    setError,
    sourceReady,
    setSourceReady,
    maskReady,
    setMaskReady,
    close,
    sendPrompt,
    image,
    job,
    result,
    selectionError,
    modelReady,
    retrySelection,
    selected,
    bbox,
    working,
    canApprove,
    canConfirmCrop,
    sourceKey,
    maskKey,
    cropKey,
    chooseCandidate,
    editingMask,
    setEditingMask,
    refining,
    beginRefinement,
    manualMask,
    editTool,
    setEditTool,
    editMode,
    setEditMode,
    editPoints,
    setEditPoints,
    brushRadius,
    setBrushRadius,
    wandTolerance,
    setWandTolerance,
    submitEdit: () =>
      applyEdit({
        tool: editTool === "erase" ? "brush" : editTool === "move" ? "brush" : editTool,
        mode:
          editTool === "erase"
            ? "subtract"
            : editTool === "brush"
              ? "add"
              : editMode === "replace" && editTool === "wand"
                ? "add"
                : editMode,
        points: editPoints,
        radius: brushRadius,
        tolerance: wandTolerance,
      }),
    applyEdit,
    undoMask,
    undoParent,
    showAlternatives: () => sendPrompt(prompt, null),
    reviewMask,
    refineSelection,
    markSourceLoaded: (key: string) => {
      if (expectedSource.current === key) setSourceReady(key);
    },
    markMaskLoaded: (key: string) => {
      if (expectedMask.current === key) setMaskReady(key);
    },
    markCropLoaded: (key: string) => {
      if (expectedCrop.current === key) setCropReady(key);
    },
    reset,
    approve,
    remove,
    save,
    clearDiscarded,
    captureFrame: () => void run(() => freeze()),
  };
}
export type RegistrationFlow = ReturnType<typeof useRegistration>;
