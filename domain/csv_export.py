import csv
import io

from domain.cutting_plan import CuttingPlan, PlankPiece

_HEADER = ["zone", "rangee", "segment", "piece_index", "longueur_cm", "type"]


def _piece_type(piece: PlankPiece) -> str:
    if piece.is_offcut_reused:
        return "chute_reutilisee"
    if piece.is_full:
        return "entiere"
    return "coupee"


def export_csv(plan: CuttingPlan) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(_HEADER)
    for row in plan.rows:
        for segment_index, segment in enumerate(row.segments):
            for piece_index, piece in enumerate(segment.pieces):
                writer.writerow(
                    [
                        plan.zone.label,
                        row.index,
                        segment_index,
                        piece_index,
                        piece.length_cm,
                        _piece_type(piece),
                    ]
                )
    return buffer.getvalue()
