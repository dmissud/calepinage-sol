from domain.plank import Plank


def test_plank_expose_ses_attributs() -> None:
    plank = Plank(
        length_cm=129.1,
        width_cm=19.3,
        thickness_mm=8.0,
        min_edge_gap_mm=8.0,
        min_joint_offset_fraction=0.333,
    )

    assert plank.length_cm == 129.1
    assert plank.width_cm == 19.3
    assert plank.thickness_mm == 8.0
    assert plank.min_edge_gap_mm == 8.0
    assert plank.min_joint_offset_fraction == 0.333
