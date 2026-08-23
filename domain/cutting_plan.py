import math
from dataclasses import dataclass
from typing import NamedTuple

from shapely.geometry import MultiPolygon, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from domain.directions import Direction
from domain.layout import LayoutStrategy
from domain.plank import Plank
from domain.room import Obstacle, Point, WallSegment, Zone, polygon_signed_area

_BAND_MARGIN_CM = 100_000.0
_MIN_ROW_WIDTH_CM = 8.0
_LEADING_FRACTION_TOLERANCE = 0.1


@dataclass(frozen=True)
class PlankPiece:
    length_cm: float
    is_full: bool
    is_offcut_reused: bool


@dataclass(frozen=True)
class RowSegment:
    interval: tuple[float, float]
    pieces: list[PlankPiece]
    piece_shapes: list[list[tuple[tuple[float, float], ...]]]


@dataclass(frozen=True)
class Row:
    index: int
    segments: list[RowSegment]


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


def _enforce_minimum_piece_length(
    pieces: list[PlankPiece], min_piece_length_cm: float
) -> list[PlankPiece]:
    # une lame coupée n'a qu'un seul bord usinable (le bord factory) ; son
    # bord coupé ne peut être accroché qu'à un mur. Une lame pleine du
    # milieu de la rangée ne doit donc jamais être sacrifiée pour combler
    # une dernière pièce trop courte : la longueur manquante est empruntée
    # à la lame de tête (l'autre bout coupé, contre l'autre mur), jamais à
    # une lame pleine intermédiaire.
    if len(pieces) < 2:
        return pieces
    last = pieces[-1]
    if last.is_full or last.length_cm >= min_piece_length_cm:
        return pieces

    first = pieces[0]
    shortfall_cm = min_piece_length_cm - last.length_cm
    if len(pieces) == 2 and first.length_cm - shortfall_cm < min_piece_length_cm:
        merged = PlankPiece(
            length_cm=first.length_cm + last.length_cm,
            is_full=False,
            is_offcut_reused=first.is_offcut_reused,
        )
        return [merged]

    new_first = PlankPiece(
        length_cm=first.length_cm - shortfall_cm,
        is_full=False,
        is_offcut_reused=first.is_offcut_reused,
    )
    new_last = PlankPiece(length_cm=min_piece_length_cm, is_full=False, is_offcut_reused=False)
    return [new_first, *pieces[1:-1], new_last]


def _is_close_to_third_or_two_thirds(offcut_cm: float, plank_length_cm: float) -> bool:
    tolerance_cm = _LEADING_FRACTION_TOLERANCE * plank_length_cm
    third_cm = plank_length_cm / 3
    two_thirds_cm = 2 * plank_length_cm / 3
    return (
        abs(offcut_cm - third_cm) <= tolerance_cm
        or abs(offcut_cm - two_thirds_cm) <= tolerance_cm
    )


def _cycle_leading_piece(row_index: int, plank: Plank) -> tuple[float, bool, bool]:
    fraction_index = row_index % 3
    if fraction_index == 0:
        return plank.length_cm, True, False
    return fraction_index * (plank.length_cm / 3), False, False


def _plank_axis_is_reversed(strategy: LayoutStrategy) -> bool:
    return strategy.plank_axis_direction() in (Direction.SUD, Direction.OUEST)


def _segment_joints_for_leading(
    fill_start_cm: float,
    length_cm: float,
    plank: Plank,
    leading: tuple[float, bool, bool],
    min_piece_length_cm: float,
    reversed_fill: bool,
) -> list[float]:
    leading_length, leading_is_full, leading_is_reused = leading
    pieces = _fill_interval(
        length_cm, plank.length_cm, leading_length, leading_is_full, leading_is_reused
    )
    pieces = _enforce_minimum_piece_length(pieces, min_piece_length_cm)
    cursor = fill_start_cm
    joints = []
    for piece in pieces[:-1]:
        cursor = cursor - piece.length_cm if reversed_fill else cursor + piece.length_cm
        joints.append(cursor)
    return joints


