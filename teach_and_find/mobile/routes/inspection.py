"""Operator evidence capture, checklists and portable inspection reports."""

from contextlib import contextmanager
import io
from pathlib import Path
import tempfile
import zipfile

from fastapi import APIRouter, Depends, Response

from teach_and_find.inspection import InspectionService
from teach_and_find.mobile.requests import ChecklistRequest, ObservationRequest


def inspection_router(robot, open_library, authorized, *, prefix="/api"):
    router = APIRouter(prefix=prefix, dependencies=[Depends(authorized)])

    @contextmanager
    def open_inspection():
        with open_library() as library:
            yield InspectionService(library)

    @router.post("/observations")
    def observe(body: ObservationRequest):
        sample, _ = robot.frame(body.frame_id, require_fresh=True)
        with open_library() as library:
            observation = library.observe(
                body.object_id,
                body.station,
                body.assertion,
                sample.image,
                sample.captured_at,
                visibility=body.visibility,
                mode=robot.device.mode,
                source="operator",
                provenance={**sample.provenance, "frame_id": sample.frame_id},
            )
        robot.event(
            "observation_saved",
            f"Operator recorded {body.assertion} at {body.station}.",
        )
        return observation

    @router.get("/checklists")
    def checklists():
        with open_inspection() as inspection:
            return inspection.list_checklists()

    @router.post("/checklists")
    def create_checklist(body: ChecklistRequest):
        with open_inspection() as inspection:
            return inspection.create_checklist(
                body.name, [(item.object_id, item.station) for item in body.items]
            )

    @router.post("/checklists/{checklist_id}/inspect")
    def inspect(checklist_id: str):
        with open_inspection() as inspection:
            result = inspection.run(checklist_id, mode=robot.device.mode)
        robot.event(
            "inspection_completed", "Recorded-evidence checklist assessment completed."
        )
        return result

    @router.get("/reports")
    def reports():
        with open_inspection() as inspection:
            return inspection.list_reports()

    @router.get("/reports/{report_id}/download")
    def download_report(report_id: str):
        with open_inspection() as inspection, tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "report"
            inspection.export(report_id, directory)
            output = io.BytesIO()
            with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
                for path in sorted(directory.rglob("*")):
                    if path.is_file():
                        archive.write(path, path.relative_to(directory))
            return Response(
                output.getvalue(),
                media_type="application/zip",
                headers={
                    "Content-Disposition": f'attachment; filename="puppypi-report-{report_id}.zip"'
                },
            )

    return router
