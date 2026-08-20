# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *
import json
import typing


def parse_result(raw, expected_ids: list[str]) -> list[dict]:
    if isinstance(raw, str):
        data = json.loads(raw)
    elif isinstance(raw, dict):
        data = raw
    else:
        raise ValueError("LLM result must be JSON text or an object")

    if not isinstance(data, dict):
        raise ValueError("result must be an object")

    if set(data.keys()) != {"criteria"}:
        raise ValueError("invalid top-level schema")

    rows = data["criteria"]

    if not isinstance(rows, list):
        raise ValueError("criteria must be a list")

    if len(rows) != len(expected_ids):
        raise ValueError("wrong number of criteria")

    parsed = []

    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError("criterion result must be an object")

        if set(row.keys()) != {"id", "status"}:
            raise ValueError("invalid criterion schema")

        criterion_id = row["id"]
        status = row["status"]

        if not isinstance(criterion_id, str):
            raise ValueError("id must be a string")

        if not isinstance(status, str):
            raise ValueError("status must be a string")

        if criterion_id != expected_ids[index]:
            raise ValueError("criterion IDs or order do not match")

        if status not in ("PASS", "FAIL", "UNKNOWN"):
            raise ValueError("invalid status")

        parsed.append({
            "id": criterion_id,
            "status": status,
        })

    return parsed


def derive_verdict(rows: list[dict]) -> str:
    statuses = [row["status"] for row in rows]

    if "FAIL" in statuses:
        return "FAIL"

    if "UNKNOWN" in statuses:
        return "UNKNOWN"

    return "PASS"


@allow_storage
class Assessment:
    claim: str
    evidence: str
    criteria: str
    results: str
    verdict: str
    submitter: Address


class ProofGate(gl.Contract):
    assessment_count: u256
    assessments: TreeMap[u256, Assessment]

    def __init__(self):
        self.assessment_count = u256(0)

    @gl.public.view
    def ping(self) -> str:
        return "proofgate-v2-stage4"

    @gl.public.write
    def assess(
        self,
        claim: str,
        evidence: str,
        criteria: list[dict],
    ) -> typing.Any:

        expected_ids = []

        for criterion in criteria:
            if not isinstance(criterion, dict):
                raise gl.vm.UserError("criterion must be an object")

            if set(criterion.keys()) != {"id", "rule"}:
                raise gl.vm.UserError("criterion must contain id and rule")

            criterion_id = criterion["id"]
            rule = criterion["rule"]

            if not isinstance(criterion_id, str) or not criterion_id:
                raise gl.vm.UserError("invalid criterion id")

            if not isinstance(rule, str) or not rule:
                raise gl.vm.UserError("invalid criterion rule")

            if criterion_id in expected_ids:
                raise gl.vm.UserError("duplicate criterion id")

            expected_ids.append(criterion_id)

        if len(expected_ids) == 0:
            raise gl.vm.UserError("at least one criterion is required")

        prompt = (
            "Evaluate the evidence independently against every criterion.\n\n"
            "CLAIM:\n"
            + claim
            + "\n\nEVIDENCE:\n"
            + evidence
            + "\n\nCRITERIA:\n"
            + json.dumps(criteria)
            + "\n\nReturn JSON only in exactly this form:\n"
            '{"criteria":[{"id":"criterion_id","status":"PASS"}]}\n\n'
            "Return exactly one row for every criterion, in the same order.\n"
            "Use the exact criterion IDs supplied.\n"
            "Allowed statuses are PASS, FAIL, or UNKNOWN.\n"
            "PASS means the evidence establishes the criterion.\n"
            "FAIL means the evidence establishes that the criterion is not satisfied.\n"
            "UNKNOWN means the evidence is insufficient to determine either."
        )

        def leader_fn():
            raw = gl.nondet.exec_prompt(prompt)
            return parse_result(raw, expected_ids)

        def validator_fn(leader_result):
            if not isinstance(leader_result, gl.vm.Return):
                return False

            try:
                raw = gl.nondet.exec_prompt(prompt)
                independent = parse_result(raw, expected_ids)
            except Exception:
                return False

            leader_rows = leader_result.calldata

            if not isinstance(leader_rows, list):
                return False

            if len(leader_rows) != len(independent):
                return False

            for index in range(len(independent)):
                leader_row = leader_rows[index]
                validator_row = independent[index]

                if not isinstance(leader_row, dict):
                    return False

                if leader_row.get("id") != validator_row["id"]:
                    return False

                if leader_row.get("status") != validator_row["status"]:
                    return False

            return True

        rows = gl.vm.run_nondet(
            leader_fn,
            validator_fn,
        )

        verdict = derive_verdict(rows)
        assessment_id = self.assessment_count

        assessment = Assessment()
        assessment.claim = claim
        assessment.evidence = evidence
        assessment.criteria = json.dumps(criteria)
        assessment.results = json.dumps(rows)
        assessment.verdict = verdict
        assessment.submitter = gl.message.sender_address

        self.assessments[assessment_id] = assessment
        self.assessment_count += u256(1)

        return {
            "assessment_id": int(assessment_id),
            "verdict": verdict,
            "criteria": rows,
        }

    @gl.public.view
    def get_assessment_count(self) -> u256:
        return self.assessment_count

    @gl.public.view
    def get_assessment(self, assessment_id: u256) -> typing.Any:
        if assessment_id >= self.assessment_count:
            raise gl.vm.UserError("assessment does not exist")

        assessment = self.assessments[assessment_id]

        return {
            "id": int(assessment_id),
            "claim": assessment.claim,
            "evidence": assessment.evidence,
            "criteria": json.loads(assessment.criteria),
            "results": json.loads(assessment.results),
            "verdict": assessment.verdict,
            "submitter": str(assessment.submitter),
        }
