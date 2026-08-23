import math
from dataclasses import dataclass

from shapely.geometry import MultiPolygon, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from domain.directions import Direction
from domain.layout import LayoutStrategy
from domain.plank import Plank
from domain.room import Obstacle, Zone

_BAND_MARGIN_CM = 100_000.0


@dataclass(frozen=True)
class PlankPiece:
    length_cm: float
    is_full: bool
    is_offcut_reused: bool


@dataclass(frozen=True)
class RowSegment:
    interval: tuple[float, float]
    pieces: list[PlankPiece]


@dataclass(frozen=True)
class Row:
    index: int
    segments: list[RowSegment]
    actual_width_cm: float


def _fill_interval(
    interval_length_cm: float,
    plank_length_cm: float,
    leading_piece_length_cm: float,
    leading_is_full: bool,
    leading_is_offcut_reused: bool,
) -> list[PlankPiece]:
    if interval_length_cm <= 0:
        return []

    remaining = interval_length_cm
    first_length = min(leading_piece_length_cm, remaining)
    pieces = [
        PlankPiece(
            length_cm=first_length,
            is_full=leading_is_full and first_length == leading_piece_length_cm,
            is_offcut_reused=leading_is_offcut_reused,
        )
    ]
    remaining -= first_length

    while remaining >= plank_length_cm:
        pieces.append(PlankPiece(length_cm=plank_length_cm, is_full=True, is_offcut_reused=False))
        remaining -= plank_length_cm

    if remaining > 0:
        pieces.append(PlankPiece(length_cm=remaining, is_full=False, is_offcut_reused=False))

    return pieces


def _leading_piece_for_row(
    row_index: int,
    plank: Plank,
    previous_row_offcut_cm: float | None,
) -> tuple[float, bool, bool]:
    reuse_threshold_cm = plank.min_joint_offset_fraction * plank.length_cm
    if previous_row_offcut_cm is not None and previous_row_offcut_cm >= reuse_threshold_cm:
        return previous_row_offcut_cm, False, True

    offset_cm = (row_index % 3) * (plank.length_cm / 3)
    leading_length_cm = plank.length_cm - offset_cm
    return leading_length_cm, offset_cm == 0, False


def _build_row(
    row_index: int,
    intervals: list[tuple[float, float]],
    plank: Plank,
    previous_row_offcut_cm: float | None,
    actual_width_cm: float,
) -> Row:
    segments: list[RowSegment] = []
    for segment_index, (start, end) in enumerate(intervals):
        if segment_index == 0:
            leading_length, leading_is_full, leading_is_reused = _leading_piece_for_row(
                row_index, plank, previous_row_offcut_cm
            )
        else:
            leading_length, leading_is_full, leading_is_reused = plank.length_cm, True, False
        pieces = _fill_interval(
            end - start, plank.length_cm, leading_length, leading_is_full, leading_is_reused
        )
        segments.append(RowSegment(interval=(start, end), pieces=pieces))
    return Row(index=row_index, segments=segments, actual_width_cm=actual_width_cm)


def _row_offcut_cm(row: Row, plank: Plank) -> float | None:
    if not row.segments or not row.segments[-1].pieces:
        return None
    last_piece = row.segments[-1].pieces[-1]
    if last_piece.is_full:
        return None
    return plank.length_cm - last_piece.length_cm


def _usable_area(
    zone: Zone, plank: Plank, obstacles: tuple[Obstacle, ...]
) -> BaseGeometry:
    zone_polygon = Polygon(zone.polygon().points)
    usable_area: BaseGeometry = zone_polygon.buffer(-plank.min_edge_gap_mm / 10.0)
    if obstacles:
        obstacles_union = unary_union(
            [
                box(
                    obstacle.origin_cm.x,
                    obstacle.origin_cm.y,
                    obstacle.origin_cm.x + obstacle.width_cm,
                    obstacle.origin_cm.y + obstacle.depth_cm,
                )
                for obstacle in obstacles
            ]
        )
        usable_area = usable_area.difference(obstacles_union)
    return usable_area


def _row_advance_is_horizontal(strategy: LayoutStrategy) -> bool:
    return strategy.row_advance_direction() in (Direction.EST, Direction.OUEST)


def _as_polygons(geometry: BaseGeometry) -> list[Polygon]:
    if geometry.is_empty:
        return []
    if isinstance(geometry, Polygon):
        return [geometry]
    if isinstance(geometry, MultiPolygon):
        return list(geometry.geoms)
    return [g for g in getattr(geometry, "geoms", []) if isinstance(g, Polygon)]


