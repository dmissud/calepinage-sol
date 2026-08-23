import pytest

from domain.cutting_plan import (
    _MIN_ROW_WIDTH_CM,
    CuttingPlan,
    JointConflict,
    PlankPiece,
    Row,
    RowSegment,
    _choose_leading_piece,
    _enforce_minimum_piece_length,
    _fill_interval,
    _is_close_to_third_or_two_thirds,
    _piece_polygons,
    _plank_axis_is_reversed,
    _row_axis_origin_and_sign,
    _row_band_bounds_cm,
    _row_layout,
    _row_segments_geometry,
    _usable_area,
    build_cutting_plan,
)
from domain.directions import Direction, Turn
from domain.layout import EstOuestLayoutStrategy, NordSudLayoutStrategy
from domain.plank import Plank
from domain.room import DoorAnchor, Obstacle, Point, WallSegment, Zone


def _piece_carree(cote_cm: float = 300.0) -> Zone:
    return Zone(
        label="piece",
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="nord", turn=Turn.DROITE, length_cm=cote_cm),
            WallSegment(label="est", turn=Turn.DROITE, length_cm=cote_cm),
            WallSegment(label="sud", turn=Turn.DROITE, length_cm=cote_cm),
            WallSegment(label="ouest", turn=Turn.DROITE, length_cm=cote_cm),
        ),
        anchor=DoorAnchor(wall_label="nord", centered_on_opening=True),
    )


def _lame() -> Plank:
    return Plank(
        length_cm=90.0,
        width_cm=19.3,
        thickness_mm=8.0,
        min_edge_gap_mm=8.0,
        min_joint_offset_fraction=0.333,
    )


def _row_x_bounds(row: Row) -> tuple[float, float]:
    xs = [
        point[0]
        for segment in row.segments
        for shapes in segment.piece_shapes
        for shape in shapes
        for point in shape
    ]
    return (min(xs), max(xs))


def test_plank_piece_expose_ses_attributs() -> None:
    piece = PlankPiece(length_cm=129.1, is_full=True, is_offcut_reused=False)

    assert piece.length_cm == 129.1
    assert piece.is_full is True
    assert piece.is_offcut_reused is False


def test_row_segment_expose_son_intervalle_et_ses_pieces() -> None:
    piece = PlankPiece(length_cm=100.0, is_full=False, is_offcut_reused=False)
    shape = ((0.0, 0.0), (100.0, 0.0), (100.0, 19.3), (0.0, 19.3))
    segment = RowSegment(interval=(0.0, 100.0), pieces=[piece], piece_shapes=[[shape]])

    assert segment.interval == (0.0, 100.0)
    assert segment.pieces == [piece]
    assert segment.piece_shapes == [[shape]]


def test_row_expose_son_index_et_ses_segments() -> None:
    segment = RowSegment(interval=(0.0, 100.0), pieces=[], piece_shapes=[])
    row = Row(index=0, segments=[segment])

    assert row.index == 0
    assert row.segments == [segment]


def test_fill_interval_multiple_de_la_longueur_de_lame_ne_produit_que_des_lames_entieres() -> None:
    pieces = _fill_interval(
        interval_length_cm=400.0,
        plank_length_cm=100.0,
        leading_piece_length_cm=100.0,
        leading_is_full=True,
        leading_is_offcut_reused=False,
    )

    assert pieces == [PlankPiece(100.0, True, False)] * 4


def test_fill_interval_ajoute_une_lame_coupee_en_bout() -> None:
    pieces = _fill_interval(
        interval_length_cm=250.0,
        plank_length_cm=100.0,
        leading_piece_length_cm=100.0,
        leading_is_full=True,
        leading_is_offcut_reused=False,
    )

    assert pieces == [
        PlankPiece(100.0, True, False),
        PlankPiece(100.0, True, False),
        PlankPiece(50.0, False, False),
    ]


def test_fill_interval_avec_une_premiere_piece_decalee() -> None:
    pieces = _fill_interval(
        interval_length_cm=200.0,
        plank_length_cm=90.0,
        leading_piece_length_cm=60.0,
        leading_is_full=False,
        leading_is_offcut_reused=False,
    )

    assert pieces == [
        PlankPiece(60.0, False, False),
        PlankPiece(90.0, True, False),
        PlankPiece(50.0, False, False),
    ]


