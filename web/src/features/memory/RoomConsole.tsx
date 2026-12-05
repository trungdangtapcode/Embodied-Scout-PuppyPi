import { Select, DisclosureSummary } from "../../shared/UIControls";
import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import {
  ArrowRight,
  Camera,
  Check,
  MapPin,
  RefreshCw,
  ScanLine,
} from "lucide-preact";
import { api, evidence, post, when } from "../../shared/api";
import { t } from "../../shared/i18n";
import { RoomEvidenceTimeline } from "./RoomEvidence";
import { AskRoom } from "./AskRoom";
import { ResearchMemory } from "./ResearchMemory";
import type { Snapshot } from "../replay/recordings";
import type { ObjectRecord } from "../../shared/types";
import type { Robot } from "../drive/useRobot";
import type { RoomMemory, SceneAnalysis, SceneCandidate } from "./roomTypes";

function CandidateCard({
  candidate,
  disabled,
  confirmed,
  onConfirm,
}: {
  candidate: SceneCandidate;
  disabled: boolean;
  confirmed: boolean;
  onConfirm: (objectId: string) => void;
}) {
  const [objectId, setObjectId] = useState(candidate.matches[0]?.object_id || "");
  const selected = candidate.matches.find((match) => match.object_id === objectId);
  return (
    <article class="scene-candidate">
      <img
        src={evidence(candidate.crop_image_sha)}
        alt={t("Candidate {index}", { index: candidate.index + 1 })}
      />
      <div class="scene-candidate-body">
        <span class="eyebrow">{t("CANDIDATE {index}", { index: candidate.index + 1 })}</span>
        <label>
          {t("Suggested object")}
          <Select
            aria-label={t("Candidate object {index}", { index: candidate.index + 1 })}
            value={objectId}
            disabled={disabled || confirmed}
            onChange={(event) => setObjectId(event.currentTarget.value)}
          >
            {candidate.matches.map((match) => (
              <option key={match.object_id} value={match.object_id}>
                {match.object_name}
              </option>
            ))}
          </Select>
        </label>
        <small>
          {t("Appearance score {score} · not a probability", {
            score: (selected?.score || 0).toFixed(2),
          })}
        </small>
        <button
          class="button secondary wide"
          disabled={disabled || confirmed || !objectId}
          onClick={() => onConfirm(objectId)}
        >
          {confirmed ? <Check size={16} /> : <ArrowRight size={16} />}
          {t(confirmed ? "Sighting recorded" : "Confirm sighting")}
        </button>
      </div>
    </article>
  );
}

