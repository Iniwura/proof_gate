# ProofGate

ProofGate is an evidence-verification primitive built on GenLayer.

It lets applications submit a claim, supporting evidence, explicit verification criteria, and a caller-scoped reference. GenLayer validators independently evaluate the evidence against every criterion and reach consensus on a structured result.

Successful assessments are persisted onchain with their verdict, criterion-level results, submitter, reference, and deterministic commitment.

## Why ProofGate

Traditional smart contracts are good at verifying deterministic facts already available in machine-readable form.

They cannot easily make decisions that require interpreting unstructured evidence.

ProofGate targets questions such as:

- Did an audit report establish that an audit was completed?
- Does submitted documentation satisfy every requirement of a grant?
- Was a milestone completed before its deadline?
- Does a report satisfy several independent compliance requirements?
- Should an application proceed based on the evidence supplied?

These decisions normally require a human reviewer or centralized service.

ProofGate turns that interpretation into a GenLayer consensus decision.

## How It Works

Every assessment contains four inputs:

1. Claim
2. Evidence
3. Criteria
4. Reference

Example:

```json
{
  "claim": "The audit was completed before August 1, 2026.",
  "evidence": "The audit report states that the audit was completed on July 20, 2026.",
  "criteria": [
    {
      "id": "audit_completed",
      "rule": "The evidence must establish that the audit was completed."
    },
    {
      "id": "before_deadline",
      "rule": "The completion date must be before August 1, 2026."
    }
  ],
  "reference": "audit-case-001"
}
## Why GenLayer

The important part of ProofGate is not simply storing an assessment.

It is reaching consensus over evidence that requires interpretation.

A traditional smart contract cannot independently understand an audit report, policy document, written explanation, application, or similar unstructured evidence.

Using a single offchain AI would introduce a trusted decision maker.

ProofGate instead uses GenLayer's nondeterministic execution model:

```python
gl.vm.run_nondet(
    leader_fn,
    validator_fn,
)
```

The leader produces an assessment. Validators independently perform the same evaluation before accepting or rejecting the result.

## Strict Consensus Output

ProofGate accepts only a strict result schema:

```json
{
  "criteria": [
    {
      "id": "criterion_id",
      "status": "PASS"
    }
  ]
}
```

The contract validates:

- Exact top-level schema
- Exact criterion result schema
- Expected number of results
- Criterion IDs
- Criterion ordering
- Status type
- Allowed status values

Malformed or unexpected model output is rejected.

## Persistent Assessments

Successful assessments store:

- Assessment ID
- Claim
- Evidence
- Criteria
- Criterion-level results
- Overall verdict
- Submitter
- Reference
- Commitment

Available read methods include:

```text
get_assessment_count()
get_assessment(assessment_id)
is_reference_used(submitter, reference)
```

## Caller-Scoped References

Every assessment includes a caller-supplied reference.

References are unique per submitter.

For example:

```text
Alice + audit-001 = allowed
Alice + audit-001 again = rejected
Bob + audit-001 = allowed
```

This prevents duplicate submissions from the same caller without requiring references to be globally unique.

## Deterministic Commitments

Every successful assessment receives a deterministic Keccak-256 commitment.

The commitment binds:

- Submitter
- Reference
- Claim
- Evidence
- Criteria

Changing any of these inputs changes the commitment.

This provides a deterministic fingerprint for the exact assessment request.

## Input Validation

ProofGate enforces explicit bounds for:

- Claim length
- Evidence length
- Number of criteria
- Criterion ID length
- Criterion rule length
- Reference length

Empty required fields and duplicate criterion IDs are rejected.

## Failure Safety

Failed assessments do not partially mutate contract state.

If an assessment fails:

- `assessment_count` is not incremented.
- No assessment is stored.
- The caller's reference is not consumed.

This allows a caller to safely retry a failed assessment.
## Bradbury Deployment

ProofGate Stage 5C is deployed on the GenLayer Bradbury testnet.

Contract address:

```text
0x0EC8da04bc8Af252835f468688ABCC5D2Fec15eF
```

Network:

```text
GenLayer Bradbury
```

RPC:

```text
https://rpc-bradbury.genlayer.com
```

A live Bradbury assessment successfully produced and persisted:

```text
Verdict: PASS

