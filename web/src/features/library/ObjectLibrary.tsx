import { ArrowUpRight, Camera, Plus } from "lucide-preact";
import { Empty } from "../../shared/UIControls";
import { evidence } from "../../shared/api";
import { t } from "../../shared/i18n";
import type { ObjectRecord } from "../../shared/types";

type ObjectLibraryProps = {
  objects: ObjectRecord[];
  onRegister: () => void;
  onUpload: () => void;
  onSelect: (object: ObjectRecord) => void;
};

export function ObjectLibrary({ objects, onRegister, onUpload, onSelect }: ObjectLibraryProps) {
  return (
    <>
      <div class="section-toolbar">
        <span>
          {t(objects.length === 1 ? "{count} object" : "{count} objects", {
            count: objects.length,
          })}
        </span>
        <button class="button primary" onClick={onRegister}>
          <Camera size={18} />
          {t("Register object")}
        </button>
        <button class="button primary" onClick={onUpload}>
          <Plus size={18} />
          {t("Upload references")}
        </button>
      </div>
      {objects.length ? (
        <div
          class="object-grid workspace-list"
          tabIndex={0}
          aria-label={t("Saved objects")}
        >
          {objects.map((obj, i) => (
            <button class="object-card" key={obj.id} onClick={() => onSelect(obj)}>
              <div class="object-picture">
                <img src={evidence(obj.references[0].image_sha)} alt={obj.name} />
                <span class="object-number">{String(i + 1).padStart(2, "0")}</span>
              </div>
              <div class="object-details">
                <div>
                  <h3>{obj.name}</h3>
                  <p>
                    {t(
                      obj.references.length === 1
                        ? "{count} reference image"
                        : "{count} reference images",
                      {
                        count: obj.references.length,
                      },
                    )}
                  </p>
                </div>
                <ArrowUpRight size={20} />
              </div>
            </button>
          ))}
        </div>
      ) : (
        <Empty title={t("Start with an object")}>
          {t("Register from the camera or upload cropped reference images.")}
        </Empty>
      )}
    </>
  );
}
