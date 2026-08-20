from pathlib import Path

import pytest


CONTRACT = Path(__file__).parent.parent / "contracts" / "proof_gate.py"


def test_ping(direct_deploy):
    contract = direct_deploy(CONTRACT)

    assert contract.ping() == "proofgate-v2-stage3"


def test_multiple_criteria_consensus(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        '{"criteria":['
        '{"id":"audit_completed","status":"PASS"},'
        '{"id":"before_deadline","status":"PASS"}'
        ']}',
    )

    contract.assess(
        "The audit was completed before August 1, 2026.",
        "The audit report states that the audit was completed on July 20, 2026.",
        [
            {
                "id": "audit_completed",
                "rule": "The evidence must establish that the audit was completed.",
            },
            {
                "id": "before_deadline",
                "rule": "The completion date must be before August 1, 2026.",
            },
        ],
    )

    assert len(direct_vm._captured_validators) == 1

    assert direct_vm.run_validator(index=0) is True


def test_mixed_statuses(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        '{"criteria":['
        '{"id":"audit_completed","status":"PASS"},'
        '{"id":"before_deadline","status":"UNKNOWN"}'
        ']}',
    )

    contract.assess(
        "The audit was completed before August 1, 2026.",
        "The audit was completed, but the evidence contains no completion date.",
        [
            {
                "id": "audit_completed",
                "rule": "The evidence must establish that the audit was completed.",
            },
            {
                "id": "before_deadline",
                "rule": "The completion date must be before August 1, 2026.",
            },
        ],
    )

    assert len(direct_vm._captured_validators) == 1
    assert direct_vm.run_validator(index=0) is True


def test_duplicate_ids_rejected(direct_deploy):
    contract = direct_deploy(CONTRACT)

    with pytest.raises(Exception):
        contract.assess(
            "Test claim",
            "Test evidence",
            [
                {"id": "same", "rule": "First rule"},
                {"id": "same", "rule": "Second rule"},
            ],
        )


def test_malformed_llm_json_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        "this is not json",
    )

    with pytest.raises(Exception):
        contract.assess(
            "Test claim",
            "Test evidence",
            [
                {
                    "id": "test",
                    "rule": "Test evidence must support the claim.",
                }
            ],
        )


def test_wrong_criterion_id_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        '{"criteria":[{"id":"wrong_id","status":"PASS"}]}',
    )

    with pytest.raises(Exception):
        contract.assess(
            "Test claim",
            "Test evidence",
            [
                {
                    "id": "correct_id",
                    "rule": "Test evidence must support the claim.",
                }
            ],
        )
