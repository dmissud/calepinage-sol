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
