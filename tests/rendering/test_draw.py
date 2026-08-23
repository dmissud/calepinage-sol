import pygame
import pytest

from domain.cutting_plan import CuttingPlan, PlankPiece, Row, RowSegment
from domain.directions import Direction, Turn
from domain.layout import EstOuestLayoutStrategy, NordSudLayoutStrategy, TransitionLine
from domain.plank import Plank
from domain.room import DoorAnchor, Point, PolygonResult, WallSegment, Zone
from rendering.draw import (
    COLOR_PIECE_ENTIERE,
    PlacedPiece,
    compute_placed_pieces,
    draw_legend,
    draw_plank_piece,
    draw_room,
    draw_transition_line,
)
from rendering.view import ViewTransform


def _zone() -> Zone:
    return Zone(
        label="piece",
        start_direction=Direction.EST,
        segments=(WallSegment(label="a", turn=Turn.DROITE, length_cm=300.0),),
        anchor=DoorAnchor(wall_label="porte", centered_on_opening=True),
    )


def _plank() -> Plank:
    return Plank(90.0, 100.0, 8.0, 0.0, 0.333)


def test_compute_placed_pieces_pose_verticalement_en_nord_sud() -> None:
    row = Row(
        index=1,
        segments=[
            RowSegment(
                interval=(0.0, 190.0),
                pieces=[
                    PlankPiece(90.0, True, False),
                    PlankPiece(100.0, False, False),
                ],
                width_interval=(-200.0, -100.0),
            )
        ],
    )
    plan = CuttingPlan(
        zone=_zone(),
        strategy=NordSudLayoutStrategy(),
        plank=_plank(),
        rows=[row],
        full_planks_count=1,
        waste_margin_percent=0.0,
    )

    placed = compute_placed_pieces(plan)

    assert placed == [
        PlacedPiece(piece=row.segments[0].pieces[0], rect_cm=(-200.0, 0.0, 100.0, 90.0)),
        PlacedPiece(piece=row.segments[0].pieces[1], rect_cm=(-200.0, 90.0, 100.0, 100.0)),
    ]


def test_compute_placed_pieces_pose_horizontalement_en_est_ouest() -> None:
    row = Row(
        index=0,
        segments=[
            RowSegment(
                interval=(0.0, 90.0),
                pieces=[PlankPiece(90.0, True, False)],
                width_interval=(-50.0, 50.0),
            )
        ],
    )
    plan = CuttingPlan(
        zone=_zone(),
        strategy=EstOuestLayoutStrategy(),
        plank=_plank(),
        rows=[row],
        full_planks_count=1,
        waste_margin_percent=0.0,
    )

    placed = compute_placed_pieces(plan)

    assert placed == [
        PlacedPiece(piece=row.segments[0].pieces[0], rect_cm=(0.0, -50.0, 90.0, 100.0)),
    ]


def test_compute_placed_pieces_reduit_l_epaisseur_de_la_derniere_rangee_decoupee() -> None:
    row = Row(
        index=3,
        segments=[
            RowSegment(
                interval=(0.0, 90.0),
                pieces=[PlankPiece(90.0, True, False)],
                width_interval=(300.0, 330.0),
            )
        ],
    )
    plan = CuttingPlan(
        zone=_zone(),
        strategy=NordSudLayoutStrategy(),
        plank=_plank(),
        rows=[row],
        full_planks_count=1,
        waste_margin_percent=0.0,
    )

    placed = compute_placed_pieces(plan)

    assert placed == [
        PlacedPiece(piece=row.segments[0].pieces[0], rect_cm=(300.0, 0.0, 30.0, 90.0)),
    ]


def test_draw_room_dessine_le_contour() -> None:
    surface = pygame.Surface((100, 100))
    surface.fill((0, 0, 0))
    polygon = PolygonResult(
        points=(Point(0.0, 0.0), Point(50.0, 0.0), Point(50.0, 50.0), Point(0.0, 50.0), Point(0.0, 0.0)),
        closure_gap_cm=0.0,
        is_closed=True,
    )
    view = ViewTransform(scale_px_per_cm=1.0, offset_px=(10.0, 90.0))

    draw_room(surface, polygon, view)

    pixel = surface.get_at((35, 90))
    assert (pixel.r, pixel.g, pixel.b) != (0, 0, 0)


def test_draw_plank_piece_remplit_le_rectangle() -> None:
    surface = pygame.Surface((100, 100))
    surface.fill((0, 0, 0))
    placed = PlacedPiece(
        piece=PlankPiece(50.0, True, False), rect_cm=(0.0, 0.0, 20.0, 50.0)
    )
    view = ViewTransform(scale_px_per_cm=1.0, offset_px=(0.0, 50.0))

    draw_plank_piece(surface, placed, view, COLOR_PIECE_ENTIERE)

    pixel = surface.get_at((10, 25))
    assert (pixel.r, pixel.g, pixel.b) == COLOR_PIECE_ENTIERE


def test_draw_transition_line_relie_les_deux_points() -> None:
    surface = pygame.Surface((100, 100))
    surface.fill((0, 0, 0))
    transition = TransitionLine(
        point_a=Point(0.0, 0.0),
        point_b=Point(50.0, 0.0),
        zone_a=_zone(),
        zone_b=_zone(),
    )
    view = ViewTransform(scale_px_per_cm=1.0, offset_px=(0.0, 50.0))

    draw_transition_line(surface, transition, view)

    pixel = surface.get_at((25, 50))
    assert (pixel.r, pixel.g, pixel.b) != (0, 0, 0)


def test_draw_legend_dessine_un_panneau_visible() -> None:
    pygame.font.init()
    surface = pygame.Surface((300, 300))
    surface.fill((0, 0, 0))
    font = pygame.font.SysFont(None, 20)

    draw_legend(surface, font, "1 : Nord-Sud pour tout")

    top_right = surface.get_at((surface.get_width() - 15, 15))
    assert (top_right.r, top_right.g, top_right.b) != (0, 0, 0)
    top_left = surface.get_at((15, 15))
    assert (top_left.r, top_left.g, top_left.b) == (0, 0, 0)
