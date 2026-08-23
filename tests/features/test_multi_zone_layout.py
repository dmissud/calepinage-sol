from dataclasses import dataclass

from pytest_bdd import given, parsers, scenarios, then, when

from domain.cutting_plan import CuttingPlan, build_cutting_plan
from domain.directions import Direction, Turn
from domain.layout import EstOuestLayoutStrategy, NordSudLayoutStrategy, TransitionLine, build_transition_line
from domain.plank import Plank
from domain.room import AnnexDirection, DoorAnchor, Room, WallSegment, Zone

scenarios("multi_zone_layout.feature")


@dataclass
class MultiZoneOutcome:
    transition: TransitionLine
    plan_principale: CuttingPlan
    plan_annexe: CuttingPlan


@given(
    parsers.parse("une pièce principale carrée de {cote:g}cm de côté avec une porte au sud"),
    target_fixture="parent_room",
)
def _piece_principale(cote: float) -> Room:
    return Room(
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="nord", turn=Turn.DROITE, length_cm=cote),
            WallSegment(label="est", turn=Turn.DROITE, length_cm=cote),
            WallSegment(label="porte", turn=Turn.DROITE, length_cm=cote, is_door=True),
            WallSegment(label="ouest", turn=Turn.DROITE, length_cm=cote),
        ),
    )


@given(
    parsers.parse("une zone annexe de {width:g}cm sur {depth:g}cm accolée à la porte"),
    target_fixture="zone_annexe",
)
def _zone_annexe(width: float, depth: float, parent_room: Room) -> Zone:
    anchor = DoorAnchor(wall_label="porte", centered_on_opening=True)
    return Zone.rectangular_annex(
        label="Annexe",
        anchor=anchor,
        width_cm=width,
        depth_cm=depth,
        direction=AnnexDirection.PERPENDICULAIRE_EXTERIEUR,
        parent_room=parent_room,
    )


@when(
    "je génère le calepinage de la pièce principale en quinconce nord-sud et de l'annexe "
    "en quinconce est-ouest",
    target_fixture="outcome",
)
def _genere_le_calepinage_multi_zone(
    parent_room: Room, zone_annexe: Zone, plank: Plank
) -> MultiZoneOutcome:
    zone_principale = Zone(
        label="Pièce principale",
        start_direction=parent_room.start_direction,
        segments=parent_room.segments,
        anchor=DoorAnchor(wall_label="porte", centered_on_opening=True),
    )
    transition = build_transition_line(
        zone_a=zone_principale, zone_b=zone_annexe, parent_room=parent_room
    )
    plan_principale = build_cutting_plan(
        zone=zone_principale, strategy=NordSudLayoutStrategy(), plank=plank
    )
    plan_annexe = build_cutting_plan(
        zone=zone_annexe, strategy=EstOuestLayoutStrategy(), plank=plank
    )
    return MultiZoneOutcome(
        transition=transition, plan_principale=plan_principale, plan_annexe=plan_annexe
    )


@then("la ligne de transition relie les deux extrémités du mur de la porte")
def _ligne_de_transition_sur_la_porte(outcome: MultiZoneOutcome, parent_room: Room) -> None:
    wall_index = next(
        index
        for index, segment in enumerate(parent_room.segments)
        if segment.label == "porte"
    )
    parent_polygon = parent_room.polygon()
    assert outcome.transition.point_a == parent_polygon.points[wall_index]
    assert outcome.transition.point_b == parent_polygon.points[wall_index + 1]


@then("le plan de la pièce principale ne signale aucun joint trop proche")
def _plan_principale_coherent(outcome: MultiZoneOutcome) -> None:
    assert outcome.plan_principale.validate_joint_offsets() == []


@then("le plan de l'annexe ne signale aucun joint trop proche")
def _plan_annexe_coherent(outcome: MultiZoneOutcome) -> None:
    assert outcome.plan_annexe.validate_joint_offsets() == []
