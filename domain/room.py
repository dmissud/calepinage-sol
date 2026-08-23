import math
from dataclasses import dataclass, field
from enum import Enum
from typing import NamedTuple

from domain.directions import Direction, Turn


class Point(NamedTuple):
    x: float
    y: float


_DIRECTION_VECTORS: dict[Direction, Point] = {
    Direction.NORD: Point(0.0, 1.0),
    Direction.SUD: Point(0.0, -1.0),
    Direction.EST: Point(1.0, 0.0),
    Direction.OUEST: Point(-1.0, 0.0),
}
_VECTOR_DIRECTIONS: dict[Point, Direction] = {
    vector: direction for direction, vector in _DIRECTION_VECTORS.items()
}


@dataclass(frozen=True)
class WallSegment:
    label: str
    turn: Turn
    length_cm: float
    is_door: bool = False
    door_thickness_cm: float = 0.0


class RoomDoesNotCloseError(Exception):
    pass


@dataclass(frozen=True)
class PolygonResult:
    points: tuple[Point, ...]
    closure_gap_cm: float
    is_closed: bool


def polygon_signed_area(points: tuple[Point, ...]) -> float:
    total = 0.0
    for i in range(len(points) - 1):
        total += points[i].x * points[i + 1].y - points[i + 1].x * points[i].y
    return total / 2.0


def _walk_polygon(
    origin: Point,
    start_direction: Direction,
    segments: tuple[WallSegment, ...],
    closure_tolerance_cm: float,
) -> PolygonResult:
    direction = start_direction
    point = origin
    points = [point]
    for segment in segments:
        direction = direction.turn(segment.turn)
        vector = _DIRECTION_VECTORS[direction]
        point = Point(
            point.x + vector.x * segment.length_cm,
            point.y + vector.y * segment.length_cm,
        )
        points.append(point)

    closure_gap_cm = math.dist(origin, point)
    if closure_gap_cm > closure_tolerance_cm:
        raise RoomDoesNotCloseError(
            f"Le polygone ne se referme pas : écart de {closure_gap_cm:.1f}cm "
            f"(tolérance {closure_tolerance_cm:.1f}cm)"
        )
    return PolygonResult(
        points=tuple(points),
        closure_gap_cm=closure_gap_cm,
        is_closed=True,
    )


@dataclass(frozen=True)
class Room:
    start_direction: Direction
    segments: tuple[WallSegment, ...]
    zones: tuple["Zone", ...] = field(default=())

    def polygon(self, closure_tolerance_cm: float = 15.0) -> PolygonResult:
        return _walk_polygon(
            Point(0.0, 0.0), self.start_direction, self.segments, closure_tolerance_cm
        )

    def find_wall(self, label: str) -> WallSegment:
        for segment in self.segments:
            if segment.label == label:
                return segment
        raise KeyError(f"Aucun mur avec le label {label!r}")


@dataclass(frozen=True)
class DoorAnchor:
    wall_label: str
    centered_on_opening: bool
    opening_width_cm: float | None = None


@dataclass(frozen=True)
class Obstacle:
    origin_cm: Point
    width_cm: float
    depth_cm: float


class AnnexDirection(Enum):
    PERPENDICULAIRE_EXTERIEUR = "PERPENDICULAIRE_EXTERIEUR"
    PERPENDICULAIRE_INTERIEUR = "PERPENDICULAIRE_INTERIEUR"


@dataclass(frozen=True)
class Zone:
    label: str
    start_direction: Direction
    segments: tuple[WallSegment, ...]
    anchor: DoorAnchor
    origin_cm: Point = Point(0.0, 0.0)

    def polygon(self, closure_tolerance_cm: float = 15.0) -> PolygonResult:
        return _walk_polygon(
            self.origin_cm, self.start_direction, self.segments, closure_tolerance_cm
        )

    @staticmethod
    def rectangular_annex(
        label: str,
        anchor: DoorAnchor,
        width_cm: float,
        depth_cm: float,
        direction: AnnexDirection,
        parent_room: Room,
        door_thickness_cm: float = 0.0,
    ) -> "Zone":
        parent_polygon = parent_room.polygon()
        wall_index = next(
            index
            for index, segment in enumerate(parent_room.segments)
            if segment.label == anchor.wall_label
        )
        wall_start = parent_polygon.points[wall_index]
        wall_end = parent_polygon.points[wall_index + 1]
        wall_length = math.dist(wall_start, wall_end)
        wall_unit = Point(
            (wall_end.x - wall_start.x) / wall_length,
            (wall_end.y - wall_start.y) / wall_length,
        )
        wall_direction = _VECTOR_DIRECTIONS[wall_unit]
        turn_towards_extension = (
            Turn.GAUCHE
            if direction is AnnexDirection.PERPENDICULAIRE_EXTERIEUR
            else Turn.DROITE
        )

        extension_direction = wall_direction.turn(turn_towards_extension)
        extension_unit = _DIRECTION_VECTORS[extension_direction]

        midpoint = Point(
            (wall_start.x + wall_end.x) / 2, (wall_start.y + wall_end.y) / 2
        )
        origin = Point(
            midpoint.x - wall_unit.x * (width_cm / 2) + extension_unit.x * door_thickness_cm,
            midpoint.y - wall_unit.y * (width_cm / 2) + extension_unit.y * door_thickness_cm,
        )
        segments = (
            WallSegment(label="annexe-1", turn=Turn.AUCUN, length_cm=width_cm),
            WallSegment(label="annexe-2", turn=turn_towards_extension, length_cm=depth_cm),
            WallSegment(label="annexe-3", turn=turn_towards_extension, length_cm=width_cm),
            WallSegment(label="annexe-4", turn=turn_towards_extension, length_cm=depth_cm),
        )
        return Zone(
            label=label,
            start_direction=wall_direction,
            segments=segments,
            anchor=anchor,
            origin_cm=origin,
        )
