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
    draw_row_label,
    draw_transition_line,
    draw_wall_measurements,
    piece_dimensions_cm,
    row_label,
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


def test_compute_placed_pieces_associe_chaque_piece_a_sa_forme() -> None:
    piece_a = PlankPiece(90.0, True, False)
    piece_b = PlankPiece(100.0, False, False)
    shape_a = ((-200.0, 0.0), (-100.0, 0.0), (-100.0, 90.0), (-200.0, 90.0))
    shape_b = ((-200.0, 90.0), (-100.0, 90.0), (-100.0, 190.0), (-200.0, 190.0))
    row = Row(
        index=1,
        segments=[
            RowSegment(
                interval=(0.0, 190.0),
                pieces=[piece_a, piece_b],
                piece_shapes=[[shape_a], [shape_b]],
            )
        ],
    )
    plan = CuttingPlan(
        zone=_zone(),
        strategy=NordSudLayoutStrategy(),
        plank=_plank(),
        rows=[row],
        full_planks_count=1,
        total_planks_used=1,
        waste_margin_percent=0.0,
    )

    placed = compute_placed_pieces(plan)

    assert placed == [
        PlacedPiece(piece=piece_a, shapes_cm=[shape_a]),
        PlacedPiece(piece=piece_b, shapes_cm=[shape_b]),
    ]


def test_compute_placed_pieces_gere_une_piece_avec_plusieurs_formes() -> None:
    piece = PlankPiece(90.0, True, False)
    shape_1 = ((0.0, 0.0), (30.0, 0.0), (30.0, 19.3), (0.0, 19.3))
    shape_2 = ((60.0, 0.0), (90.0, 0.0), (90.0, 19.3), (60.0, 19.3))
    row = Row(
        index=0,
        segments=[
            RowSegment(interval=(0.0, 90.0), pieces=[piece], piece_shapes=[[shape_1, shape_2]])
        ],
    )
    plan = CuttingPlan(
        zone=_zone(),
        strategy=EstOuestLayoutStrategy(),
        plank=_plank(),
        rows=[row],
        full_planks_count=1,
        total_planks_used=1,
        waste_margin_percent=0.0,
    )

    placed = compute_placed_pieces(plan)

    assert placed == [PlacedPiece(piece=piece, shapes_cm=[shape_1, shape_2])]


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
    shape = ((0.0, 0.0), (20.0, 0.0), (20.0, 50.0), (0.0, 50.0))
    placed = PlacedPiece(piece=PlankPiece(50.0, True, False), shapes_cm=[shape])
    view = ViewTransform(scale_px_per_cm=1.0, offset_px=(0.0, 50.0))

    draw_plank_piece(surface, placed, view, COLOR_PIECE_ENTIERE)

    pixel = surface.get_at((10, 25))
    assert (pixel.r, pixel.g, pixel.b) == COLOR_PIECE_ENTIERE


def test_piece_dimensions_cm_lame_verticale_nord_sud() -> None:
    shape = ((0.0, 0.0), (19.3, 0.0), (19.3, 129.1), (0.0, 129.1))
    placed = PlacedPiece(piece=PlankPiece(129.1, True, False), shapes_cm=[shape])

    length, width = piece_dimensions_cm(placed)

    assert length == pytest.approx(129.1)
    assert width == pytest.approx(19.3)


def test_piece_dimensions_cm_lame_horizontale_est_ouest() -> None:
    shape = ((0.0, 0.0), (129.1, 0.0), (129.1, 19.3), (0.0, 19.3))
    placed = PlacedPiece(piece=PlankPiece(129.1, True, False), shapes_cm=[shape])

    length, width = piece_dimensions_cm(placed)

    assert length == pytest.approx(129.1)
    assert width == pytest.approx(19.3)


def test_piece_dimensions_cm_utilise_toutes_les_formes_d_une_piece_coupee_en_deux() -> None:
    shape_a = ((0.0, 0.0), (30.0, 0.0), (30.0, 19.3), (0.0, 19.3))
    shape_b = ((60.0, 0.0), (90.0, 0.0), (90.0, 19.3), (60.0, 19.3))
    placed = PlacedPiece(piece=PlankPiece(90.0, True, False), shapes_cm=[shape_a, shape_b])

    length, width = piece_dimensions_cm(placed)

    assert length == pytest.approx(90.0)
    assert width == pytest.approx(19.3)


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


def test_row_label_chiffres_de_0_a_9() -> None:
    assert [row_label(i) for i in range(10)] == [str(i) for i in range(10)]


def test_row_label_lettres_de_10_a_35() -> None:
    assert row_label(10) == "A"
    assert row_label(35) == "Z"


