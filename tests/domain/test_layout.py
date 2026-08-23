from domain.directions import Direction, Turn
from domain.layout import (
    EstOuestLayoutStrategy,
    NordSudLayoutStrategy,
    TransitionLine,
    build_transition_line,
)
from domain.room import AnnexDirection, DoorAnchor, Point, Room, WallSegment, Zone


def test_nord_sud_pose_les_lames_selon_l_axe_nord_sud() -> None:
    strategy = NordSudLayoutStrategy()

    assert strategy.plank_axis_direction() == Direction.NORD
    assert strategy.row_advance_direction() == Direction.EST


def test_est_ouest_pose_les_lames_selon_l_axe_est_ouest() -> None:
    strategy = EstOuestLayoutStrategy()

    assert strategy.plank_axis_direction() == Direction.EST
    assert strategy.row_advance_direction() == Direction.NORD


def _zone(label: str) -> Zone:
    anchor = DoorAnchor(wall_label="porte", centered_on_opening=True)
    return Zone(
        label=label,
        start_direction=Direction.EST,
        segments=(
            WallSegment(label=label, turn=Turn.DROITE, length_cm=100.0),
        ),
        anchor=anchor,
    )


def test_transition_line_expose_ses_attributs() -> None:
    zone_a = _zone("a")
    zone_b = _zone("b")

    transition = TransitionLine(
        point_a=Point(0.0, 0.0),
        point_b=Point(100.0, 0.0),
        zone_a=zone_a,
        zone_b=zone_b,
    )

    assert transition.point_a == Point(0.0, 0.0)
    assert transition.point_b == Point(100.0, 0.0)
    assert transition.zone_a is zone_a
    assert transition.zone_b is zone_b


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


def test_build_transition_line_situe_la_ligne_sur_le_mur_ancre() -> None:
    main_room = _piece_avec_porte_au_sud()
    zone_a = _zone("piece-principale")
    anchor = DoorAnchor(wall_label="porte", centered_on_opening=True)
    zone_b = Zone.rectangular_annex(
        label="annexe",
        anchor=anchor,
        width_cm=100.0,
        depth_cm=50.0,
        direction=AnnexDirection.PERPENDICULAIRE_EXTERIEUR,
        parent_room=main_room,
    )

    transition = build_transition_line(zone_a=zone_a, zone_b=zone_b, parent_room=main_room)

    assert transition.point_a == Point(-300.0, -300.0)
    assert transition.point_b == Point(-300.0, 0.0)
    assert transition.zone_a is zone_a
    assert transition.zone_b is zone_b
