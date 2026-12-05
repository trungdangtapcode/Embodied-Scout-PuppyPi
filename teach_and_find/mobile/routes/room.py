"""Room history queries and explicit confirmation of scene evidence."""

from fastapi import APIRouter, Depends

from teach_and_find.mobile.requests import FrameRequest, RoomQuery, SceneConfirmation
from teach_and_find.room import RoomService
from teach_and_find.scene import SceneService


def room_router(robot, open_library, authorized, *, prefix="/api"):
    router = APIRouter(prefix=prefix, dependencies=[Depends(authorized)])

    @router.get("/room")
    def room():
        with open_library() as library:
            return RoomService(library).overview(mode=robot.device.mode)

    @router.post("/room/queries")
    def room_query(body: RoomQuery):
        with open_library() as library:
            return RoomService(library).query(
                **body.model_dump(), mode=robot.device.mode
            )

    @router.post("/room/analyses")
    def analyze_scene(body: FrameRequest):
        sample, _ = robot.frame(body.frame_id, require_fresh=True)
        with open_library() as library:
            return SceneService(library).analyze(sample, mode=robot.device.mode)

    @router.get("/room/analyses/{analysis_id}")
    def scene_analysis(analysis_id: str):
        with open_library() as library:
            return SceneService(library).get(analysis_id, mode=robot.device.mode)

    @router.post("/room/analyses/{analysis_id}/confirm")
    def confirm_scene(
        analysis_id: str, body: SceneConfirmation
    ):
        with open_library() as library:
            return SceneService(library).confirm(
                analysis_id, **body.model_dump(), mode=robot.device.mode
            )

    return router
