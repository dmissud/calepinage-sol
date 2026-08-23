from pytest_bdd import scenarios, then

from domain.cutting_plan import CuttingPlan

scenarios("joint_offset.feature")


@then("aucun joint de deux rangées adjacentes n'est trop proche")
def _aucun_conflit(plan: CuttingPlan) -> None:
    assert plan.validate_joint_offsets() == []
