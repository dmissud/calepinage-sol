from typing import NamedTuple

import pygame

from domain.cutting_plan import CuttingPlan, PlankPiece
from domain.directions import Direction
from domain.layout import TransitionLine
from domain.room import Point, PolygonResult
from rendering.view import ViewTransform

COLOR_PIECE_ENTIERE = (222, 184, 135)
COLOR_PIECE_COUPEE = (188, 143, 143)
COLOR_PIECE_CHUTE_REUTILISEE = (152, 205, 152)
COLOR_ROOM_OUTLINE = (40, 40, 40)
COLOR_PIECE_OUTLINE = (60, 60, 60)
COLOR_TRANSITION_LINE = (220, 120, 40)
COLOR_LEGEND_BACKGROUND = (255, 255, 255)
COLOR_LEGEND_TEXT = (20, 20, 20)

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
    rect_cm: tuple[float, float, float, float]


def piece_color(piece: PlankPiece) -> tuple[int, int, int]:
    if piece.is_offcut_reused:
        return COLOR_PIECE_CHUTE_REUTILISEE
    if piece.is_full:
        return COLOR_PIECE_ENTIERE
    return COLOR_PIECE_COUPEE


def compute_placed_pieces(plan: CuttingPlan) -> list[PlacedPiece]:
    axis_is_vertical = plan.strategy.plank_axis_direction() in (Direction.NORD, Direction.SUD)
    placed: list[PlacedPiece] = []
    for row in plan.rows:
        band_start = plan.row_axis_origin_cm + row.index * plan.plank.width_cm
        band_width = plan.plank.width_cm
        for segment in row.segments:
            cursor = segment.interval[0]
            for piece in segment.pieces:
                rect_cm = (
                    (band_start, cursor, band_width, piece.length_cm)
                    if axis_is_vertical
                    else (cursor, band_start, piece.length_cm, band_width)
                )
                placed.append(PlacedPiece(piece=piece, rect_cm=rect_cm))
                cursor += piece.length_cm
    return placed


def draw_room(surface: pygame.Surface, polygon: PolygonResult, view: ViewTransform) -> None:
    screen_points = [view.world_to_screen(point) for point in polygon.points]
    pygame.draw.polygon(surface, COLOR_ROOM_OUTLINE, screen_points, width=2)


def draw_legend(
    surface: pygame.Surface, font: pygame.font.Font, mode_description: str
) -> None:
    items: list[tuple[str, tuple[int, int, int] | None]] = [(mode_description, None)]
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
    x, y, width, height = placed.rect_cm
    corner_a = view.world_to_screen(Point(x, y))
    corner_b = view.world_to_screen(Point(x + width, y + height))
    left = min(corner_a[0], corner_b[0])
    top = min(corner_a[1], corner_b[1])
    rect = pygame.Rect(
        left, top, abs(corner_b[0] - corner_a[0]), abs(corner_b[1] - corner_a[1])
    )
    pygame.draw.rect(surface, color, rect)
    pygame.draw.rect(surface, COLOR_PIECE_OUTLINE, rect, width=1)
