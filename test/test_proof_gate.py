from pathlib import Path


CONTRACT = Path(__file__).parent.parent / "contracts" / "proof_gate.py"


def test_ping(direct_deploy):
    contract = direct_deploy(CONTRACT)

    assert contract.ping() == "proofgate-v2-stage2"


def test_assess_pass(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.check_pickling = True

    direct_vm.mock_llm(
        "You are evaluating evidence against one criterion.*",
        "PASS",
    )

    contract.assess(
        "The audit was completed before August 1, 2026.",
        "The audit report states that the audit was completed on July 20, 2026.",
        "The audit must have been completed before August 1, 2026.",
    )

    assert len(direct_vm._captured_validators) == 1
    assert direct_vm.run_validator(leader_result="PASS") is True


def test_assess_unknown(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.check_pickling = True

    direct_vm.mock_llm(
        "You are evaluating evidence against one criterion.*",
        "UNKNOWN",
    )

    contract.assess(
        "The audit was completed before August 1, 2026.",
        "An audit was performed.",
        "The audit must have been completed before August 1, 2026.",
    )

    assert len(direct_vm._captured_validators) == 1
    assert direct_vm.run_validator(leader_result="UNKNOWN") is True
