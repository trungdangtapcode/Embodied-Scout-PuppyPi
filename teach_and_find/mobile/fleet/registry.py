"""Validated local deployment registry shared by Scout and its host supervisor."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter


class RobotConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")
    name: str = Field(min_length=1, max_length=80)


class GazeboRobotConfig(RobotConfig):
    kind: Literal["gazebo"] = "gazebo"
    relay_host: str = Field(pattern=r"^[a-z0-9][a-z0-9.-]{0,252}$")


class PhysicalRobotConfig(RobotConfig):
    kind: Literal["physical"]
    drive: Literal[
        "disabled", "wonderpi_normal_bounded", "wonderpi_normal_continuous"
    ] = "disabled"


FleetTarget = GazeboRobotConfig | PhysicalRobotConfig


def load_registry(path: Path) -> list[FleetTarget]:
    registry = TypeAdapter(
        Annotated[list[FleetTarget], Field(min_length=1, max_length=16)]
    ).validate_json(path.read_bytes())
    hosts = [
        entry.relay_host for entry in registry if isinstance(entry, GazeboRobotConfig)
    ]
    if len({entry.id for entry in registry}) != len(registry) or len(set(hosts)) != len(
        hosts
    ):
        raise ValueError("Fleet identities and Gazebo relay hosts must be unique.")
    return registry
