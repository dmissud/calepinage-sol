import math
from typing import NamedTuple

import pygame

from domain.cutting_plan import CuttingPlan, PlankPiece
from domain.layout import TransitionLine
from domain.room import Point, PolygonResult, WallSegment
from rendering.view import ViewTransform

COLOR_PIECE_ENTIERE = (222, 184, 135)
COLOR_PIECE_COUPEE = (188, 143, 143)
COLOR_PIECE_CHUTE_REUTILISEE = (152, 205, 152)
COLOR_ROOM_OUTLINE = (40, 40, 40)
COLOR_PIECE_OUTLINE = (60, 60, 60)
COLOR_TRANSITION_LINE = (220, 120, 40)
COLOR_LEGEND_BACKGROUND = (255, 255, 255)
COLOR_LEGEND_TEXT = (20, 20, 20)
COLOR_ROW_LABEL_BACKGROUND = (255, 255, 255)
COLOR_ROW_LABEL_TEXT = (20, 20, 20)
COLOR_MEASUREMENT_TEXT = (20, 20, 20)
COLOR_MEASUREMENT_BACKGROUND = (255, 255, 255)
COLOR_MEASUREMENT_LINE = (120, 120, 120)

_BASE36_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_MEASUREMENT_OFFSET_PX = 28
_MEASUREMENT_PROBE_CM = 1.0

_LEGEND_MARGIN_PX = 10
_LEGEND_LINE_HEIGHT_PX = 20
_LEGEND_SWATCH_SIZE_PX = 14
_LEGEND_COLOR_ITEMS = (
    ("Lame entière", COLOR_PIECE_ENTIERE),
    ("Lame coupée", COLOR_PIECE_COUPEE),
    ("Chute réutilisée", COLOR_PIECE_CHUTE_REUTILISEE),
    ("Ligne de transition", COLOR_TRANSITION_LINE),
)


class PlacedPiece(NamedTuple):
    piece: PlankPiece
    shapes_cm: list[tuple[tuple[float, float], ...]]


def piece_dimensions_cm(placed: PlacedPiece) -> tuple[float, float]:
    xs = [x for shape in placed.shapes_cm for x, y in shape]
    ys = [y for shape in placed.shapes_cm for x, y in shape]
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    length_cm = placed.piece.length_cm
    width_cm = span_y if abs(span_x - length_cm) < abs(span_y - length_cm) else span_x
    return length_cm, width_cm


def piece_color(piece: PlankPiece) -> tuple[int, int, int]:
    if piece.is_offcut_reused:
        return COLOR_PIECE_CHUTE_REUTILISEE
    if piece.is_full:
        return COLOR_PIECE_ENTIERE
    return COLOR_PIECE_COUPEE


def compute_placed_pieces(plan: CuttingPlan) -> list[PlacedPiece]:
    placed: list[PlacedPiece] = []
    for row in plan.rows:
        for segment in row.segments:
            for piece, shapes in zip(segment.pieces, segment.piece_shapes):
                placed.append(PlacedPiece(piece=piece, shapes_cm=shapes))
    return placed


def draw_room(surface: pygame.Surface, polygon: PolygonResult, view: ViewTransform) -> None:
    screen_points = [view.world_to_screen(point) for point in polygon.points]
    pygame.draw.polygon(surface, COLOR_ROOM_OUTLINE, screen_points, width=2)


def draw_legend(
    surface: pygame.Surface,
    font: pygame.font.Font,
    mode_description: str,
    full_planks_count: int,
) -> None:
    items: list[tuple[str, tuple[int, int, int] | None]] = [
        (mode_description, None),
        (f"Lames entières : {full_planks_count}", None),
    ]
    items.extend(_LEGEND_COLOR_ITEMS)
    text_surfaces = [font.render(text, True, COLOR_LEGEND_TEXT) for text, _ in items]

    width = (
        max(text.get_width() for text in text_surfaces)
        + _LEGEND_SWATCH_SIZE_PX
        + _LEGEND_MARGIN_PX * 3
    )
    height = _LEGEND_MARGIN_PX * 2 + len(items) * _LEGEND_LINE_HEIGHT_PX
    panel = pygame.Rect(
        surface.get_width() - width - _LEGEND_MARGIN_PX, _LEGEND_MARGIN_PX, width, height
    )
    pygame.draw.rect(surface, COLOR_LEGEND_BACKGROUND, panel)
    pygame.draw.rect(surface, COLOR_ROOM_OUTLINE, panel, width=1)

    y = panel.top + _LEGEND_MARGIN_PX
    for (_, color), text_surface in zip(items, text_surfaces):
        x = panel.left + _LEGEND_MARGIN_PX
        if color is not None:
            swatch = pygame.Rect(x, y + 2, _LEGEND_SWATCH_SIZE_PX, _LEGEND_SWATCH_SIZE_PX)
            pygame.draw.rect(surface, color, swatch)
            x += _LEGEND_SWATCH_SIZE_PX + _LEGEND_MARGIN_PX
        surface.blit(text_surface, (x, y))
        y += _LEGEND_LINE_HEIGHT_PX


