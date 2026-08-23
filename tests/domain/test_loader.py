import json
from pathlib import Path
from typing import Any

import pytest

from domain.directions import Direction, Turn
from domain.loader import plank_from_dict, room_from_dict, zones_from_dict
from domain.room import Point, RoomDoesNotCloseError


def test_plank_from_dict_construit_la_lame() -> None:
    data = {
        "length_cm": 129.1,
        "width_cm": 19.3,
        "thickness_mm": 8,
        "min_edge_gap_mm": 8,
        "min_joint_offset_fraction": 0.333,
    }

    plank = plank_from_dict(data)

    assert plank.length_cm == 129.1
    assert plank.width_cm == 19.3
    assert plank.thickness_mm == 8.0
    assert plank.min_edge_gap_mm == 8.0
    assert plank.min_joint_offset_fraction == 0.333


def test_room_from_dict_construit_la_piece_avec_ses_murs() -> None:
    data = {
        "start_direction": "EST",
        "segments": [
            {"label": "Mur1", "turn": "DROITE", "length_cm": 300},
            {"label": "Porte", "turn": "DROITE", "length_cm": 100, "is_door": True},
            {"label": "Mur3", "turn": "DROITE", "length_cm": 300},
            {"label": "Mur4", "turn": "DROITE", "length_cm": 400},
        ],
    }

    room = room_from_dict(data)

    assert room.start_direction == Direction.EST
    assert room.segments[0].label == "Mur1"
    assert room.segments[0].turn == Turn.DROITE
    assert room.segments[0].length_cm == 300.0
    assert room.segments[0].is_door is False
    assert room.segments[0].door_thickness_cm == 0.0
    assert room.segments[1].is_door is True
    assert room.segments[1].door_thickness_cm == 0.0


def test_room_from_dict_lit_l_epaisseur_de_porte() -> None:
    data = {
        "start_direction": "EST",
        "segments": [
            {
                "label": "Porte",
                "turn": "AUCUN",
                "length_cm": 79,
                "is_door": True,
                "door_thickness_cm": 7,
            },
        ],
    }

    room = room_from_dict(data)

    assert room.segments[0].door_thickness_cm == 7.0


def test_room_from_dict_leve_l_erreur_de_fermeture_si_l_ecart_est_trop_grand() -> None:
    data = {
        "start_direction": "EST",
        "segments": [
            {"label": "a", "turn": "DROITE", "length_cm": 100},
            {"label": "b", "turn": "DROITE", "length_cm": 100},
        ],
    }
    room = room_from_dict(data)

    with pytest.raises(RoomDoesNotCloseError):
        room.polygon()


def test_zones_from_dict_construit_l_annexe_rattachee_a_la_porte() -> None:
    top_level: dict[str, Any] = {
        "room": {
            "start_direction": "EST",
            "segments": [
                {"label": "nord", "turn": "DROITE", "length_cm": 300},
                {"label": "est", "turn": "DROITE", "length_cm": 300},
                {"label": "porte", "turn": "DROITE", "length_cm": 300, "is_door": True},
                {"label": "ouest", "turn": "DROITE", "length_cm": 300},
            ],
        },
        "zones_annexes": [
            {
                "label": "Petite piece",
                "attache": {"mur": "porte", "centree_sur_ouverture": True},
                "width_cm": 100,
                "depth_cm": 50,
                "direction_depuis_porte": "PERPENDICULAIRE_EXTERIEUR",
            }
        ],
    }
    room = room_from_dict(top_level["room"])

    zones = zones_from_dict(top_level, room)

    assert len(zones) == 1
    assert zones[0].label == "Petite piece"
    assert zones[0].anchor.wall_label == "porte"


def test_zones_from_dict_recule_l_annexe_de_l_epaisseur_de_porte() -> None:
    # le seuil de porte est couvert par la pièce principale : l'annexe doit
    # démarrer plus loin du mur, de cette épaisseur, pour ne pas chevaucher.
    top_level: dict[str, Any] = {
        "room": {
            "start_direction": "EST",
            "segments": [
                {"label": "nord", "turn": "DROITE", "length_cm": 300},
                {"label": "est", "turn": "DROITE", "length_cm": 300},
                {
                    "label": "porte",
                    "turn": "DROITE",
                    "length_cm": 300,
                    "is_door": True,
                    "door_thickness_cm": 10,
                },
                {"label": "ouest", "turn": "DROITE", "length_cm": 300},
            ],
        },
        "zones_annexes": [
            {
                "label": "Petite piece",
                "attache": {"mur": "porte", "centree_sur_ouverture": True},
                "width_cm": 100,
                "depth_cm": 50,
                "direction_depuis_porte": "PERPENDICULAIRE_EXTERIEUR",
            }
        ],
    }
    room = room_from_dict(top_level["room"])

    zones = zones_from_dict(top_level, room)

    assert zones[0].polygon().points[0] == Point(-310.0, -200.0)


def test_charge_le_jeu_de_donnees_reel() -> None:
    data = json.loads(
        Path(__file__).parents[2].joinpath("data", "ma_piece.json").read_text()
    )

    plank = plank_from_dict(data["plank"])
    room = room_from_dict(data["room"])
    zones = zones_from_dict(data, room)

    result = room.polygon(closure_tolerance_cm=15.0)
    assert result.closure_gap_cm < 15.0
    assert plank.length_cm == 129.1
    assert len(zones) == 1
    assert zones[0].label == "Petite piece"