def _choose_leading_piece(
    row_index: int,
    plank: Plank,
    previous_row_offcut_cm: float | None,
    fill_start_cm: float,
    segment_length_cm: float,
    previous_row_joints: list[float],
    min_gap_cm: float,
    reversed_fill: bool,
) -> tuple[float, bool, bool]:
    if previous_row_offcut_cm is not None and _is_close_to_third_or_two_thirds(
        previous_row_offcut_cm, plank.length_cm
    ):
        reuse_candidate = (previous_row_offcut_cm, False, True)
        joints = _segment_joints_for_leading(
            fill_start_cm, segment_length_cm, plank, reuse_candidate, min_gap_cm, reversed_fill
        )
        if not any(
            abs(joint - other) < min_gap_cm
            for joint in joints
            for other in previous_row_joints
        ):
            return reuse_candidate

    return _cycle_leading_piece(row_index, plank)


class _SegmentGeometry(NamedTuple):
    interval: tuple[float, float]


class RowLayout(NamedTuple):
    total_rows: int
    remainder_cm: float
    split_ends: bool


def _row_layout(extent_cm: float, plank_width_cm: float) -> RowLayout:
    total_rows = math.ceil(extent_cm / plank_width_cm)
    remainder_cm = extent_cm - (total_rows - 1) * plank_width_cm
    split_ends = total_rows > 1 and 0 < remainder_cm < _MIN_ROW_WIDTH_CM
    return RowLayout(total_rows, remainder_cm, split_ends)


def _row_axis_origin_and_sign(
    strategy: LayoutStrategy, usable_area: BaseGeometry
) -> tuple[float, float]:
    minx, miny, maxx, maxy = usable_area.bounds
    direction = strategy.row_advance_direction()
    if direction is Direction.EST:
        return minx, 1.0
    if direction is Direction.OUEST:
        return maxx, -1.0
    if direction is Direction.NORD:
        return miny, 1.0
    return maxy, -1.0


def _row_band_bounds_cm(
    row_index: int,
    axis_origin: float,
    step_sign: float,
    plank_width_cm: float,
    layout: RowLayout,
) -> tuple[float, float]:
    if layout.split_ends:
        # deux rangées trop fines côte à côte seraient impossibles à
        # assembler : le manque est réparti sur la première et la dernière
        # rangée, séparées par des rangées de largeur pleine.
        adjusted_width = (plank_width_cm + layout.remainder_cm) / 2
        if row_index == 0:
            offset = 0.0
            width = adjusted_width
        elif row_index == layout.total_rows - 1:
            offset = adjusted_width + (layout.total_rows - 2) * plank_width_cm
            width = adjusted_width
        else:
            offset = adjusted_width + (row_index - 1) * plank_width_cm
            width = plank_width_cm
    else:
        offset = row_index * plank_width_cm
        width = layout.remainder_cm if row_index == layout.total_rows - 1 else plank_width_cm

    a = axis_origin + step_sign * offset
    b = a + step_sign * width
    return (a, b) if a <= b else (b, a)


def _piece_polygons(
    usable_area: BaseGeometry,
    strategy: LayoutStrategy,
    band_bounds: tuple[float, float],
    piece_start_cm: float,
    piece_length_cm: float,
) -> list[tuple[tuple[float, float], ...]]:
    band_start, band_end = band_bounds
    if _row_advance_is_horizontal(strategy):
        piece_box = box(band_start, piece_start_cm, band_end, piece_start_cm + piece_length_cm)
    else:
        piece_box = box(piece_start_cm, band_start, piece_start_cm + piece_length_cm, band_end)

    polygons = _as_polygons(piece_box.intersection(usable_area)) or [piece_box]
    return [
        tuple((x, y) for x, y in polygon.exterior.coords[:-1]) for polygon in polygons
    ]