def draw_transition_line(
    surface: pygame.Surface, transition: TransitionLine, view: ViewTransform
) -> None:
    pygame.draw.line(
        surface,
        COLOR_TRANSITION_LINE,
        view.world_to_screen(transition.point_a),
        view.world_to_screen(transition.point_b),
        width=4,
    )


def draw_plank_piece(
    surface: pygame.Surface,
    placed: PlacedPiece,
    view: ViewTransform,
    color: tuple[int, int, int],
) -> None:
    for shape in placed.shapes_cm:
        screen_points = [view.world_to_screen(Point(x, y)) for x, y in shape]
        pygame.draw.polygon(surface, color, screen_points)
        pygame.draw.polygon(surface, COLOR_PIECE_OUTLINE, screen_points, width=1)


def row_label(index: int) -> str:
    if index == 0:
        return "0"
    digits = []
    n = index
    while n > 0:
        digits.append(_BASE36_ALPHABET[n % 36])
        n //= 36
    return "".join(reversed(digits))


def draw_row_label(
    surface: pygame.Surface,
    font: pygame.font.Font,
    label: str,
    position_cm: Point,
    view: ViewTransform,
) -> None:
    text = font.render(label, True, COLOR_ROW_LABEL_TEXT, COLOR_ROW_LABEL_BACKGROUND)
    screen_pos = view.world_to_screen(position_cm)
    rect = text.get_rect(center=(round(screen_pos[0]), round(screen_pos[1])))
    surface.blit(text, rect)


def _polygon_signed_area(points: tuple[Point, ...]) -> float:
    total = 0.0
    for i in range(len(points) - 1):
        total += points[i].x * points[i + 1].y - points[i + 1].x * points[i].y
    return total / 2.0


def draw_wall_measurements(
    surface: pygame.Surface,
    polygon: PolygonResult,
    segments: tuple[WallSegment, ...],
    view: ViewTransform,
    font: pygame.font.Font,
) -> None:
    # exterior is 90° clockwise from the wall direction for a clockwise-wound
    # polygon (negative signed area) and 90° counter-clockwise otherwise —
    # different zones (e.g. an annex built by Zone.rectangular_annex) aren't
    # guaranteed to share the main room's winding.
    orientation_sign = -1.0 if _polygon_signed_area(polygon.points) > 0 else 1.0

    for index, segment in enumerate(segments):
        start = polygon.points[index]
        end = polygon.points[index + 1]
        dx, dy = end.x - start.x, end.y - start.y
        wall_length_cm = math.hypot(dx, dy)
        if wall_length_cm == 0:
            continue
        midpoint = Point((start.x + end.x) / 2, (start.y + end.y) / 2)
        exterior_probe = Point(
            midpoint.x + orientation_sign * (-dy / wall_length_cm) * _MEASUREMENT_PROBE_CM,
            midpoint.y + orientation_sign * (dx / wall_length_cm) * _MEASUREMENT_PROBE_CM,
        )

        mid_screen = view.world_to_screen(midpoint)
        probe_screen = view.world_to_screen(exterior_probe)
        ndx = probe_screen[0] - mid_screen[0]
        ndy = probe_screen[1] - mid_screen[1]
        norm_px = math.hypot(ndx, ndy)
        if norm_px == 0:
            continue
        label_pos = (
            mid_screen[0] + ndx / norm_px * _MEASUREMENT_OFFSET_PX,
            mid_screen[1] + ndy / norm_px * _MEASUREMENT_OFFSET_PX,
        )

        pygame.draw.line(surface, COLOR_MEASUREMENT_LINE, mid_screen, label_pos, width=1)

        label = f"{segment.length_cm:.0f} cm"
        text = font.render(label, True, COLOR_MEASUREMENT_TEXT, COLOR_MEASUREMENT_BACKGROUND)
        rect = text.get_rect(center=(round(label_pos[0]), round(label_pos[1])))
        surface.blit(text, rect)