def test_fill_interval_avec_une_chute_reutilisee_qui_remplit_exactement() -> None:
    pieces = _fill_interval(
        interval_length_cm=45.0,
        plank_length_cm=100.0,
        leading_piece_length_cm=45.0,
        leading_is_full=False,
        leading_is_offcut_reused=True,
    )

    assert pieces == [PlankPiece(45.0, False, True)]


def test_fill_interval_plus_court_que_la_piece_de_tete_la_coupe() -> None:
    pieces = _fill_interval(
        interval_length_cm=60.0,
        plank_length_cm=100.0,
        leading_piece_length_cm=100.0,
        leading_is_full=True,
        leading_is_offcut_reused=False,
    )

    assert pieces == [PlankPiece(60.0, False, False)]


def test_fill_interval_vide_ne_produit_aucune_piece() -> None:
    pieces = _fill_interval(
        interval_length_cm=0.0,
        plank_length_cm=100.0,
        leading_piece_length_cm=100.0,
        leading_is_full=True,
        leading_is_offcut_reused=False,
    )

    assert pieces == []


def test_enforce_minimum_piece_length_ne_touche_pas_une_derniere_piece_assez_longue() -> None:
    pieces = [PlankPiece(100.0, True, False), PlankPiece(50.0, False, False)]

    result = _enforce_minimum_piece_length(pieces, min_piece_length_cm=30.0)

    assert result == pieces


def test_enforce_minimum_piece_length_emprunte_a_la_tete_pour_la_derniere_piece_trop_courte() -> None:
    # une lame coupée n'a qu'un bord usinable (le bord factory) ; le bord
    # coupé ne peut être accroché qu'à un mur. On ne peut donc jamais couper
    # une lame pleine du milieu pour combler le manque en fin de rangée :
    # la longueur manquante est empruntée à la lame de tête.
    pieces = [PlankPiece(100.0, True, False), PlankPiece(5.0, False, False)]

    result = _enforce_minimum_piece_length(pieces, min_piece_length_cm=30.0)

    assert result == [PlankPiece(75.0, False, False), PlankPiece(30.0, False, False)]


def test_enforce_minimum_piece_length_preserve_les_lames_pleines_du_milieu() -> None:
    pieces = [
        PlankPiece(60.0, False, False),
        PlankPiece(90.0, True, False),
        PlankPiece(5.0, False, False),
    ]

    result = _enforce_minimum_piece_length(pieces, min_piece_length_cm=30.0)

    assert result == [
        PlankPiece(35.0, False, False),
        PlankPiece(90.0, True, False),
        PlankPiece(30.0, False, False),
    ]


def test_enforce_minimum_piece_length_preserve_la_reutilisation_de_chute() -> None:
    pieces = [PlankPiece(45.0, False, True), PlankPiece(4.0, False, False)]

    result = _enforce_minimum_piece_length(pieces, min_piece_length_cm=30.0)

    assert result == [PlankPiece(49.0, False, True)]


def test_enforce_minimum_piece_length_fusionne_tete_et_fin_si_la_tete_ne_suffit_pas() -> None:
    # sans lame pleine intermédiaire, si la tête ne peut pas emprunter assez
    # sans devenir elle-même trop courte, il n'y a qu'une seule lame coupée
    # possible : contre les deux murs à la fois (rangée trop courte pour
    # accueillir deux lames coupées distinctes).
    pieces = [PlankPiece(20.0, False, False), PlankPiece(4.0, False, False)]

    result = _enforce_minimum_piece_length(pieces, min_piece_length_cm=30.0)

    assert result == [PlankPiece(24.0, False, False)]


def test_enforce_minimum_piece_length_laisse_une_piece_unique_trop_courte() -> None:
    pieces = [PlankPiece(3.0, False, False)]

    result = _enforce_minimum_piece_length(pieces, min_piece_length_cm=30.0)

    assert result == pieces


def test_enforce_minimum_piece_length_ignore_une_derniere_piece_entiere() -> None:
    pieces = [PlankPiece(100.0, True, False), PlankPiece(20.0, True, False)]

    result = _enforce_minimum_piece_length(pieces, min_piece_length_cm=30.0)

    assert result == pieces


def _min_gap_cm(plank: Plank) -> float:
    return plank.min_joint_offset_fraction * plank.length_cm