def test_row_label_reprend_a_deux_caracteres_apres_z() -> None:
    assert row_label(36) == "10"
    assert row_label(44) == "18"


def test_draw_row_label_dessine_un_texte_visible() -> None:
    pygame.font.init()
    surface = pygame.Surface((100, 100))
    surface.fill((0, 0, 0))
    font = pygame.font.SysFont(None, 20)
    view = ViewTransform(scale_px_per_cm=1.0, offset_px=(0.0, 0.0))

    draw_row_label(surface, font, "A", Point(50.0, -50.0), view)

    region = pygame.Rect(35, 35, 30, 30)
    colored_pixels = [
        surface.get_at((x, y))
        for x in range(region.left, region.right)
        for y in range(region.top, region.bottom)
        if (surface.get_at((x, y)).r, surface.get_at((x, y)).g, surface.get_at((x, y)).b)
        != (0, 0, 0)
    ]
    assert len(colored_pixels) > 0


def _carre_cw() -> PolygonResult:
    return PolygonResult(
        points=(
            Point(0.0, 0.0),
            Point(0.0, -50.0),
            Point(-50.0, -50.0),
            Point(-50.0, 0.0),
            Point(0.0, 0.0),
        ),
        closure_gap_cm=0.0,
        is_closed=True,
    )


def _carre_segments() -> tuple[WallSegment, ...]:
    return (
        WallSegment(label="a", turn=Turn.DROITE, length_cm=50.0),
        WallSegment(label="b", turn=Turn.DROITE, length_cm=50.0),
        WallSegment(label="c", turn=Turn.DROITE, length_cm=50.0),
        WallSegment(label="d", turn=Turn.DROITE, length_cm=50.0),
    )


def test_draw_wall_measurements_place_la_cote_a_l_exterieur_sens_horaire() -> None:
    pygame.font.init()
    surface = pygame.Surface((150, 150))
    surface.fill((0, 0, 0))
    font = pygame.font.SysFont(None, 20)
    view = ViewTransform(scale_px_per_cm=1.0, offset_px=(60.0, 70.0))

    draw_wall_measurements(surface, _carre_cw(), _carre_segments(), view, font)

    def colored(x: int, y: int) -> bool:
        pixel = surface.get_at((x, y))
        return (pixel.r, pixel.g, pixel.b) != (0, 0, 0)

    # the room sits at x <= 0; the first wall's cote must land outside, at x > 0
    assert colored(88, 95)
    assert not colored(30, 95)


def test_draw_wall_measurements_place_la_cote_a_l_exterieur_sens_antihoraire() -> None:
    pygame.font.init()
    surface = pygame.Surface((150, 150))
    surface.fill((0, 0, 0))
    font = pygame.font.SysFont(None, 20)
    points = tuple(reversed(_carre_cw().points))
    polygon = PolygonResult(points=points, closure_gap_cm=0.0, is_closed=True)
    view = ViewTransform(scale_px_per_cm=1.0, offset_px=(60.0, 70.0))

    draw_wall_measurements(surface, polygon, _carre_segments(), view, font)

    def colored(x: int, y: int) -> bool:
        pixel = surface.get_at((x, y))
        return (pixel.r, pixel.g, pixel.b) != (0, 0, 0)

    # the room sits at y <= 0; the first wall (now reversed) must place its
    # cote outside, at y < 70 (north/up), not inside at y > 70
    assert colored(35, 42)
    assert not colored(35, 100)


def test_draw_legend_dessine_un_panneau_visible() -> None:
    pygame.font.init()
    surface = pygame.Surface((300, 300))
    surface.fill((0, 0, 0))
    font = pygame.font.SysFont(None, 20)

    draw_legend(surface, font, "1 : Nord-Sud pour tout", total_planks_used=42)

    top_right = surface.get_at((surface.get_width() - 15, 15))
    assert (top_right.r, top_right.g, top_right.b) != (0, 0, 0)
    top_left = surface.get_at((15, 15))
    assert (top_left.r, top_left.g, top_left.b) == (0, 0, 0)


def test_draw_legend_avec_le_detail_par_piece_agrandit_le_panneau() -> None:
    pygame.font.init()
    surface = pygame.Surface((300, 300))
    surface.fill((0, 0, 0))
    font = pygame.font.SysFont(None, 20)

    draw_legend(
        surface,
        font,
        "1 : Nord-Sud pour tout",
        total_planks_used=42,
        per_zone_counts=(("Pièce principale", 30), ("Petite piece", 12)),
    )

    below_panel_sans_detail = surface.get_at((surface.get_width() - 15, 155))
    assert (below_panel_sans_detail.r, below_panel_sans_detail.g, below_panel_sans_detail.b) != (
        0,
        0,
        0,
    )
