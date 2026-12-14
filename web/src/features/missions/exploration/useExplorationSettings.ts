import { useEffect, useRef, useState } from "preact/hooks";
import { ApiError, api } from "../../../shared/api";
import { t } from "../../../shared/i18n";
import { fields, errorFor, type NumberKey, type Plan, type Profile, type Section } from "./profile";

export function useExplorationSettings() {
  const [profile, setProfile] = useState<Profile>();
  const [draft, setDraft] = useState<Plan>();
  const [pending, setPending] = useState<"load" | "save" | null>("load");
  const [problem, setProblem] = useState("");
  const [conflict, setConflict] = useState(false);
  const [saved, setSaved] = useState(false);
  const request = useRef<AbortController | null>(null);
  const invalid =
    profile && draft
      ? (Object.keys(fields) as NumberKey[]).filter((key) => errorFor(profile, draft, key))
      : [];
  const dirty = !!draft && JSON.stringify(draft) !== JSON.stringify(profile?.settings);

  async function exchange(save = false) {
    if (request.current || (save && (!dirty || conflict || invalid.length))) return;
    const controller = new AbortController();
    request.current = controller;
    setPending(save ? "save" : "load");
    setProblem("");
    setSaved(false);
    const timeout = window.setTimeout(() => controller.abort(), 10000);
    try {
      const response = await api<Profile>("/exploration/settings", {
        method: save ? "PUT" : "GET",
        body: save
          ? JSON.stringify({ schema_version: 1, revision: profile?.revision, settings: draft })
          : undefined,
        signal: controller.signal,
        cache: "no-store",
      });
      if (request.current !== controller) return;
      if (response.schema_version !== 1 || !Number.isSafeInteger(response.revision)) {
        setProblem(t("Unsupported settings version. Reload the console."));
        return;
      }
      setProfile(response);
      setDraft(response.settings);
      setConflict(false);
      setSaved(save);
    } catch (error) {
      if (request.current !== controller) return;
      if (error instanceof ApiError && error.status === 409) {
        setConflict(true);
        setProblem(t("Scout has a newer version. Reloading replaces your draft."));
      } else if (error instanceof ApiError && error.code === "EXPLORATION_DEFAULTS") {
        setProblem(
          t("The host’s default map rate is invalid. Check PUPPYPI_WORLD_MODEL_STREAM_HZ."),
        );
      } else if (error instanceof ApiError && error.code === "EXPLORATION_STORAGE") {
        setProblem(t("Settings storage is unavailable. Check the host’s data directory."));
      } else if (error instanceof ApiError && error.code === "EXPLORATION_VERSION") {
        setProblem(t("The settings database needs a compatible Scout version."));
      } else {
        setProblem(
          save
            ? t("Save not confirmed. Your edits are still here.")
            : t("Could not load settings from Scout."),
        );
      }
    } finally {
      window.clearTimeout(timeout);
      if (request.current === controller) {
        request.current = null;
        setPending(null);
      }
    }
  }

  useEffect(() => {
    void exchange();
    return () => {
      request.current?.abort();
      request.current = null;
    };
  }, []);

  function replace(next: Plan) {
    if (request.current) return;
    setDraft(next);
    setSaved(false);
    if (!conflict) setProblem("");
  }

  function change<K extends Section>(section: K, values: Partial<Plan[K]>) {
    if (draft) replace({ ...draft, [section]: { ...draft[section], ...values } });
  }

  return {
    draft,
    profile,
    invalid,
    dirty,
    pending,
    problem,
    conflict,
    saved,
    change,
    replace,
    load: () => exchange(),
    save: () => exchange(true),
  };
}