def test_is_close_to_third_or_two_thirds_accepte_pres_d_un_tiers() -> None:
    assert _is_close_to_third_or_two_thirds(30.0, plank_length_cm=90.0) is True
    assert _is_close_to_third_or_two_thirds(32.0, plank_length_cm=90.0) is True
    assert _is_close_to_third_or_two_thirds(21.0, plank_length_cm=90.0) is True


def test_is_close_to_third_or_two_thirds_accepte_pres_de_deux_tiers() -> None:
    assert _is_close_to_third_or_two_thirds(60.0, plank_length_cm=90.0) is True
    assert _is_close_to_third_or_two_thirds(58.0, plank_length_cm=90.0) is True
    assert _is_close_to_third_or_two_thirds(69.0, plank_length_cm=90.0) is True


def test_is_close_to_third_or_two_thirds_rejette_le_milieu() -> None:
    assert _is_close_to_third_or_two_thirds(45.0, plank_length_cm=90.0) is False
    assert _is_close_to_third_or_two_thirds(0.0, plank_length_cm=90.0) is False
    assert _is_close_to_third_or_two_thirds(90.0, plank_length_cm=90.0) is False


def test_leading_piece_rangee_0_est_une_lame_entiere() -> None:
    plank = _lame()
    length, is_full, is_reused = _choose_leading_piece(
        row_index=0,
        plank=plank,
        previous_row_offcut_cm=None,
        fill_start_cm=0.0,
        segment_length_cm=1000.0,
        previous_row_joints=[],
        min_gap_cm=_min_gap_cm(plank),
        reversed_fill=False,
    )

    assert length == 90.0
    assert is_full is True
    assert is_reused is False


def test_leading_piece_rangee_1_commence_par_un_tiers() -> None:
    plank = _lame()
    length, is_full, is_reused = _choose_leading_piece(
        row_index=1,
        plank=plank,
        previous_row_offcut_cm=None,
        fill_start_cm=0.0,
        segment_length_cm=1000.0,
        previous_row_joints=[],
        min_gap_cm=_min_gap_cm(plank),
        reversed_fill=False,
    )

    assert length == 30.0
    assert is_full is False
    assert is_reused is False


def test_leading_piece_rangee_2_commence_par_deux_tiers() -> None:
    plank = _lame()
    length, is_full, is_reused = _choose_leading_piece(
        row_index=2,
        plank=plank,
        previous_row_offcut_cm=None,
        fill_start_cm=0.0,
        segment_length_cm=1000.0,
        previous_row_joints=[],
        min_gap_cm=_min_gap_cm(plank),
        reversed_fill=False,
    )

    assert length == 60.0
    assert is_full is False
    assert is_reused is False


def test_leading_piece_rangee_3_reprend_le_cycle() -> None:
    plank = _lame()
    length, is_full, is_reused = _choose_leading_piece(
        row_index=3,
        plank=plank,
        previous_row_offcut_cm=None,
        fill_start_cm=0.0,
        segment_length_cm=1000.0,
        previous_row_joints=[],
        min_gap_cm=_min_gap_cm(plank),
        reversed_fill=False,
    )

    assert length == 90.0
    assert is_full is True
    assert is_reused is False


def test_leading_piece_reutilise_la_chute_si_proche_d_un_tiers() -> None:
    plank = _lame()
    length, is_full, is_reused = _choose_leading_piece(
        row_index=1,
        plank=plank,
        previous_row_offcut_cm=32.0,
        fill_start_cm=0.0,
        segment_length_cm=1000.0,
        previous_row_joints=[],
        min_gap_cm=_min_gap_cm(plank),
        reversed_fill=False,
    )

    assert length == 32.0
    assert is_full is False
    assert is_reused is True


def test_leading_piece_reutilise_la_chute_si_proche_de_deux_tiers() -> None:
    plank = _lame()
    length, is_full, is_reused = _choose_leading_piece(
        row_index=2,
        plank=plank,
        previous_row_offcut_cm=58.0,
        fill_start_cm=0.0,
        segment_length_cm=1000.0,
        previous_row_joints=[],
        min_gap_cm=_min_gap_cm(plank),
        reversed_fill=False,
    )

    assert length == 58.0
    assert is_full is False
    assert is_reused is True