def _row_intervals(
    row_index: int,
    usable_area: BaseGeometry,
    strategy: LayoutStrategy,
    plank: Plank,
) -> list[tuple[float, float]]:
    minx, miny, maxx, maxy = usable_area.bounds
    if _row_advance_is_horizontal(strategy):
        band_start = minx + row_index * plank.width_cm
        band_end = band_start + plank.width_cm
        band = box(band_start, miny - _BAND_MARGIN_CM, band_end, maxy + _BAND_MARGIN_CM)
        axis_is_x = False
    else:
        band_start = miny + row_index * plank.width_cm
        band_end = band_start + plank.width_cm
        band = box(minx - _BAND_MARGIN_CM, band_start, maxx + _BAND_MARGIN_CM, band_end)
        axis_is_x = True

    intersection = band.intersection(usable_area)
    intervals = []
    for polygon in _as_polygons(intersection):
        bounds = polygon.bounds
        intervals.append((bounds[0], bounds[2]) if axis_is_x else (bounds[1], bounds[3]))
    intervals.sort()
    return intervals


def _total_rows(usable_area: BaseGeometry, strategy: LayoutStrategy, plank: Plank) -> int:
    minx, miny, maxx, maxy = usable_area.bounds
    extent = (maxx - minx) if _row_advance_is_horizontal(strategy) else (maxy - miny)
    return math.ceil(extent / plank.width_cm)


def _row_axis_origin_cm(usable_area: BaseGeometry, strategy: LayoutStrategy) -> float:
    minx, miny, maxx, maxy = usable_area.bounds
    return minx if _row_advance_is_horizontal(strategy) else miny


def _row_actual_width_cm(
    row_index: int, usable_area: BaseGeometry, strategy: LayoutStrategy, plank: Plank
) -> float:
    minx, miny, maxx, maxy = usable_area.bounds
    axis_min, axis_max = (minx, maxx) if _row_advance_is_horizontal(strategy) else (miny, maxy)
    band_start = axis_min + row_index * plank.width_cm
    band_end = min(band_start + plank.width_cm, axis_max)
    return max(0.0, band_end - band_start)


@dataclass(frozen=True)
class JointConflict:
    row_index: int
    joint_position_cm: float
    other_row_index: int


@dataclass(frozen=True)
class CuttingPlan:
    zone: Zone
    strategy: LayoutStrategy
    plank: Plank
    rows: list[Row]
    full_planks_count: int
    waste_margin_percent: float
    row_axis_origin_cm: float

    def validate_joint_offsets(self) -> list[JointConflict]:
        min_gap_cm = self.plank.min_joint_offset_fraction * self.plank.length_cm
        conflicts: list[JointConflict] = []
        for row_a, row_b in zip(self.rows, self.rows[1:]):
            joints_a = _interior_joint_positions(row_a)
            joints_b = _interior_joint_positions(row_b)
            for position_a in joints_a:
                for position_b in joints_b:
                    if abs(position_a - position_b) < min_gap_cm:
                        conflicts.append(
                            JointConflict(
                                row_index=row_a.index,
                                joint_position_cm=position_a,
                                other_row_index=row_b.index,
                            )
                        )
        return conflicts


def _interior_joint_positions(row: Row) -> list[float]:
    positions: list[float] = []
    for segment in row.segments:
        cursor = segment.interval[0]
        for piece in segment.pieces[:-1]:
            cursor += piece.length_cm
            positions.append(cursor)
    return positions


def build_cutting_plan(
    zone: Zone,
    strategy: LayoutStrategy,
    plank: Plank,
    obstacles: tuple[Obstacle, ...] = (),
) -> CuttingPlan:
    usable_area = _usable_area(zone, plank, obstacles)
    total_rows = _total_rows(usable_area, strategy, plank)

    rows: list[Row] = []
    previous_offcut_cm: float | None = None
    for row_index in range(total_rows):
        intervals = _row_intervals(row_index, usable_area, strategy, plank)
        actual_width_cm = _row_actual_width_cm(row_index, usable_area, strategy, plank)
        row = _build_row(row_index, intervals, plank, previous_offcut_cm, actual_width_cm)
        rows.append(row)
        previous_offcut_cm = _row_offcut_cm(row, plank)

    all_pieces = [
        piece for row in rows for segment in row.segments for piece in segment.pieces
    ]
    full_planks_count = sum(1 for piece in all_pieces if piece.is_full)
    total_length_cm = sum(piece.length_cm for piece in all_pieces)
    waste_length_cm = sum(
        plank.length_cm - piece.length_cm
        for piece in all_pieces
        if not piece.is_full and not piece.is_offcut_reused
    )
    waste_margin_percent = (
        (waste_length_cm / total_length_cm * 100.0) if total_length_cm else 0.0
    )

    return CuttingPlan(
        zone=zone,
        strategy=strategy,
        plank=plank,
        rows=rows,
        full_planks_count=full_planks_count,
        waste_margin_percent=waste_margin_percent,
        row_axis_origin_cm=_row_axis_origin_cm(usable_area, strategy),
    )
