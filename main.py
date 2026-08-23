import json
from pathlib import Path

from domain.loader import plank_from_dict, room_from_dict, zones_from_dict
from rendering.app import run


def main() -> None:
    data = json.loads((Path(__file__).parent / "data" / "ma_piece.json").read_text())
    room = room_from_dict(data["room"])
    plank = plank_from_dict(data["plank"])
    zones = zones_from_dict(data, room)
    run(room, plank, zones)


if __name__ == "__main__":
    main()