def test_leading_piece_ignore_la_chute_si_pas_proche_d_un_tiers_ou_deux_tiers() -> None:
    plank = _lame()
    length, is_full, is_reused = _choose_leading_piece(
        row_index=1,
        plank=plank,
        previous_row_offcut_cm=45.0,
        fill_start_cm=0.0,
        segment_length_cm=1000.0,
        previous_row_joints=[],
        min_gap_cm=_min_gap_cm(plank),
        reversed_fill=False,
    )

    assert length == 30.0
    assert is_full is False
    assert is_reused is False


def test_leading_piece_suit_le_cycle_sans_chute_disponible() -> None:
    plank = _lame()
    previous_row_joints = [70.0, 160.0, 250.0]

    length, is_full, is_reused = _choose_leading_piece(
        row_index=4,
        plank=plank,
        previous_row_offcut_cm=None,
        fill_start_cm=0.0,
        segment_length_cm=300.0,
        previous_row_joints=previous_row_joints,
        min_gap_cm=_min_gap_cm(plank),
        reversed_fill=False,
    )

    assert length == 30.0
    assert is_full is False
    assert is_reused is False


def test_leading_piece_garde_le_cycle_meme_si_ca_cree_un_conflit() -> None:
    plank = _lame()
    previous_row_joints = [30.0]

    length, is_full, is_reused = _choose_leading_piece(
        row_index=1,
        plank=plank,
        previous_row_offcut_cm=None,
        fill_start_cm=0.0,
        segment_length_cm=300.0,
        previous_row_joints=previous_row_joints,
        min_gap_cm=_min_gap_cm(plank),
        reversed_fill=False,
    )

    assert length == 30.0
    assert is_full is False
    assert is_reused is False


def test_leading_piece_ignore_la_chute_si_elle_cree_un_conflit() -> None:
    plank = _lame()
    previous_row_joints = [70.0, 160.0, 250.0]

    # 61.0 is close enough to two-thirds (60.0) to be eligible for reuse,
    # but using it as the leading piece lands every joint 9cm from one of
    # previous_row_joints — well inside the minimum gap, so it must still
    # be rejected in favor of a conflict-free cyclic candidate.
    length, is_full, is_reused = _choose_leading_piece(
        row_index=4,
        plank=plank,
        previous_row_offcut_cm=61.0,
        fill_start_cm=0.0,
        segment_length_cm=300.0,
        previous_row_joints=previous_row_joints,
        min_gap_cm=_min_gap_cm(plank),
        reversed_fill=False,
    )

    assert length == 30.0
    assert is_full is False
    assert is_reused is False


def test_usable_area_sans_marge_ni_obstacle_couvre_toute_la_zone() -> None:
    zone = _piece_carree()
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)

    usable = _usable_area(zone, plank, obstacles=())

    assert usable.bounds == (-300.0, -300.0, 0.0, 0.0)


def test_usable_area_retire_les_obstacles_internes() -> None:
    zone = _piece_carree()
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)
    obstacle = Obstacle(origin_cm=Point(-200.0, -150.0), width_cm=100.0, depth_cm=50.0)

    usable = _usable_area(zone, plank, obstacles=(obstacle,))

    assert usable.area == pytest.approx(300.0 * 300.0 - 100.0 * 50.0)


def test_usable_area_ajoute_un_pont_a_la_porte() -> None:
    # le seuil de porte doit être couvert par une lame : la zone qui porte
    # le segment de porte "avale" une bande de door_thickness_cm à travers
    # le mur, vers l'extérieur.
    zone = Zone(
        label="piece",
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="nord", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="est", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(
                label="porte",
                turn=Turn.DROITE,
                length_cm=300.0,
                is_door=True,
                door_thickness_cm=5.0,
            ),
            WallSegment(label="ouest", turn=Turn.DROITE, length_cm=300.0),
        ),
        anchor=DoorAnchor(wall_label="nord", centered_on_opening=True),
    )
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)

    usable = _usable_area(zone, plank, obstacles=())

    minx, miny, maxx, maxy = usable.bounds
    assert minx == pytest.approx(-305.0)
    assert (miny, maxx, maxy) == (-300.0, 0.0, 0.0)


