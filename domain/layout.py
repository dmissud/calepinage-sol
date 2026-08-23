from abc import ABC, abstractmethod
from dataclasses import dataclass

from domain.directions import Direction
from domain.room import Point, Room, Zone


class LayoutStrategy(ABC):
    @abstractmethod
    def row_advance_direction(self) -> Direction: ...

    @abstractmethod
    def plank_axis_direction(self) -> Direction: ...


class NordSudLayoutStrategy(LayoutStrategy):
    def plank_axis_direction(self) -> Direction:
        return Direction.NORD

    def row_advance_direction(self) -> Direction:
        return Direction.EST


class EstOuestLayoutStrategy(LayoutStrategy):
    def plank_axis_direction(self) -> Direction:
        return Direction.EST

    def row_advance_direction(self) -> Direction:
        return Direction.NORD


@dataclass(frozen=True)
class TransitionLine:
    point_a: Point
    point_b: Point
    zone_a: Zone
    zone_b: Zone


def build_transition_line(zone_a: Zone, zone_b: Zone, parent_room: Room) -> TransitionLine:
    parent_polygon = parent_room.polygon()
    wall_index = next(
        index
        for index, segment in enumerate(parent_room.segments)
        if segment.label == zone_b.anchor.wall_label
    )
    return TransitionLine(
        point_a=parent_polygon.points[wall_index],
        point_b=parent_polygon.points[wall_index + 1],
        zone_a=zone_a,
        zone_b=zone_b,
    )
