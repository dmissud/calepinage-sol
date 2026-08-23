import json
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from domain.directions import Direction, Turn
from domain.loader import room_from_dict
from domain.room import Room, RoomDoesNotCloseError, WallSegment

scenarios("room_polygon.feature")

_REPO_ROOT = Path(__file__).parents[2]


@given("une pièce carrée de 300cm de côté", target_fixture="room")
def _piece_carree() -> Room:
    return Room(
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="nord", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="est", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="sud", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="ouest", turn=Turn.DROITE, length_cm=300.0),
        ),
    )


@given(parsers.parse('le jeu de données réel "{path}"'), target_fixture="room")
def _room_from_real_data(path: str) -> Room:
    data = json.loads((_REPO_ROOT / path).read_text())
    return room_from_dict(data["room"])


@given("une pièce dont le dernier mur laisse un écart de 50cm", target_fixture="room")
def _piece_avec_ecart() -> Room:
    return Room(
        start_direction=Direction.EST,
        segments=(
            WallSegment(label="nord", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="est", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="sud", turn=Turn.DROITE, length_cm=300.0),
            WallSegment(label="ouest", turn=Turn.DROITE, length_cm=350.0),
        ),
    )


@when(
    parsers.parse("je demande le polygone de la pièce avec une tolérance de {tolerance:g}cm"),
    target_fixture="outcome",
)
def _demande_le_polygone(room: Room, tolerance: float) -> dict[str, Any]:
    try:
        return {"result": room.polygon(closure_tolerance_cm=tolerance), "error": None}
    except RoomDoesNotCloseError as error:
        return {"result": None, "error": error}


@then("le polygone est fermé")
def _polygone_ferme(outcome: dict[str, Any]) -> None:
    assert outcome["error"] is None
    assert outcome["result"].is_closed is True


@then(parsers.parse("l'écart de fermeture est de {gap:g}cm"))
def _ecart_exact(outcome: dict[str, Any], gap: float) -> None:
    assert outcome["result"].closure_gap_cm == pytest.approx(gap)


@then(parsers.parse("l'écart de fermeture est inférieur à {gap:g}cm"))
def _ecart_inferieur(outcome: dict[str, Any], gap: float) -> None:
    assert outcome["result"].closure_gap_cm < gap


@then("une erreur de fermeture est levée")
def _erreur_de_fermeture(outcome: dict[str, Any]) -> None:
    assert outcome["result"] is None
    assert isinstance(outcome["error"], RoomDoesNotCloseError)
