from pytest_bdd import parsers, scenarios, then

from domain.cutting_plan import CuttingPlan

scenarios("internal_obstacle.feature")


@then(parsers.parse("la rangée {index:d} comporte {count:d} segments distincts"))
def _rangee_comporte_n_segments(plan: CuttingPlan, index: int, count: int) -> None:
    assert len(plan.rows[index].segments) == count


@then("ces segments encadrent l'obstacle de part et d'autre")
def _segments_encadrent_l_obstacle(plan: CuttingPlan) -> None:
    row = plan.rows[1]
    intervals = [segment.interval for segment in row.segments]
    assert intervals == [(-300.0, -150.0), (-100.0, 0.0)]
