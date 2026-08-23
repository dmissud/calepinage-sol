from enum import Enum


class Turn(Enum):
    DROITE = "DROITE"
    GAUCHE = "GAUCHE"
    AUCUN = "AUCUN"


class Direction(Enum):
    NORD = "NORD"
    EST = "EST"
    SUD = "SUD"
    OUEST = "OUEST"

    def turn(self, turn: Turn) -> "Direction":
        order = [Direction.NORD, Direction.EST, Direction.SUD, Direction.OUEST]
        if turn is Turn.AUCUN:
            return self
        step = 1 if turn is Turn.DROITE else -1
        return order[(order.index(self) + step) % len(order)]
