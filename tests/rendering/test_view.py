import pytest

from domain.room import Point
from rendering.view import ViewTransform


def test_world_to_screen_applique_l_echelle_et_le_pan() -> None:
    view = ViewTransform(scale_px_per_cm=2.0, offset_px=(10.0, 20.0))

    assert view.world_to_screen(Point(5.0, 3.0)) == (20.0, 14.0)


def test_world_to_screen_inverse_l_axe_y_pour_l_ecran() -> None:
    view = ViewTransform(scale_px_per_cm=1.0, offset_px=(0.0, 0.0))

    assert view.world_to_screen(Point(0.0, 10.0)) == (0.0, -10.0)


def test_screen_to_world_est_l_inverse_de_world_to_screen() -> None:
    view = ViewTransform(scale_px_per_cm=3.5, offset_px=(42.0, -17.0))
    point = Point(123.0, -45.0)

    screen = view.world_to_screen(point)
    back = view.screen_to_world(screen)

    assert back.x == pytest.approx(point.x)
    assert back.y == pytest.approx(point.y)


def test_panned_deplace_l_offset_sans_changer_l_echelle() -> None:
    view = ViewTransform(scale_px_per_cm=2.0, offset_px=(10.0, 20.0))

    panned = view.panned(dx_px=5.0, dy_px=-3.0)

    assert panned.scale_px_per_cm == 2.0
    assert panned.offset_px == (15.0, 17.0)


def test_zoomed_at_garde_le_point_ecran_fixe_dans_le_monde() -> None:
    view = ViewTransform(scale_px_per_cm=1.0, offset_px=(0.0, 0.0))
    cursor = (100.0, 80.0)
    world_before = view.screen_to_world(cursor)

    zoomed = view.zoomed_at(cursor, factor=2.0)

    assert zoomed.scale_px_per_cm == 2.0
    world_after = zoomed.screen_to_world(cursor)
    assert world_after.x == pytest.approx(world_before.x)
    assert world_after.y == pytest.approx(world_before.y)