audit_completed: PASS
before_deadline: PASS
```

The stored assessment contains its claim, evidence, criteria, criterion-level results, verdict, submitter, caller-scoped reference, and deterministic commitment.

## Verified Bradbury Assessment

Example persisted assessment:

```text
Claim:
The audit was completed before August 1, 2026.

Evidence:
The audit report states that the audit was completed on July 20, 2026.

Reference:
bradbury-stage5c-001

Results:
audit_completed: PASS
before_deadline: PASS

Verdict:
PASS
```

## Reading From Bradbury

Check the contract:

```bash
genlayer call \
  0x0EC8da04bc8Af252835f468688ABCC5D2Fec15eF \
  ping \
  --rpc https://rpc-bradbury.genlayer.com
```

Get the assessment count:

```bash
genlayer call \
  0x0EC8da04bc8Af252835f468688ABCC5D2Fec15eF \
  get_assessment_count \
  --rpc https://rpc-bradbury.genlayer.com
```

Read assessment `0`:

```bash
genlayer call \
  0x0EC8da04bc8Af252835f468688ABCC5D2Fec15eF \
  get_assessment \
  --rpc https://rpc-bradbury.genlayer.com \
  --args 0
```

## Submit an Assessment

Example:

```bash
genlayer write \
  0x0EC8da04bc8Af252835f468688ABCC5D2Fec15eF \
  assess \
  --rpc https://rpc-bradbury.genlayer.com \
  --args \
  "The audit was completed before August 1, 2026." \
  "The audit report states that the audit was completed on July 20, 2026." \
  '[{"id":"audit_completed","rule":"The evidence must establish that the audit was completed."},{"id":"before_deadline","rule":"The completion date must be before August 1, 2026."}]' \
  "my-audit-reference"
```

The reference must not have already been successfully used by the same caller.
## Tests

ProofGate uses `genlayer-test` direct-mode tests.

Run:

```bash
python3 -m py_compile contracts/proof_gate.py
gltest test/test_proof_gate.py -v
```

Current test status:

```text
26 passed
```

The test suite covers:

- Successful assessment persistence
- Multi-criterion consensus
- PASS, FAIL, and UNKNOWN verdict derivation
- Caller-scoped references
- Duplicate-reference rejection
- Same reference usage by different callers
- Deterministic commitments
- Caller-bound commitments
- Input length limits
- Criteria count limits
- Duplicate criterion IDs
- Malformed LLM JSON rejection
- Invalid status rejection
- Unexpected schema fields
- Missing criterion results
- Duplicate result IDs
- Incorrect criterion IDs
- Failed-assessment storage safety
- Failed-assessment reference safety

## Repository Structure

```text
proofgate-v2/
├── contracts/
│   └── proof_gate.py
├── test/
│   └── test_proof_gate.py
├── deploy/
├── app/
├── requirements.txt
├── package.json
└── README.md
```

The intelligent contract is located at:

```text
contracts/proof_gate.py
```

## Current Scope

ProofGate is designed as a general verification primitive rather than a domain-specific application.

The integrating application defines the claim, evidence, and explicit criteria. ProofGate provides the GenLayer consensus-backed assessment layer.

Potential integrations include:

- Milestone verification
- Grant reviews
- Audit verification
- Compliance workflows
- Attestations
- Application reviews
- Evidence-gated actions

## Status

- Intelligent contract implemented
- 26 direct-mode tests passing
- Multi-criterion consensus implemented
- Persistent assessments implemented
- Caller-scoped references implemented
- Deterministic Keccak-256 commitments implemented
- Input and output validation implemented
- Failure-state safety tested
- Deployed and exercised on Bradbury

## License

MIT
