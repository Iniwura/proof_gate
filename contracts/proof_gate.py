# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *


class ProofGate(gl.Contract):

    @gl.public.view
    def ping(self) -> str:
        return "proofgate-v2-stage2"

    @gl.public.write
    def assess(
        self,
        claim: str,
        evidence: str,
        criterion: str,
    ) -> None:

        prompt = (
            "You are evaluating evidence against one criterion.\n\n"
            "CLAIM:\n"
            + claim
            + "\n\nEVIDENCE:\n"
            + evidence
            + "\n\nCRITERION:\n"
            + criterion
            + "\n\nReturn exactly one word: PASS, FAIL, or UNKNOWN.\n"
            "PASS means the evidence establishes the criterion.\n"
            "FAIL means the evidence establishes that the criterion is not satisfied.\n"
            "UNKNOWN means the evidence is insufficient to determine either."
        )

        def leader_fn():
            return gl.nondet.exec_prompt(prompt)

        def validator_fn(leader_result):
            if not isinstance(leader_result, gl.vm.Return):
                return False

            leader_answer = leader_result.calldata

            if leader_answer not in ("PASS", "FAIL", "UNKNOWN"):
                return False

            validator_answer = gl.nondet.exec_prompt(prompt)

            if validator_answer not in ("PASS", "FAIL", "UNKNOWN"):
                return False

            return validator_answer == leader_answer

        gl.vm.run_nondet(
            leader_fn,
            validator_fn,
        )
