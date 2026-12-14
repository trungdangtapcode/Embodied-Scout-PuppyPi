"""Host preferences available independently of inference and mapping workers."""

from fastapi import APIRouter, Depends

from teach_and_find.mobile.exploration_settings import (
    ProfileRevision,
    ProfileStore,
    numeric_limits,
)


def exploration_router(store: ProfileStore, authorized, cfg, *, prefix="/api"):
    router = APIRouter(
        prefix=prefix + "/exploration", dependencies=[Depends(authorized)]
    )
    limits = numeric_limits()

    def snapshot(record: ProfileRevision):
        return {
            **record.model_dump(),
            "defaults": store.defaults.model_dump(),
            "limits": limits,
            "host": {
                "vla_enabled": cfg.waypoints.enabled,
                "vla_backend": cfg.waypoints.backend,
                "follow_enabled": cfg.waypoints.enabled
                and cfg.waypoints.actuation_enabled,
                "mapping_enabled": cfg.world_model.enabled,
            },
        }

    @router.get("/settings")
    def read_settings():
        return snapshot(store.read())

    @router.put("/settings")
    def save_settings(body: ProfileRevision):
        return snapshot(store.save(body))

    return router