def test_row_segments_geometry_avec_obstacle_traversant_donne_deux_segments() -> None:
    zone = _piece_carree()
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)
    obstacle = Obstacle(origin_cm=Point(-200.0, -150.0), width_cm=100.0, depth_cm=50.0)
    usable = _usable_area(zone, plank, obstacles=(obstacle,))
    strategy = NordSudLayoutStrategy()

    geometries = _row_segments_geometry(
        row_index=1, usable_area=usable, strategy=strategy, band_bounds=(-200.0, -100.0)
    )

    assert [g.interval for g in geometries] == [(-300.0, -150.0), (-100.0, 0.0)]


def test_piece_polygons_retrecit_la_forme_quand_un_obstacle_reduit_la_place() -> None:
    zone = _piece_carree()
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)
    obstacle = Obstacle(origin_cm=Point(-200.0, -300.0), width_cm=50.0, depth_cm=300.0)
    usable = _usable_area(zone, plank, obstacles=(obstacle,))
    strategy = NordSudLayoutStrategy()

    polygons = _piece_polygons(
        usable, strategy, band_bounds=(-200.0, -100.0), piece_start_cm=-300.0, piece_length_cm=300.0
    )

    assert len(polygons) == 1
    xs = [point[0] for point in polygons[0]]
    assert min(xs) == pytest.approx(-150.0)
    assert max(xs) == pytest.approx(-100.0)


def test_piece_polygons_ne_deborde_pas_de_la_derniere_rangee() -> None:
    zone = _piece_carree(300.0)
    plank = Plank(90.0, 90.0, 8.0, 0.0, 0.333)
    usable = _usable_area(zone, plank, obstacles=())
    strategy = NordSudLayoutStrategy()

    polygons = _piece_polygons(
        usable, strategy, band_bounds=(-30.0, 0.0), piece_start_cm=-300.0, piece_length_cm=90.0
    )

    assert len(polygons) == 1
    xs = [point[0] for point in polygons[0]]
    assert min(xs) == pytest.approx(-30.0)
    assert max(xs) == pytest.approx(0.0)


def test_row_layout_sans_reste_ne_divise_rien() -> None:
    layout = _row_layout(extent_cm=300.0, plank_width_cm=100.0)

    assert layout.total_rows == 3
    assert layout.remainder_cm == 100.0
    assert layout.split_ends is False


def test_row_layout_avec_un_reste_suffisant_ne_divise_rien() -> None:
    layout = _row_layout(extent_cm=300.0, plank_width_cm=90.0)

    assert layout.total_rows == 4
    assert layout.remainder_cm == 30.0
    assert layout.split_ends is False


def test_row_layout_divise_premiere_et_derniere_rangee_si_le_reste_est_trop_fin() -> None:
    layout = _row_layout(extent_cm=272.0, plank_width_cm=90.0)

    assert layout.total_rows == 4
    assert layout.remainder_cm == pytest.approx(2.0)
    assert layout.split_ends is True


def test_row_band_bounds_repartit_la_largeur_sur_la_premiere_et_la_derniere_rangee() -> None:
    # deux rangées trop fines côte à côte seraient impossibles à assembler ;
    # on répartit le manque sur la première et la dernière rangée, séparées
    # par des rangées de largeur pleine.
    layout = _row_layout(extent_cm=272.0, plank_width_cm=90.0)

    bounds = [_row_band_bounds_cm(i, 0.0, 1.0, 90.0, layout) for i in range(layout.total_rows)]

    assert bounds == [(0.0, 46.0), (46.0, 136.0), (136.0, 226.0), (226.0, 272.0)]
    widths = [end - start for start, end in bounds]
    assert all(width >= _MIN_ROW_WIDTH_CM for width in widths)


def test_row_band_bounds_avec_un_signe_negatif_part_de_l_origine_et_descend() -> None:
    layout = _row_layout(extent_cm=272.0, plank_width_cm=90.0)

    bounds = [_row_band_bounds_cm(i, 272.0, -1.0, 90.0, layout) for i in range(layout.total_rows)]

    assert bounds == [(226.0, 272.0), (136.0, 226.0), (46.0, 136.0), (0.0, 46.0)]


def test_row_axis_origin_and_sign_nord_sud_part_de_l_ouest() -> None:
    zone = _piece_carree()
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)
    usable = _usable_area(zone, plank, obstacles=())

    origin, sign = _row_axis_origin_and_sign(NordSudLayoutStrategy(), usable)

    assert origin == -300.0
    assert sign == 1.0


