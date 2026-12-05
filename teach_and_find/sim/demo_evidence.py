"""Authored library and inspection evidence for the explicit synthetic demo."""

import numpy as np

from teach_and_find.config import CameraSettings
from teach_and_find.inspection import InspectionService
from teach_and_find.library import ObjectLibrary, utc_now
from teach_and_find.sim.world3d import build_object_catalog, render_teaching_views


def seed_demo_evidence(library: ObjectLibrary, camera: CameraSettings) -> dict:
    inspection = InspectionService(library)
    catalog = build_object_catalog()
    items = []
    for key, assertion, visibility in (
        ("secret_box_1", "present", 1.0),
        ("blue_tool_case", "absent", 1.0),
        ("emerald_med_kit", "unknown", 0.2),
    ):
        views = render_teaching_views(catalog[key], camera, rng=np.random.default_rng(7))
        obj = library.teach(
            catalog[key].display_name,
            [crop for _, crop in views],
            [angle for angle, _ in views],
        )
        sample = views[2][1].copy()
        if assertion == "absent":
            sample[:] = 230
        elif assertion == "unknown":
            sample[:, : int(sample.shape[1] * 0.8)] = 50
        library.observe(
            obj["id"],
            "Station_A",
            assertion,
            sample,
            utc_now(),
            visibility=visibility,
            source="synthetic",
            mode="synthetic",
            provenance={"source": "scripted_demo_assertion"},
        )
        items.append((obj["id"], "Station_A"))
    checklist = inspection.create_checklist("Workbench readiness", items)
    report = inspection.run(checklist["id"], mode="synthetic")
    return {"checklist": checklist, "report": report}
