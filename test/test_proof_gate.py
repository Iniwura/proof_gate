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
    assert contract.ping() == "proofgate-v2-stage5c"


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


def test_commitment_is_stored_and_hex(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)
    mock_pass(direct_vm)

    result = contract.assess(
        "Claim",
        "Evidence",
        [{"id": "test", "rule": "Rule"}],
        "commitment-001",
    )

    commitment = result["commitment"]

    assert isinstance(commitment, str)
    assert len(commitment) == 64
    int(commitment, 16)

    stored = contract.get_assessment(0)
    assert stored["commitment"] == commitment


def test_build_commitment_is_deterministic(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    module = __import__(
        contract.__class__.__module__,
        fromlist=["build_commitment"],
    )

    sender = module.Address(direct_vm.sender)

    criteria = [{"id": "test", "rule": "Rule"}]

    first = module.build_commitment(
        sender,
        "ref",
        "Claim",
        "Evidence",
        criteria,
    )

    second = module.build_commitment(
        sender,
        "ref",
        "Claim",
        "Evidence",
        criteria,
    )

    assert first == second


def test_commitment_changes_when_inputs_change(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    module = __import__(
        contract.__class__.__module__,
        fromlist=["build_commitment"],
    )

    sender = module.Address(direct_vm.sender)

    base = module.build_commitment(
        sender,
        "ref",
        "Claim",
        "Evidence",
        [{"id": "test", "rule": "Rule"}],
    )

    changed_claim = module.build_commitment(
        sender,
        "ref",
        "Different claim",
        "Evidence",
        [{"id": "test", "rule": "Rule"}],
    )

    changed_evidence = module.build_commitment(
        sender,
        "ref",
        "Claim",
        "Different evidence",
        [{"id": "test", "rule": "Rule"}],
    )

    changed_reference = module.build_commitment(
        sender,
        "different-ref",
        "Claim",
        "Evidence",
        [{"id": "test", "rule": "Rule"}],
    )

    changed_criteria = module.build_commitment(
        sender,
        "ref",
        "Claim",
        "Evidence",
        [{"id": "test", "rule": "Different rule"}],
    )

    assert base != changed_claim
    assert base != changed_evidence
    assert base != changed_reference
    assert base != changed_criteria


def test_commitment_is_caller_scoped(
    direct_deploy,
    direct_alice,
    direct_bob,
):
    contract = direct_deploy(CONTRACT)

    module = __import__(
        contract.__class__.__module__,
        fromlist=["build_commitment"],
    )

    alice = module.Address(direct_alice)
    bob = module.Address(direct_bob)

    criteria = [{"id": "test", "rule": "Rule"}]

    alice_commitment = module.build_commitment(
        alice,
        "ref",
        "Claim",
        "Evidence",
        criteria,
    )

    bob_commitment = module.build_commitment(
        bob,
        "ref",
        "Claim",
        "Evidence",
        criteria,
    )

    assert alice_commitment != bob_commitment


def test_extra_top_level_result_key_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"id": "test", "status": "PASS"},
            ],
            "extra": "not allowed",
        }),
    )

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [{"id": "test", "rule": "Rule"}],
            "bad-top-level",
        )


def test_extra_result_row_key_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {
                    "id": "test",
                    "status": "PASS",
                    "reasoning": "not allowed",
                },
            ]
        }),
    )

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [{"id": "test", "rule": "Rule"}],
            "bad-row",
        )


def test_non_string_status_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"id": "test", "status": 1},
            ]
        }),
    )

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [{"id": "test", "rule": "Rule"}],
            "bad-status-type",
        )


def test_unknown_status_value_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"id": "test", "status": "MAYBE"},
            ]
        }),
    )

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [{"id": "test", "rule": "Rule"}],
            "bad-status-value",
        )


def test_missing_result_id_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"status": "PASS"},
            ]
        }),
    )

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [{"id": "test", "rule": "Rule"}],
            "missing-id",
        )


def test_missing_result_row_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"id": "first", "status": "PASS"},
            ]
        }),
    )

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [
                {"id": "first", "rule": "First rule"},
                {"id": "second", "rule": "Second rule"},
            ],
            "missing-row",
        )


def test_duplicate_result_id_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        json.dumps({
            "criteria": [
                {"id": "first", "status": "PASS"},
                {"id": "first", "status": "PASS"},
            ]
        }),
    )

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [
                {"id": "first", "rule": "First rule"},
                {"id": "second", "rule": "Second rule"},
            ],
            "duplicate-output-id",
        )


def test_failed_assessment_does_not_mutate_state(
    direct_deploy,
    direct_vm,
):
    contract = direct_deploy(CONTRACT)

    module = __import__(
        contract.__class__.__module__,
        fromlist=["Address"],
    )
    sender = module.Address(direct_vm.sender)

    direct_vm.mock_llm(
        "Evaluate the evidence independently against every criterion.*",
        "not valid json",
    )

    assert contract.get_assessment_count() == 0
    assert contract.is_reference_used(
        sender,
        "failed-reference",
    ) is False

    with pytest.raises(Exception):
        contract.assess(
            "Claim",
            "Evidence",
            [{"id": "test", "rule": "Rule"}],
            "failed-reference",
        )

    assert contract.get_assessment_count() == 0
    assert contract.is_reference_used(
        sender,
        "failed-reference",
    ) is False
