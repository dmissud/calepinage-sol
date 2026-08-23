import pytest

from domain.room import (
    AnnexDirection,
    DoorAnchor,
    Obstacle,
    Point,
    Room,
    RoomDoesNotCloseError,
    WallSegment,
    Zone,
    polygon_signed_area,
)
from domain.directions import Direction, Turn


def test_polygon_signed_area_positive_pour_un_contour_antihoraire() -> None:
    points = (Point(0.0, 0.0), Point(10.0, 0.0), Point(10.0, 10.0), Point(0.0, 10.0), Point(0.0, 0.0))

    assert polygon_signed_area(points) > 0


def test_polygon_signed_area_negative_pour_un_contour_horaire() -> None:
    points = (Point(0.0, 0.0), Point(0.0, 10.0), Point(10.0, 10.0), Point(10.0, 0.0), Point(0.0, 0.0))

    assert polygon_signed_area(points) < 0


def test_wall_segment_expose_ses_attributs() -> None:
    segment = WallSegment(label="mur1", turn=Turn.DROITE, length_cm=300.0)

    assert segment.label == "mur1"
    assert segment.turn == Turn.DROITE
    assert segment.length_cm == 300.0
    assert segment.is_door is False
    assert segment.door_thickness_cm == 0.0


def test_wall_segment_porte_expose_son_epaisseur() -> None:
    segment = WallSegment(
        label="porte", turn=Turn.AUCUN, length_cm=79.0, is_door=True, door_thickness_cm=7.0
    )

    assert segment.door_thickness_cm == 7.0


def _carre_ferme() -> Room:
    return Room(
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="nord", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="est", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="sud", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="ouest", turn=Turn.DROITE, length_cm=300.0),
        ),
    )


def test_polygon_d_un_carre_parfaitement_ferme() -> None:
    result = _carre_ferme().polygon()

    assert result.is_closed is True
    assert result.closure_gap_cm == 0.0
    assert result.points == (
        Point(0.0, 0.0),
        Point(0.0, -300.0),
        Point(-300.0, -300.0),
        Point(-300.0, 0.0),
        Point(0.0, 0.0),
    )


def test_polygon_avec_ecart_sous_le_seuil_ne_leve_pas_d_erreur() -> None:
    room = Room(
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="nord", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="est", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="sud", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="ouest", turn=Turn.DROITE, length_cm=310.0),
        ),
    )

    result = room.polygon(closure_tolerance_cm=15.0)

    assert result.is_closed is True
    assert result.closure_gap_cm == pytest.approx(10.0)


def test_polygon_avec_ecart_au_dela_du_seuil_leve_une_erreur() -> None:
    room = Room(
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="nord", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="est", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="sud", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="ouest", turn=Turn.DROITE, length_cm=320.0),
        ),
    )

    with pytest.raises(RoomDoesNotCloseError):
        room.polygon(closure_tolerance_cm=15.0)


def test_find_wall_retourne_le_segment_correspondant() -> None:
    room = _carre_ferme()

    assert room.find_wall("sud").length_cm == 300.0


def test_find_wall_leve_key_error_si_label_absent() -> None:
    room = _carre_ferme()

    with pytest.raises(KeyError):
        room.find_wall("inexistant")


def test_door_anchor_expose_ses_attributs() -> None:
    anchor = DoorAnchor(wall_label="sud", centered_on_opening=True, opening_width_cm=90.0)

    assert anchor.wall_label == "sud"
    assert anchor.centered_on_opening is True
    assert anchor.opening_width_cm == 90.0


def test_obstacle_expose_ses_attributs() -> None:
    obstacle = Obstacle(origin_cm=Point(50.0, 50.0), width_cm=20.0, depth_cm=15.0)

    assert obstacle.origin_cm == Point(50.0, 50.0)
    assert obstacle.width_cm == 20.0
    assert obstacle.depth_cm == 15.0


def test_zone_polygon_part_de_son_origine_propre() -> None:
    anchor = DoorAnchor(wall_label="porte", centered_on_opening=True)
    zone = Zone(
        label="annexe",
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="a", turn=Turn.DROITE, length_cm=100.0),
            WallSegment(label="b", turn=Turn.DROITE, length_cm=50.0),
            WallSegment(label="c", turn=Turn.DROITE, length_cm=100.0),
            WallSegment(label="d", turn=Turn.DROITE, length_cm=50.0),
        ),
        anchor=anchor,
        origin_cm=Point(100.0, 100.0),
    )

    result = zone.polygon()

    assert result.points[0] == Point(100.0, 100.0)
    assert result.is_closed is True


def _piece_avec_porte_au_sud() -> Room:
    return Room(
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="nord", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="est", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="porte", turn=Turn.DROITE, length_cm=300.0, is_door=True),
            WallSegment(label="ouest", turn=Turn.DROITE, length_cm=300.0),
        ),
    )


def test_rectangular_annex_construit_un_rectangle_accole_a_l_exterieur() -> None:
    parent_room = _piece_avec_porte_au_sud()
    anchor = DoorAnchor(wall_label="porte", centered_on_opening=True)

    zone = Zone.rectangular_annex(
        label="Petite piece",
        anchor=anchor,
        width_cm=100.0,
        depth_cm=50.0,
        direction=AnnexDirection.PERPENDICULAIRE_EXTERIEUR,
        parent_room=parent_room,
    )

    result = zone.polygon()

    assert zone.label == "Petite piece"
    assert result.points == (
        Point(-300.0, -200.0),
        Point(-300.0, -100.0),
        Point(-350.0, -100.0),
        Point(-350.0, -200.0),
        Point(-300.0, -200.0),
    )


def test_rectangular_annex_recule_de_l_epaisseur_de_porte() -> None:
    # le seuil de porte est couvert par la pièce principale (côté opposé) :
    # l'annexe démarre plus loin du mur, exactement de cette épaisseur, pour
    # ne pas chevaucher la bande de seuil.
    parent_room = _piece_avec_porte_au_sud()
    anchor = DoorAnchor(wall_label="porte", centered_on_opening=True)

    zone = Zone.rectangular_annex(
        label="Petite piece",
        anchor=anchor,
        width_cm=100.0,
        depth_cm=50.0,
        direction=AnnexDirection.PERPENDICULAIRE_EXTERIEUR,
        parent_room=parent_room,
        door_thickness_cm=10.0,
    )

    result = zone.polygon()

    assert result.points == (
        Point(-310.0, -200.0),
        Point(-310.0, -100.0),
        Point(-360.0, -100.0),
        Point(-360.0, -200.0),
        Point(-310.0, -200.0),
    )
