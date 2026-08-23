from domain.directions import Direction, Turn


def test_droite_depuis_nord_donne_est() -> None:
    assert Direction.NORD.turn(Turn.DROITE) == Direction.EST


def test_gauche_depuis_nord_donne_ouest() -> None:
    assert Direction.NORD.turn(Turn.GAUCHE) == Direction.OUEST


def test_aucun_ne_change_pas_la_direction() -> None:
    assert Direction.EST.turn(Turn.AUCUN) == Direction.EST


def test_cycle_complet_a_droite_revient_au_point_de_depart() -> None:
    direction = Direction.NORD
    for _ in range(4):
        direction = direction.turn(Turn.DROITE)
    assert direction == Direction.NORD