export function RoomConsole({
  robot,
  objects,
  onRefresh,
  snapshot,
  onClearSnapshot,
}: {
  robot: Robot;
  objects: ObjectRecord[];
  onRefresh: () => Promise<void>;
  snapshot?: Snapshot | null;
  onClearSnapshot?: () => void;
}) {
  const [room, setRoom] = useState<RoomMemory | null>(null);
  const [roomError, setRoomError] = useState("");
  const [error, setError] = useState("");
  const [working, setWorking] = useState(false);
  const [station, setStation] = useState("");
  const [analysis, setAnalysis] = useState<SceneAnalysis | null>(null);
  const [confirmed, setConfirmed] = useState<number[]>([]);
  const [observedRegion, setObservedRegion] = useState("");
  const [filter, setFilter] = useState("");
  const activeRead = useRef<AbortController | null>(null);
  const load = useCallback(async () => {
    const request = new AbortController();
    activeRead.current?.abort();
    activeRead.current = request;
    const deadline = setTimeout(() => request.abort(), 5000);
    try {
      const result = await api<RoomMemory>("/room", { signal: request.signal });
      if (activeRead.current === request) {
        setRoom(result);
        setRoomError("");
      }
    } catch (error) {
      if (activeRead.current === request)
        setRoomError(error instanceof Error ? error.message : String(error));
    } finally {
      clearTimeout(deadline);
      if (activeRead.current === request) activeRead.current = null;
    }
  }, []);
  useEffect(() => {
    void load();
    return () => {
      const request = activeRead.current;
      activeRead.current = null;
      request?.abort();
    };
  }, [objects, load]);
  const run = async (work: () => Promise<void>) => {
    setWorking(true);
    setError("");
    try {
      await work();
    } catch (error) {
      setError(error instanceof Error ? error.message : String(error));
    } finally {
      setWorking(false);
    }
  };
  const analyze = () =>
    void run(async () => {
      const result = await post<SceneAnalysis>("/room/analyses", {
        frame_id: robot.displayed.current,
      });
      setAnalysis(result);
      setConfirmed([]);
    });
  const confirm = (index: number, objectId: string) =>
    void run(async () => {
      await post(`/room/analyses/${analysis!.id}/confirm`, {
        proposal_index: index,
        object_id: objectId,
        station: observedRegion,
      });
      setConfirmed((current) => [...current, index]);
      await load();
      await onRefresh();
    });
  const disabled = working || !robot.online;
  const timeline = room?.timeline.filter((row) => !filter || row.station === filter) || [];
  return (
    <div class="room-console">
      <div class="room-intro">
        <div>
          <h2>{t("Room memory")}</h2>
        </div>
        <button
          class="icon-button"
          aria-label={t("Refresh memory")}
          title={t("Refresh memory")}
          disabled={disabled}
          onClick={() => void run(load)}
        >
          <RefreshCw size={18} />
        </button>
      </div>
      {(error || roomError) && (
        <div class="banner" role="alert">
          {error || roomError}
        </div>
      )}
      <details>
        <DisclosureSummary>{t("Recorded sightings and queries")}</DisclosureSummary>
        <div class="room-workspace">
          <section class="panel room-regions">
            <div class="section-title">
              <h2>{t("Observed regions")}</h2>
              <MapPin size={18} />
            </div>
            <p class="muted">
              {t("Last recorded sightings. These are not live object positions.")}
            </p>
            {!room && !roomError && <p role="status">{t("Loading memory…")}</p>}
            {room && !room.regions.length && (
              <div class="empty">
                <MapPin size={28} />
                <h3>{t("Start with a sighting")}</h3>
                <p>{t("Record a region in Inspect, or analyze a camera view below.")}</p>
              </div>
            )}
            <div class="region-list">
              {room?.regions.map((region) => {
                const members = room.objects.filter((obj) => obj.last_seen?.station === region);
                return (
                  <button
                    key={region}
                    class={`region-card ${filter === region ? "selected" : ""}`}
                    onClick={() => {
                      setFilter(filter === region ? "" : region);
                      setStation(region);
                    }}
                  >
                    <span class="region-name">
                      <MapPin size={16} />
                      <strong>{region}</strong>
                      <span>{members.length}</span>
                    </span>
                    {members.length ? (
                      members.map((obj) => (
                        <span class="region-object" key={obj.id}>
                          <img src={evidence(obj.reference_image_sha)} alt="" />
                          <span>
                            <strong>{obj.name}</strong>
                            <small>{when(obj.last_seen!.captured_at)}</small>
                          </span>
                        </span>
                      ))
                    ) : (
                      <small>{t("No recorded positive sighting")}</small>
                    )}
                  </button>
                );
              })}
            </div>
            {room?.objects.some((obj) => !obj.last_seen) && (
              <p class="room-caveat">
                {t("{count} taught objects have no usable sighting in this mode.", {
                  count: room.objects.filter((obj) => !obj.last_seen).length,
                })}
              </p>
            )}
          </section>
          <AskRoom
            objects={objects}
            recent={room?.recent_queries ?? []}
            station={station}
            onStation={setStation}
            onRecorded={load}
            disabled={disabled}
          />
        </div>
        <RoomEvidenceTimeline
          timeline={timeline}
          truncated={room?.timeline_truncated ?? false}
          filter={filter}
          clearFilter={() => setFilter("")}
        />
      </details>
      <ResearchMemory robot={robot} snapshot={snapshot} onClearSnapshot={onClearSnapshot} />
      <details class="legacy-memory">
        <DisclosureSummary>{t("Operator assertions and appearance baseline")}</DisclosureSummary>
        <p class="muted">
          {t(
            "These comparison tools use operator assertions and a local appearance heuristic. They do not supply Mind Palace answers.",
          )}
        </p>
        <section class="panel scene-analysis">
          <div class="section-title">
            <h2>{t("Analyze a viewpoint")}</h2>
            <ScanLine size={18} />
          </div>
          <p>
            {t(
              "Handcoded Python/OpenCV thresholds and contours propose crops; custom similarity ranks taught objects. No research detector or tracker is used. Identity and region require your assertion.",
            )}
          </p>
          {robot.image && (
            <div class="scene-live-preview">
              <img
                src={robot.image.url}
                alt={t("Live scene view")}
                onLoad={(event) => {
                  if (robot.image?.url === event.currentTarget.currentSrc) robot.imageLoaded(robot.image.id);
                }}
                onError={() => {
                  if (robot.image) robot.imageFailed(robot.image.id);
                }}
              />
            </div>
          )}
          <div class="scene-toolbar">
            <button
              class="button primary"
              onClick={analyze}
              disabled={
                disabled ||
                !objects.length ||
                !robot.displayedFresh ||
                !robot.image ||
                !robot.displayed.current ||
                robot.armed
              }
            >
              <Camera size={17} />
              {t("Analyze current view")}
            </button>
            <span class="muted">
              {t(
                "Custom Python/OpenCV proposal and matching baseline; not research-model inference",
              )}
            </span>
          </div>
          {analysis && (
            <>
              <div class="analysis-source">
                <a href={evidence(analysis.image_sha)} target="_blank" rel="noreferrer">
                  <img src={evidence(analysis.image_sha)} alt={t("Analyzed camera frame")} />
                </a>
                <div>
                  <strong>{t("Frozen source frame")}</strong>
                  <p>{when(analysis.captured_at)}</p>
                  <small>
                    {t(
                      "Suggestions need confirmation. Confirmation uses fixed quality/visibility defaults, not measured model confidence. An empty candidate list does not establish absence.",
                    )}
                  </small>
                </div>
              </div>
              <label class="analysis-region">
                {t("Observed region")}
                <input
                  value={observedRegion}
                  maxLength={120}
                  placeholder={t("Where did you observe this?")}
                  list="room-regions"
                  onInput={(event) => setObservedRegion(event.currentTarget.value)}
                />
              </label>
              {analysis.candidates.length ? (
                <div class="candidate-grid">
                  {analysis.candidates.map((candidate) => (
                    <CandidateCard
                      key={`${analysis.id}:${candidate.index}`}
                      candidate={candidate}
                      confirmed={confirmed.includes(candidate.index)}
                      disabled={disabled || !observedRegion.trim()}
                      onConfirm={(object) => confirm(candidate.index, object)}
                    />
                  ))}
                </div>
              ) : (
                <p class="room-caveat">
                  {t(
                    "No foreground candidates in this view. Try a clearer or closer view; nothing was marked absent.",
                  )}
                </p>
              )}
            </>
          )}
        </section>
      </details>
      <datalist id="room-regions">
        {room?.regions.map((region) => (
          <option value={region} key={region} />
        ))}
      </datalist>
    </div>
  );
}
