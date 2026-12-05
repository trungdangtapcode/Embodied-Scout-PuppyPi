import { ShieldCheck } from "lucide-preact";
import { Modal } from "../shared/Modal";
import type { State } from "../shared/types";
import { DisclosureSummary } from "../shared/UIControls";
import { useEffect, useState } from "preact/hooks";
import { api } from "../shared/api";
import { t } from "../shared/i18n";

type Component = {
  name: string;
  implementation: string;
  description: string;
  source: string;
  research_repository: string | null;
  configured_model?: string;
  configured_revision?: string;
  enabled?: boolean;
};
type Inventory = { mode: string; configured_encoder: string; components: Component[] };

function ImplementationInfo() {
  const [inventory, setInventory] = useState<Inventory | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let disposed = false;
    void api<Inventory>("/implementation").then(
      (value) => {
        if (!disposed) setInventory(value);
      },
      (reason) => {
        if (!disposed) setError(String(reason));
      },
    );
    return () => {
      disposed = true;
    };
  }, []);
  return (
    <aside class="method-disclosure" aria-label={t("Implementation disclosure")}>
      <strong>{t("Methods and evidence")}</strong>
      {!inventory && <p>{error || t("Loading implementation inventory…")}</p>}
      {inventory && (
        <>
          <p>
            {t(
              inventory.configured_encoder === "spatial_appearance"
                ? "Legacy object matching: handcoded Python/OpenCV baseline. Learned workflows require separate execution evidence."
                : "Object matching uses the configured encoder; configuration alone does not prove model execution.",
            )}
          </p>
          <details>
            <DisclosureSummary>{t("Inspect implementations and sources")}</DisclosureSummary>
            <p>
              {t(
                "This is a code/configuration inventory. Per-run model evidence is in job traces; a listed dependency is not proof of inference or research quality.",
              )}
            </p>
            <div class="method-inventory">
              {inventory.components.map((c) => (
                <section key={c.name}>
                  <h3>{t(c.name)}</h3>
                  <code>{c.implementation}</code>
                  <p>{t(c.description)}</p>
                  <small>{c.source}</small>
                  {c.configured_model && (
                    <small>
                      {t("Configured model")}: {c.configured_model} ·{" "}
                      {t(c.enabled ? "Enabled" : "Disabled")}
                    </small>
                  )}
                  {c.configured_revision && (
                    <small>
                      {t("Configured revision")}: {c.configured_revision}
                    </small>
                  )}
                  {c.research_repository && (
                    <a href={c.research_repository} target="_blank" rel="noreferrer">
                      {t("Upstream source")}
                    </a>
                  )}
                </section>
              ))}
            </div>
          </details>
        </>
      )}
    </aside>
  );
}

export function SourceDialog({ state, onClose }: { state: State | null; onClose: () => void }) {
  return (
    <Modal title={t("Source and implementation")} onClose={onClose}>
      <div class="camera-note">
        <ShieldCheck size={16} />
        <span>
          {state?.mode === "synthetic"
            ? t(
                "Scripted Python/OpenCV scene with predefined objects and poses; kinematic preview, no RL policy or physical verification.",
              )
            : state?.mode === "simulation"
              ? t(
                  state.simulation?.backend === "hiwonder_sdk_qemu_v1"
                    ? "Hiwonder robot model and adapted original launch · Gazebo physics/RGB · Original Hiwonder SDK via QEMU. Authored room/camera and virtual servo I/O; not the complete manufacturer hardware workflow, a native x64 port or physical validation."
                    : state.simulation?.backend === "custom_kdl_trot_v1"
                      ? "Hiwonder robot model · Gazebo physics/RGB · Project classical gait + KDL IK. Authored room and virtual camera; no Hiwonder gait SDK or RL."
                      : "Gazebo backend has not been verified. Inspect the selected runtime before making controller claims.",
                )
              : t(
                  "ACK confirms adapter receipt. Measured position and motion feedback are unavailable.",
                )}
        </span>
      </div>
      {state?.simulation?.backend === "hiwonder_sdk_qemu_v1" && (
        <p class="hint">
          {t("Original SDK profile")}:{" "}
          {state.simulation.backend_status?.profile || t("Unavailable")}
          {" · "}
          {state.simulation.backend_status?.callback || t("Unavailable")}
          <br />
          {t("Physical model")}:{" "}
          {state.simulation.physical_model === "puppypi_published_specs_v1"
            ? t("Vendor geometry + published mass/servo specs (unvalidated)")
            : state.simulation.physical_model === "vendor_cad_v1"
              ? t("Vendor CAD defaults (placeholder mass)")
              : t("Unavailable")}
          <br />
          {t("Servo target policy")}:{" "}
          {state.simulation.backend_status?.servo_policy?.method ===
          "original_sdk_output_and_board_setPulse_v1"
            ? t(
                "Actual SDK pulses through original board clipping/rejection; virtual targets, not measured joints.",
              )
            : t("Unavailable")}
          <br />
          {t("Camera model")}:{" "}
          {state.simulation.camera_model === "pi_backup_brown_v1"
            ? t(
                "Gazebo projection + OpenCV lens distortion from backed-up calibration; physical mount unverified.",
              )
            : state.simulation.camera_model === "authored_ideal_v1"
              ? t("Authored ideal Gazebo camera")
              : t("Unavailable")}
        </p>
      )}
      {state?.simulation?.chassis_collision === "cad_bounds_box" && (
        <p class="hint">
          {t(
            "Gazebo chassis contact uses a solid box derived from the vendor CAD mesh bounds.",
          )}
        </p>
      )}
      <p class="hint">
        {t(
          "Lease {seconds}s · stale frames or a lost session revoke control. Keep the physical stop available.",
          { seconds: state?.control.lease_s || 0.45 },
        )}
      </p>
      <p class="hint">{t("Neutral posture · forward / turn only")}</p>
      <ImplementationInfo />
    </Modal>
  );
}
