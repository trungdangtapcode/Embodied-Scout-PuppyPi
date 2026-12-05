import { t } from "./i18n";

export function statusLabel(key: string) {
  const labels: Record<string, string> = {
    pass: t("Pass"),
    fail: t("Needs review"),
    unknown: t("Unknown"),
    present: t("Present"),
    absent: t("Absent"),
    correct_location: t("Correct location"),
    missing: t("Missing object"),
    wrong_location: t("Wrong location"),
    no_fresh_evidence: t("No fresh evidence"),
    insufficient_visibility: t("Limited visibility"),
    uncertain_evidence: t("Uncertain evidence"),
    archived_object: t("Archived object"),
    present_at_expected_station: t("Correct location"),
    misplaced: t("Wrong location"),
    insufficient_or_conflicting_view: t("Unclear or conflicting view"),
    console_ready: t("Console ready"),
    camera_connected: t("Camera connected"),
    camera_disconnected: t("Camera disconnected"),
    control_armed: t("Control armed"),
    control_stopped: t("Control disarmed"),
    demo_loaded: t("Demo loaded"),
    observation_saved: t("Evidence saved"),
    object_taught: t("Object taught"),
    inspection_completed: t("Assessment completed"),
  };
  return labels[key] || key.replaceAll("_", " ");
}
