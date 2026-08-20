from pathlib import Path
import json
import pytest


CONTRACT = Path(__file__).parent.parent / "contracts" / "proof_gate.py"


def mock_pass(direct_vm, criterion_id="test"):
    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"id": criterion_id, "status": "PASS"},
            ]
        }),
    )


def test_ping(direct_deploy):
    contract = direct_deploy(CONTRACT)
    assert contract.ping() == "proofgate-v2-stage5b"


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
        "audit-case-001",
    )

    assert result["assessment_id"] == 0
    assert result["verdict"] == "PASS"
    assert result["reference"] == "audit-case-001"

    stored = contract.get_assessment(0)

    assert stored["reference"] == "audit-case-001"
    assert stored["verdict"] == "PASS"
    assert len(stored["results"]) == 2


def test_reference_becomes_used_after_assessment(
    direct_deploy,
    direct_vm,
):
    contract = direct_deploy(CONTRACT)
    mock_pass(direct_vm)

    Address = __import__(
        contract.__class__.__module__,
        fromlist=["Address"],
    ).Address
    sender = Address(direct_vm.sender)

    assert contract.is_reference_used(
        sender,
        "reference-001",
    ) is False

    contract.assess(
        "Claim",
        "Evidence",
        [{"id": "test", "rule": "Rule"}],
        "reference-001",
    )

    assert contract.is_reference_used(
        sender,
        "reference-001",
    ) is True


def test_duplicate_reference_is_rejected(
    direct_deploy,
    direct_vm,
):
    contract = direct_deploy(CONTRACT)
    mock_pass(direct_vm)

    contract.assess(
        "Claim",
        "Evidence",
        [{"id": "test", "rule": "Rule"}],
        "duplicate-001",
    )

    with pytest.raises(Exception):
        contract.assess(
            "Another claim",
            "Another evidence",
            [{"id": "test", "rule": "Rule"}],
            "duplicate-001",
        )


def test_same_reference_can_be_used_by_different_callers(
    direct_deploy,
    direct_vm,
    direct_alice,
    direct_bob,
):
    contract = direct_deploy(CONTRACT)
    mock_pass(direct_vm)

    Address = __import__(
        contract.__class__.__module__,
        fromlist=["Address"],
    ).Address

    direct_vm.sender = direct_alice

    contract.assess(
        "Alice claim",
        "Alice evidence",
        [{"id": "test", "rule": "Rule"}],
        "shared-reference",
    )

    assert contract.is_reference_used(
        Address(direct_alice),
        "shared-reference",
    ) is True

    direct_vm.sender = direct_bob

    assert contract.is_reference_used(
        Address(direct_bob),
        "shared-reference",
    ) is False

    contract.assess(
        "Bob claim",
        "Bob evidence",
        [{"id": "test", "rule": "Rule"}],
        "shared-reference",
    )

    assert contract.is_reference_used(
        Address(direct_bob),
        "shared-reference",
    ) is True

    assert contract.get_assessment_count() == 2


def test_empty_reference_rejected(direct_deploy):
    contract = direct_deploy(CONTRACT)

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [{"id": "test", "rule": "Rule"}],
            "",
        )


def test_reference_length_limit(direct_deploy):
    contract = direct_deploy(CONTRACT)

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [{"id": "test", "rule": "Rule"}],
            "x" * 129,
        )


def test_empty_claim_rejected(direct_deploy):
    contract = direct_deploy(CONTRACT)

    with pytest.raises(Exception):
        contract.assess(
            "",
            "Evidence",
            [{"id": "test", "rule": "Rule"}],
            "ref-1",
        )


def test_empty_evidence_rejected(direct_deploy):
    contract = direct_deploy(CONTRACT)

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "",
            [{"id": "test", "rule": "Rule"}],
            "ref-1",
        )


def test_claim_length_limit(direct_deploy):
    contract = direct_deploy(CONTRACT)

    with pytest.raises(Exception):
        contract.assess(
            "x" * 2001,
            "Evidence",
            [{"id": "test", "rule": "Rule"}],
            "ref-1",
        )


def test_evidence_length_limit(direct_deploy):
    contract = direct_deploy(CONTRACT)

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "x" * 12001,
            [{"id": "test", "rule": "Rule"}],
            "ref-1",
        )


def test_criteria_count_limit(direct_deploy):
    contract = direct_deploy(CONTRACT)

    criteria = [
        {"id": f"id_{i}", "rule": "Rule"}
        for i in range(11)
    ]

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            criteria,
            "ref-1",
        )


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
            "ref-1",
        )


def test_invalid_assessment_id_rejected(direct_deploy):
    contract = direct_deploy(CONTRACT)

    with pytest.raises(Exception):
        contract.get_assessment(0)
