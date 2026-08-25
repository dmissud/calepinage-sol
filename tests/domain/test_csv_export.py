from domain.csv_export import export_csv
from domain.cutting_plan import CuttingPlan, PlankPiece, Row, RowSegment
from domain.directions import Direction, Turn
from domain.layout import NordSudLayoutStrategy
from domain.plank import Plank
from domain.room import DoorAnchor, WallSegment, Zone


def _plan() -> CuttingPlan:
    zone = Zone(
        label="Salon",
        start_direction=Direction.EST,
        segments=(WallSegment(label="a", turn=Turn.DROITE, length_cm=300.0),),
        anchor=DoorAnchor(wall_label="porte", centered_on_opening=True),
    )
    plank = Plank(90.0, 19.3, 8.0, 8.0, 0.333)
    row = Row(
        index=0,
        segments=[
            RowSegment(
                interval=(0.0, 220.0),
                pieces=[
                    PlankPiece(60.0, False, True),
                    PlankPiece(90.0, True, False),
                    PlankPiece(70.0, False, False),
                ],
                piece_shapes=[[], [], []],
            )
        ],
    )
    return CuttingPlan(
        zone=zone,
        strategy=NordSudLayoutStrategy(),
        plank=plank,
        rows=[row],
        full_planks_count=1,
        total_planks_used=2,
        waste_margin_percent=5.0,
    )


def test_export_csv_contient_l_entete_attendue() -> None:
    csv_text = export_csv(_plan())

    header = csv_text.splitlines()[0]
    assert header == "zone,rangee,segment,piece_index,longueur_cm,type"


def test_export_csv_liste_une_ligne_par_piece_avec_le_bon_type() -> None:
    csv_text = export_csv(_plan())

    lines = csv_text.splitlines()[1:]
    assert lines == [
        "Salon,0,0,0,60.0,chute_reutilisee",
        "Salon,0,0,1,90.0,entiere",
        "Salon,0,0,2,70.0,coupee",
    ]
