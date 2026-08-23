from dataclasses import dataclass


@dataclass(frozen=True)
class Plank:
    length_cm: float
    width_cm: float
    thickness_mm: float
    min_edge_gap_mm: float
    min_joint_offset_fraction: float