def test_row_axis_origin_and_sign_est_ouest_part_du_nord() -> None:
    zone = _piece_carree()
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)
    usable = _usable_area(zone, plank, obstacles=())

    origin, sign = _row_axis_origin_and_sign(EstOuestLayoutStrategy(), usable)

    assert origin == 0.0
    assert sign == -1.0


def test_plank_axis_is_reversed_nord_sud_part_du_nord() -> None:
    assert _plank_axis_is_reversed(NordSudLayoutStrategy()) is True


def test_plank_axis_is_reversed_est_ouest_part_de_l_ouest() -> None:
    assert _plank_axis_is_reversed(EstOuestLayoutStrategy()) is False


def test_build_cutting_plan_nord_sud_pose_la_premiere_piece_au_nord() -> None:
    zone = _piece_carree()
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)

    plan = build_cutting_plan(zone=zone, strategy=NordSudLayoutStrategy(), plank=plank)

    first_piece_shape = plan.rows[0].segments[0].piece_shapes[0][0]
    ys = [point[1] for point in first_piece_shape]

    assert max(ys) == pytest.approx(0.0)
    assert min(ys) == pytest.approx(-90.0)


def test_build_cutting_plan_nord_sud_avec_obstacle_garde_les_segments_dans_l_ordre() -> None:
    zone = _piece_carree()
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)
    obstacle = Obstacle(origin_cm=Point(-200.0, -150.0), width_cm=100.0, depth_cm=50.0)

    plan = build_cutting_plan(
        zone=zone, strategy=NordSudLayoutStrategy(), plank=plank, obstacles=(obstacle,)
    )

    row = plan.rows[1]
    assert [segment.interval for segment in row.segments] == [
        (-300.0, -150.0),
        (-100.0, 0.0),
    ]
    # the northernmost segment (-100, 0) is filled first — it's the one
    # eligible to reuse row 0's offcut — even though it comes second in
    # the (ascending) output order; the southernmost segment always
    # starts fresh with the row's cycle-mandated piece.
    assert row.segments[1].pieces[0].is_offcut_reused is True
    assert row.segments[0].pieces[0].is_offcut_reused is False


def test_build_cutting_plan_sur_zone_carree_sans_obstacle() -> None:
    zone = _piece_carree()
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)
    strategy = NordSudLayoutStrategy()

    plan = build_cutting_plan(zone=zone, strategy=strategy, plank=plank)

    assert len(plan.rows) == 3
    assert [segment.interval for row in plan.rows for segment in row.segments] == [
        (-300.0, 0.0),
        (-300.0, 0.0),
        (-300.0, 0.0),
    ]
    assert [_row_x_bounds(row) for row in plan.rows] == [
        (-300.0, -200.0),
        (-200.0, -100.0),
        (-100.0, 0.0),
    ]
    assert [p.pieces for r in plan.rows for p in r.segments] == [
        [
            PlankPiece(90.0, True, False),
            PlankPiece(90.0, True, False),
            PlankPiece(90.0, True, False),
            PlankPiece(30.0, False, False),
        ],
        [
            PlankPiece(60.0, False, True),
            PlankPiece(90.0, True, False),
            PlankPiece(90.0, True, False),
            PlankPiece(60.0, False, False),
        ],
        [
            PlankPiece(30.0, False, True),
            PlankPiece(90.0, True, False),
            PlankPiece(90.0, True, False),
            PlankPiece(90.0, True, False),
        ],
    ]
    assert plan.full_planks_count == 8
    assert plan.waste_margin_percent == pytest.approx(10.0)


def test_build_cutting_plan_decoupe_la_derniere_rangee_qui_ne_tient_pas_entierement() -> None:
    zone = _piece_carree(300.0)
    plank = Plank(90.0, 90.0, 8.0, 0.0, 0.333)
    strategy = NordSudLayoutStrategy()

    plan = build_cutting_plan(zone=zone, strategy=strategy, plank=plank)

    assert len(plan.rows) == 4
    widths = [_row_x_bounds(row)[1] - _row_x_bounds(row)[0] for row in plan.rows]
    assert widths == [90.0, 90.0, 90.0, 30.0]