def _build_row(
    row_index: int,
    geometries: list[_SegmentGeometry],
    plank: Plank,
    previous_row_offcut_cm: float | None,
    previous_row_joints: list[float],
    usable_area: BaseGeometry,
    strategy: LayoutStrategy,
    band_bounds: tuple[float, float],
    reversed_fill: bool,
) -> Row:
    min_gap_cm = plank.min_joint_offset_fraction * plank.length_cm
    processing_order = (
        list(reversed(range(len(geometries)))) if reversed_fill else list(range(len(geometries)))
    )
    segments: list[RowSegment | None] = [None] * len(geometries)
    for position, geometry_index in enumerate(processing_order):
        geometry = geometries[geometry_index]
        start, end = geometry.interval
        fill_start = end if reversed_fill else start
        offcut_cm = previous_row_offcut_cm if position == 0 else None
        leading_length, leading_is_full, leading_is_reused = _choose_leading_piece(
            row_index,
            plank,
            offcut_cm,
            fill_start,
            end - start,
            previous_row_joints,
            min_gap_cm,
            reversed_fill,
        )
        pieces = _fill_interval(
            end - start, plank.length_cm, leading_length, leading_is_full, leading_is_reused
        )
        pieces = _enforce_minimum_piece_length(pieces, min_gap_cm)
        piece_shapes = []
        cursor = fill_start
        for piece in pieces:
            piece_start = (cursor - piece.length_cm) if reversed_fill else cursor
            piece_shapes.append(
                _piece_polygons(usable_area, strategy, band_bounds, piece_start, piece.length_cm)
            )
            cursor = cursor - piece.length_cm if reversed_fill else cursor + piece.length_cm
        segments[geometry_index] = RowSegment(
            interval=geometry.interval, pieces=pieces, piece_shapes=piece_shapes
        )
    return Row(index=row_index, segments=[segment for segment in segments if segment is not None])


def _row_offcut_cm(row: Row, plank: Plank, reversed_fill: bool) -> float | None:
    if not row.segments:
        return None
    last_processed_segment = row.segments[0] if reversed_fill else row.segments[-1]
    if not last_processed_segment.pieces:
        return None
    last_piece = last_processed_segment.pieces[-1]
    if last_piece.is_full:
        return None
    return plank.length_cm - last_piece.length_cm


def _door_bridge(
    points: tuple[Point, ...], segment: WallSegment, index: int, edge_gap_cm: float
) -> Polygon | None:
    if not segment.is_door or segment.door_thickness_cm <= 0:
        return None
    start, end = points[index], points[index + 1]
    dx, dy = end.x - start.x, end.y - start.y
    length = math.hypot(dx, dy)
    if length == 0:
        return None
    sign = -1.0 if polygon_signed_area(points) > 0 else 1.0
    nx, ny = sign * (-dy / length), sign * (dx / length)
    inner_start = (start.x - nx * edge_gap_cm, start.y - ny * edge_gap_cm)
    inner_end = (end.x - nx * edge_gap_cm, end.y - ny * edge_gap_cm)
    outer_end = (end.x + nx * segment.door_thickness_cm, end.y + ny * segment.door_thickness_cm)
    outer_start = (
        start.x + nx * segment.door_thickness_cm,
        start.y + ny * segment.door_thickness_cm,
    )
    return Polygon([inner_start, inner_end, outer_end, outer_start])


def _usable_area(
    zone: Zone, plank: Plank, obstacles: tuple[Obstacle, ...]
) -> BaseGeometry:
    edge_gap_cm = plank.min_edge_gap_mm / 10.0
    polygon_points = zone.polygon().points
    zone_polygon = Polygon(polygon_points)
    usable_area: BaseGeometry = zone_polygon.buffer(-edge_gap_cm)
    for index, segment in enumerate(zone.segments):
        bridge = _door_bridge(polygon_points, segment, index, edge_gap_cm)
        if bridge is not None:
            usable_area = usable_area.union(bridge)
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


