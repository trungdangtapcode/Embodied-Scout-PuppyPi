import { useEffect, useRef, useState } from "preact/hooks";
import {
  Bot,
  Check,
  ChevronRight,
  Compass,
  Gauge,
  Map,
  RotateCcw,
  Route,
  TriangleAlert,
} from "lucide-preact";
import { robotId } from "../../../shared/api";
import { t } from "../../../shared/i18n";
import { Modal } from "../../../shared/Modal";
import { useExplorationSettings } from "./useExplorationSettings";
import { fields, sections, type Section } from "./profile";
import { SettingsPanel } from "./SettingsPanel";
import "./exploration.css";

const icons = { vla: Gauge, exploration: Route, mapping: Map, multi_agent: Bot };

export function ExplorationEntry() {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  return (
    <>
      <button
        ref={trigger}
        type="button"
        class="explore-entry"
        aria-haspopup="dialog"
        aria-label={t("Exploration settings")}
        onClick={() => setOpen(true)}
      >
        <Compass size={20} />
        <span>
          {t("Exploration settings")}
          <small>{t("VLA limits, mapping and robot team")}</small>
        </span>
        <ChevronRight size={18} />
      </button>
      {open && (
        <ExplorationSettings
          onClose={() => {
            setOpen(false);
            requestAnimationFrame(() => trigger.current?.focus());
          }}
        />
      )}
    </>
  );
}

function ExplorationSettings({ onClose }: { onClose: () => void }) {
  const editor = useExplorationSettings();
  const { draft, profile, pending, dirty, invalid, saved, problem, conflict } = editor;
  const [section, setSection] = useState<Section>("vla");
  const [discard, setDiscard] = useState(false);
  const keep = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (discard) keep.current?.focus();
  }, [discard]);

  function canClose() {
    if (pending === "save") return false;
    if (!dirty) return true;
    setDiscard(!discard);
    return false;
  }

  return (
    <Modal
      title={t("Exploration settings")}
      className="explore-dialog"
      canClose={canClose}
      onClose={onClose}
    >
      {!profile || !draft ? (
        <div class="explore-placeholder">
          {pending ? (
            <p role="status">{t("Loading settings…")}</p>
          ) : (
            <>
              <p role="alert">{problem}</p>
              <button class="button secondary" onClick={editor.load}>
                {t("Retry")}
              </button>
            </>
          )}
        </div>
      ) : (
        <form
          class="explore-editor"
          noValidate
          aria-busy={!!pending}
          onSubmit={(event) => {
            event.preventDefault();
            if (!discard) void editor.save();
          }}
        >
          <div class="explore-body" inert={discard}>
            <div class="explore-index" role="group" aria-label={t("Exploration sections")}>
              {sections.map(([key, name]) => {
                const Icon = icons[key];
                const error = invalid.some(
                  (field) => (fields[field].panel ?? fields[field].group) === key,
                );
                return (
                  <button
                    key={key}
                    type="button"
                    aria-pressed={section === key}
                    aria-label={t(name)}
                    aria-invalid={error}
                    onClick={() => setSection(key)}
                  >
                    <Icon size={18} aria-hidden="true" />
                    <span>{t(name)}</span>
                    {error && (
                      <TriangleAlert size={15} class="explore-invalid" aria-hidden="true" />
                    )}
                  </button>
                );
              })}
              <small>{robotId ?? t("This robot")}</small>
            </div>
            <div class="explore-pane" key={section}>
              <fieldset disabled={!!pending}>
                <legend>{t(sections.find(([key]) => key === section)![1])}</legend>
                <SettingsPanel
                  section={section}
                  draft={draft}
                  profile={profile}
                  change={editor.change}
                />
              </fieldset>
            </div>
          </div>
          {problem && !discard && (
            <div class="explore-problem" role="alert">
              <span>{problem}</span>
              {conflict && (
                <button
                  type="button"
                  disabled={!!pending}
                  class="button secondary"
                  onClick={editor.load}
                >
                  {t("Discard & reload")}
                </button>
              )}
            </div>
          )}
          {discard ? (
            <div class="explore-footer explore-confirm">
              <strong>{t("Discard unsaved changes?")}</strong>
              <button
                type="button"
                class="button secondary"
                ref={keep}
                onClick={() => setDiscard(false)}
              >
                {t("Keep editing")}
              </button>
              <button type="button" class="button primary" onClick={onClose}>
                {t("Discard")}
              </button>
            </div>
          ) : (
            <div class="explore-footer">
              <button
                type="button"
                class="button secondary"
                disabled={!!pending || conflict}
                onClick={() => editor.replace(profile.defaults)}
              >
                <RotateCcw size={16} />
                {t("Reset defaults")}
              </button>
              <span
                class={invalid.length ? "explore-invalid" : saved ? "explore-saved" : ""}
                role="status"
              >
                {saved && <Check size={15} />}
                {pending === "save"
                  ? t("Saving…")
                  : pending
                    ? t("Loading…")
                    : invalid.length
                      ? t("Check values")
                      : dirty
                        ? t("Unsaved changes")
                        : saved
                          ? t("Saved to Scout")
                          : t("Revision {n}", { n: profile.revision })}
              </span>
              <button
                class="button primary"
                type="submit"
                disabled={!dirty || !!invalid.length || !!pending || conflict}
              >
                {t("Save changes")}
              </button>
            </div>
          )}
        </form>
      )}
    </Modal>
  );
}
