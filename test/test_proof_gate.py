from pathlib import Path
import json
import pytest


CONTRACT = Path(__file__).parent.parent / "contracts" / "proof_gate.py"


def test_ping(direct_deploy):
    contract = direct_deploy(CONTRACT)

    assert contract.ping() == "proofgate-v2-stage4"


def test_assessment_is_stored(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"id": "audit_completed", "status": "PASS"},
                {"id": "before_deadline", "status": "PASS"},
            ]
        }),
    )

    result = contract.assess(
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

    assert result["assessment_id"] == 0
    assert result["verdict"] == "PASS"
    assert contract.get_assessment_count() == 1

    stored = contract.get_assessment(0)

    assert stored["id"] == 0
    assert stored["verdict"] == "PASS"
    assert stored["claim"] == "The audit was completed before August 1, 2026."
    assert len(stored["results"]) == 2
    assert stored["results"][0]["status"] == "PASS"
    assert stored["results"][1]["status"] == "PASS"


def test_fail_overrides_pass(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"id": "identity", "status": "PASS"},
                {"id": "deadline", "status": "FAIL"},
            ]
        }),
    )

    result = contract.assess(
        "Submission satisfies all requirements.",
        "Identity is verified but submission was late.",
        [
            {"id": "identity", "rule": "Identity must be verified."},
            {"id": "deadline", "rule": "Submission must be on time."},
        ],
    )

    assert result["verdict"] == "FAIL"
    assert contract.get_assessment(0)["verdict"] == "FAIL"


def test_unknown_when_no_fail_exists(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"id": "identity", "status": "PASS"},
                {"id": "deadline", "status": "UNKNOWN"},
            ]
        }),
    )

    result = contract.assess(
        "Submission satisfies all requirements.",
        "Identity is verified but no timestamp is provided.",
        [
            {"id": "identity", "rule": "Identity must be verified."},
            {"id": "deadline", "rule": "Submission must be on time."},
        ],
    )

    assert result["verdict"] == "UNKNOWN"


def test_multiple_assessments_receive_sequential_ids(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"id": "test", "status": "PASS"},
            ]
        }),
    )

    first = contract.assess(
        "First claim",
        "First evidence",
        [{"id": "test", "rule": "Evidence must support the claim."}],
    )

    second = contract.assess(
        "Second claim",
        "Second evidence",
        [{"id": "test", "rule": "Evidence must support the claim."}],
    )

    assert first["assessment_id"] == 0
    assert second["assessment_id"] == 1
    assert contract.get_assessment_count() == 2

    assert contract.get_assessment(0)["claim"] == "First claim"
    assert contract.get_assessment(1)["claim"] == "Second claim"


def test_duplicate_ids_rejected(direct_deploy):
    contract = direct_deploy(CONTRACT)

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [
                {"id": "same", "rule": "First rule"},
                {"id": "same", "rule": "Second rule"},
            ],
        )


def test_invalid_assessment_id_rejected(direct_deploy):
    contract = direct_deploy(CONTRACT)

    with pytest.raises(Exception):
        contract.get_assessment(0)