def _row_segments_geometry(
    row_index: int,
    usable_area: BaseGeometry,
    strategy: LayoutStrategy,
    band_bounds: tuple[float, float],
) -> list[_SegmentGeometry]:
    minx, miny, maxx, maxy = usable_area.bounds
    band_start, band_end = band_bounds
    if _row_advance_is_horizontal(strategy):
        band = box(band_start, miny - _BAND_MARGIN_CM, band_end, maxy + _BAND_MARGIN_CM)
        axis_is_x = False
    else:
        band = box(minx - _BAND_MARGIN_CM, band_start, maxx + _BAND_MARGIN_CM, band_end)
        axis_is_x = True

    intersection = band.intersection(usable_area)
    geometries = []
    for polygon in _as_polygons(intersection):
        bounds = polygon.bounds
        interval = (bounds[0], bounds[2]) if axis_is_x else (bounds[1], bounds[3])
        geometries.append(_SegmentGeometry(interval=interval))
    geometries.sort(key=lambda geometry: geometry.interval)
    return geometries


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

    def validate_joint_offsets(self) -> list[JointConflict]:
        min_gap_cm = self.plank.min_joint_offset_fraction * self.plank.length_cm
        reversed_fill = _plank_axis_is_reversed(self.strategy)
        conflicts: list[JointConflict] = []
        for row_a, row_b in zip(self.rows, self.rows[1:]):
            joints_a = _interior_joint_positions(row_a, reversed_fill)
            joints_b = _interior_joint_positions(row_b, reversed_fill)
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


def _interior_joint_positions(row: Row, reversed_fill: bool) -> list[float]:
    positions: list[float] = []
    for segment in row.segments:
        start, end = segment.interval
        cursor = end if reversed_fill else start
        for piece in segment.pieces[:-1]:
            cursor = cursor - piece.length_cm if reversed_fill else cursor + piece.length_cm
            positions.append(cursor)
    return positions


def row_axis_origin_cm(
    zone: Zone, plank: Plank, strategy: LayoutStrategy, obstacles: tuple[Obstacle, ...] = ()
) -> float:
    usable_area = _usable_area(zone, plank, obstacles)
    origin, _ = _row_axis_origin_and_sign(strategy, usable_area)
    return origin


def build_cutting_plan(
    zone: Zone,
    strategy: LayoutStrategy,
    plank: Plank,
    obstacles: tuple[Obstacle, ...] = (),
    axis_origin_override: float | None = None,
) -> CuttingPlan:
    usable_area = _usable_area(zone, plank, obstacles)
    minx, miny, maxx, maxy = usable_area.bounds
    natural_origin, step_sign = _row_axis_origin_and_sign(strategy, usable_area)
    low, high = (minx, maxx) if _row_advance_is_horizontal(strategy) else (miny, maxy)
    far_edge = high if step_sign > 0 else low
    axis_origin = natural_origin if axis_origin_override is None else axis_origin_override
    extent_cm = abs(axis_origin - far_edge)
    layout = _row_layout(extent_cm, plank.width_cm)
    reversed_fill = _plank_axis_is_reversed(strategy)

    rows: list[Row] = []
    previous_offcut_cm: float | None = None
    previous_joints: list[float] = []
    for row_index in range(layout.total_rows):
        band_bounds = _row_band_bounds_cm(row_index, axis_origin, step_sign, plank.width_cm, layout)
        geometries = _row_segments_geometry(row_index, usable_area, strategy, band_bounds)
        row = _build_row(
            row_index,
            geometries,
            plank,
            previous_offcut_cm,
            previous_joints,
            usable_area,
            strategy,
            band_bounds,
            reversed_fill,
        )
        rows.append(row)
        previous_offcut_cm = _row_offcut_cm(row, plank, reversed_fill)
        previous_joints = _interior_joint_positions(row, reversed_fill)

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
    )
