import { useState } from "preact/hooks";
import { Camera, ClipboardCheck, Download, Plus } from "lucide-preact";
import { apiPath, evidence, post, when } from "../../shared/api";
import { saveURL, showExportError } from "../../shared/download";
import { t } from "../../shared/i18n";
import { statusLabel } from "../../shared/statusLabel";
import type { Checklist, ObjectRecord, Report } from "../../shared/types";
import { Badge, Empty, Select } from "../../shared/UIControls";
import { CameraView } from "../camera/CameraView";
import type { Robot } from "../drive/useRobot";
import "./inspection-report.css";

export function Inspect({
  objects,
  checklists,
  reports,
  robot,
  busy,
  act,
  refresh,
  create,
}: {
  objects: ObjectRecord[];
  checklists: Checklist[];
  reports: Report[];
  robot: Robot;
  busy: boolean;
  act: (work: () => Promise<unknown>, success?: string) => Promise<void>;
  refresh: () => Promise<void>;
  create: () => void;
}) {
  const [selectedId, setSelectedId] = useState("");
  const [reportId, setReportId] = useState("");
  const report = reports.find((r) => r.id === reportId) || reports[0];
  const canRecord = !busy && objects.length > 0 && robot.online && robot.displayedFresh;
  return (
    <div class="inspect-grid">
      <section>
        <div class="panel">
          <div class="section-title">
            <h2>{t("Checklist assessment")}</h2>
            <button class="text-button" onClick={create} disabled={!objects.length}>
              <Plus size={16} />
              {t("Create new")}
            </button>
          </div>
          <p class="muted">
            {t(
              "Assess recorded evidence. This action does not move the robot or recognize objects automatically.",
            )}
          </p>
          <div class="run-row">
            <label class="grow">
              Checklist
              <Select
                value={selectedId || checklists[0]?.id || ""}
                onChange={(e) => setSelectedId(e.currentTarget.value)}
              >
                <option value="" disabled>
                  {t("Choose a checklist")}
                </option>
                {checklists.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </Select>
            </label>
            <button
              class="button primary"
              disabled={busy || !checklists.length}
              onClick={() =>
                void act(async () => {
                  const r = await post<Report>(
                    `/checklists/${selectedId || checklists[0].id}/inspect`,
                  );
                  setReportId(r.id);
                  await refresh();
                })
              }
            >
              <ClipboardCheck size={18} />
              {t("Assess")}
            </button>
          </div>
        </div>
        {report ? (
          <section class="panel report-panel">
            <div class="section-title">
              <div>
                <span class="eyebrow">INSPECTION REPORT</span>
                <h2>{report.checklist.name}</h2>
              </div>
              <a
                class="icon-button"
                aria-label={t("Download report ZIP")}
                href={apiPath(`/reports/${report.id}/download`)}
                onClick={(event) => {
                  event.preventDefault();
                  void saveURL(
                    apiPath(`/reports/${report.id}/download`),
                    `puppypi-report-${report.id}.zip`,
                  ).catch(showExportError);
                }}
              >
                <Download size={20} />
              </a>
            </div>
            <div class="report-meta">
              <span>{when(report.created_at)}</span>
              <Badge tone="amber">{report.mode}</Badge>
            </div>
            <div class="result-counts">
              {(["pass", "fail", "unknown"] as const).map((s) => (
                <div class={s} key={s}>
                  <strong>{report.summary[s]}</strong>
                  <span>{statusLabel(s)}</span>
                </div>
              ))}
            </div>
            <div class="findings">
              {report.findings.map((f, i) => (
                <div class="finding" key={i}>
                  <figure class="finding-image">
                    <img
                      src={evidence(f.evidence[0]?.image_sha || f.reference_image_sha)}
                      alt={t(
                        f.evidence.length
                          ? "Recorded assertion image"
                          : "Enrollment reference only",
                      )}
                    />
                    <figcaption>
                      {t(
                        f.evidence.length
                          ? "Recorded assertion image"
                          : "Reference only; no observation",
                      )}
                    </figcaption>
                  </figure>
                  <div>
                    <strong>{f.object_name}</strong>
                    <small>
                      {f.expected_station} · {statusLabel(f.reason)}
                    </small>
                  </div>
                  <Badge
                    tone={f.status === "pass" ? "green" : f.status === "fail" ? "red" : "amber"}
                  >
                    {statusLabel(f.status)}
                  </Badge>
                </div>
              ))}
            </div>
            <p class="hint">
              {t("Findings reflect evidence at assessment time. Unknown does not mean absent.")}
            </p>
            {reports.length > 1 && (
              <label>
                {t("Saved reports")}
                <Select value={report.id} onChange={(e) => setReportId(e.currentTarget.value)}>
                  {reports.map((r) => (
                    <option key={r.id} value={r.id}>
                      {when(r.created_at)} · {r.checklist.name}
                    </option>
                  ))}
                </Select>
              </label>
            )}
          </section>
        ) : (
          <Empty title={t("No reports yet")}>
            {t("Create a checklist, record evidence, then run an assessment.")}
          </Empty>
        )}
      </section>
      <aside class="panel capture-panel">
        <div class="section-title">
          <h2>{t("Capture evidence")}</h2>
          <Camera size={18} />
        </div>
        <CameraView robot={robot} compact />
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const frame_id = robot.displayed.current;
            if (!canRecord || !frame_id) return;
            const f = new FormData(e.currentTarget);
            void act(async () => {
              await post("/observations", {
                object_id: f.get("object"),
                station: f.get("station"),
                assertion: f.get("assertion"),
                visibility: Number(f.get("visibility")),
                frame_id,
              });
              await refresh();
            }, t("Image and operator assertion saved."));
          }}
        >
          <label>
            {t("Object")}
            <Select name="object" required>
              <option value="">{t("Choose an object")}</option>
              {objects.map((o) => (
                <option value={o.id} key={o.id}>
                  {o.name}
                </option>
              ))}
            </Select>
          </label>
          <label>
            {t("Observed station")}
            <input name="station" required defaultValue="Station_A" />
          </label>
          <div class="form-split">
            <label>
              {t("Assertion")}
              <Select name="assertion">
                <option value="present">{t("Present")}</option>
                <option value="absent">{t("Absent")}</option>
                <option value="unknown">{t("Unknown")}</option>
              </Select>
            </label>
            <label>
              {t("Visibility")}
              <Select name="visibility">
                <option value="1">{t("Clear view")}</option>
                <option value="0.3">{t("Obstructed")}</option>
              </Select>
            </label>
          </div>
          <button class="button primary wide" disabled={!canRecord}>
            <Camera size={18} />
            {t("Capture & record")}
          </button>
          <p class="hint">
            {t(
              "Your assertion is linked to the displayed frame and capture time. Stale frames are rejected.",
            )}
          </p>
        </form>
      </aside>
    </div>
  );
}
