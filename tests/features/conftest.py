import pytest
from pytest_bdd import given, parsers, when

from domain.cutting_plan import CuttingPlan, build_cutting_plan
from domain.directions import Direction, Turn
from domain.layout import NordSudLayoutStrategy
from domain.plank import Plank
from domain.room import DoorAnchor, Obstacle, Point, WallSegment, Zone


@pytest.fixture
def obstacles() -> tuple[Obstacle, ...]:
    return ()


@given(
    parsers.parse(
        "une lame de {length:g}cm de long et {width:g}cm de large avec un décalage "
        "minimal de joint de {fraction:g}"
    ),
    target_fixture="plank",
)
def _lame(length: float, width: float, fraction: float) -> Plank:
    return Plank(
        length_cm=length,
        width_cm=width,
        thickness_mm=8.0,
        min_edge_gap_mm=0.0,
        min_joint_offset_fraction=fraction,
    )


@given(parsers.parse("une pièce carrée de {cote:g}cm de côté"), target_fixture="zone")
def _piece_carree(cote: float) -> Zone:
    return Zone(
        label="piece",
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="nord", turn=Turn.DROITE, length_cm=cote),
            WallSegment(label="est", turn=Turn.DROITE, length_cm=cote),
            WallSegment(label="sud", turn=Turn.DROITE, length_cm=cote),
            WallSegment(label="ouest", turn=Turn.DROITE, length_cm=cote),
        ),
        anchor=DoorAnchor(wall_label="nord", centered_on_opening=True),
    )


@given(
    parsers.parse(
        "un obstacle interne de {width:g}cm sur {depth:g}cm à la position ({x:g}, {y:g})"
    ),
    target_fixture="obstacles",
)
def _obstacle_interne(width: float, depth: float, x: float, y: float) -> tuple[Obstacle, ...]:
    return (Obstacle(origin_cm=Point(x, y), width_cm=width, depth_cm=depth),)


@when("je génère le plan de découpe en quinconce", target_fixture="plan")
def _genere_le_plan(
    zone: Zone, plank: Plank, obstacles: tuple[Obstacle, ...]
) -> CuttingPlan:
    return build_cutting_plan(
        zone=zone, strategy=NordSudLayoutStrategy(), plank=plank, obstacles=obstacles
    )
