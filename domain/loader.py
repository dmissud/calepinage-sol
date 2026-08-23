from typing import Any

from domain.directions import Direction, Turn
from domain.plank import Plank
from domain.room import AnnexDirection, DoorAnchor, Room, WallSegment, Zone


def plank_from_dict(data: dict[str, Any]) -> Plank:
    return Plank(
        length_cm=float(data["length_cm"]),
        width_cm=float(data["width_cm"]),
        thickness_mm=float(data["thickness_mm"]),
        min_edge_gap_mm=float(data["min_edge_gap_mm"]),
        min_joint_offset_fraction=float(data["min_joint_offset_fraction"]),
    )


def room_from_dict(data: dict[str, Any]) -> Room:
    return Room(
        start_direction=Direction[data["start_direction"]],
        segments=tuple(
            WallSegment(
                label=segment["label"],
                turn=Turn[segment["turn"]],
                length_cm=float(segment["length_cm"]),
                is_door=bool(segment.get("is_door", False)),
                door_thickness_cm=float(segment.get("door_thickness_cm", 0.0)),
            )
            for segment in data["segments"]
        ),
    )


def zones_from_dict(data: dict[str, Any], room: Room) -> tuple[Zone, ...]:
    zones = []
    for zone_data in data.get("zones_annexes", []):
        attache = zone_data["attache"]
        anchor = DoorAnchor(
            wall_label=attache["mur"],
            centered_on_opening=bool(attache["centree_sur_ouverture"]),
            opening_width_cm=attache.get("opening_width_cm"),
        )
        zones.append(
            Zone.rectangular_annex(
                label=zone_data["label"],
                anchor=anchor,
                width_cm=float(zone_data["width_cm"]),
                depth_cm=float(zone_data["depth_cm"]),
                direction=AnnexDirection[zone_data["direction_depuis_porte"]],
                parent_room=room,
                door_thickness_cm=room.find_wall(attache["mur"]).door_thickness_cm,
            )
        )
    return tuple(zones)