def test_build_cutting_plan_repartit_la_largeur_sur_la_premiere_et_la_derniere_rangee() -> None:
    zone = _piece_carree(272.0)
    plank = Plank(90.0, 90.0, 8.0, 0.0, 0.333)
    strategy = NordSudLayoutStrategy()

    plan = build_cutting_plan(zone=zone, strategy=strategy, plank=plank)

    assert len(plan.rows) == 4
    widths = [_row_x_bounds(row)[1] - _row_x_bounds(row)[0] for row in plan.rows]
    assert widths == pytest.approx([46.0, 90.0, 90.0, 46.0])
    assert all(width >= _MIN_ROW_WIDTH_CM for width in widths)


def test_build_cutting_plan_avec_origine_partagee_aligne_les_rangees() -> None:
    # deux zones connectées par une porte, avec la même stratégie, doivent
    # partager la même grille de rangées pour rester en continuité visuelle.
    zone = _piece_carree(300.0)
    plank = Plank(length_cm=90.0, width_cm=100.0, thickness_mm=8.0, min_edge_gap_mm=0.0, min_joint_offset_fraction=0.333)
    strategy = EstOuestLayoutStrategy()

    plan = build_cutting_plan(zone=zone, strategy=strategy, plank=plank, axis_origin_override=30.0)

    assert len(plan.rows) == 4
    first_row_ys = [
        point[1]
        for segment in plan.rows[0].segments
        for shapes in segment.piece_shapes
        for shape in shapes
        for point in shape
    ]
    assert max(first_row_ys) == pytest.approx(0.0)
    assert min(first_row_ys) == pytest.approx(-70.0)


def test_build_cutting_plan_emprunte_a_la_tete_pour_une_derniere_piece_trop_courte() -> None:
    # une lame pleine du milieu (ici la 2e planche entière) ne doit jamais
    # être coupée pour combler la fin de rangée : seule la tête (l'autre
    # bout, contre le mur opposé) peut être raccourcie.
    zone = _piece_carree(190.0)
    plank = Plank(90.0, 300.0, 8.0, 0.0, 0.333)
    strategy = NordSudLayoutStrategy()

    plan = build_cutting_plan(zone=zone, strategy=strategy, plank=plank)

    assert len(plan.rows) == 1
    pieces = plan.rows[0].segments[0].pieces
    min_length_cm = plank.min_joint_offset_fraction * plank.length_cm
    assert pieces == [
        PlankPiece(90.0 - (min_length_cm - 10.0), False, False),
        PlankPiece(90.0, True, False),
        PlankPiece(min_length_cm, False, False),
    ]
    assert all(piece.is_full or piece.length_cm >= min_length_cm for piece in pieces)


def test_validate_joint_offsets_ne_signale_rien_sur_le_motif_en_quinconce() -> None:
    zone = _piece_carree()
    plank = Plank(90.0, 100.0, 8.0, 0.0, 0.333)
    plan = build_cutting_plan(zone=zone, strategy=NordSudLayoutStrategy(), plank=plank)

    assert plan.validate_joint_offsets() == []


def test_validate_joint_offsets_signale_un_joint_trop_proche() -> None:
    plank = Plank(length_cm=90.0, width_cm=100.0, thickness_mm=8.0, min_edge_gap_mm=0.0, min_joint_offset_fraction=0.333)
    row_a = Row(
        index=0,
        segments=[
            RowSegment(
                interval=(0.0, 180.0),
                pieces=[PlankPiece(90.0, True, False), PlankPiece(90.0, True, False)],
                piece_shapes=[[], []],
            )
        ],
    )
    row_b = Row(
        index=1,
        segments=[
            RowSegment(
                interval=(0.0, 180.0),
                pieces=[PlankPiece(100.0, False, False), PlankPiece(80.0, False, False)],
                piece_shapes=[[], []],
            )
        ],
    )
    plan = CuttingPlan(
        zone=_piece_carree(),
        strategy=NordSudLayoutStrategy(),
        plank=plank,
        rows=[row_a, row_b],
        full_planks_count=2,
        waste_margin_percent=0.0,
    )

    conflicts = plan.validate_joint_offsets()

    assert conflicts == [JointConflict(row_index=0, joint_position_cm=90.0, other_row_index=1)]
