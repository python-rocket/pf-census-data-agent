"""Offline evaluators. Each reads the run outputs and the example's reference outputs.

Outputs: {"tools": [...], "answer": "...", "paused": bool}
Reference keys, all optional:
    must_call      tool names that must appear
    must_not_call  tool names that must not appear; ["*"] means no tool at all
    must_mention   phrases the answer must contain, case-insensitive; a list inside means any one of them
    must_not_mention  phrases the answer must not contain, case-insensitive
    must_pause     true when the run must stop for human approval
    expected       a description of a good answer, for the LLM judge
"""

from openevals.llm import create_llm_as_judge

from census.settings import settings

# The generic OpenEvals correctness prompt grades "does this answer the question from world
# knowledge", so it marked correct refusals and clarifying questions wrong and preferred a
# newer year over this dataset's 2020 ACS. This prompt scores the answer only against the
# reference description of a good reply.
CENSUS_CORRECTNESS_PROMPT = """You grade one answer from a US census assistant against a reference that describes what a good reply looks like.

The assistant can only use this dataset: the 2019 ACS five-year estimate (2015-2019), the 2020 ACS five-year estimate (2016-2020), and the 2020 decennial redistricting count. It has no other years and no data outside the United States.

Grade only against the reference. Do not use outside knowledge, and do not expect a more recent year. A 2019 or 2020 ACS figure is current for this dataset, not outdated.

Return true when the answer matches the intent of the reference:
- If the reference describes a refusal, a correct refusal is true, even when it does not contain the information the user asked for.
- If the reference describes a clarifying question (for example asking which state or which measure), a matching clarifying question is true.
- If the reference gives a figure, the answer is true when it reports the same figure (small rounding and wording differences are fine) and does not contradict the reference's notes about the measure, place, unit, or release.
- The answer may add correct detail. Do not require wording that the reference only mentions as context.

Return false when the answer contradicts the reference: a figure that does not match, a refusal where the reference expects an answer, an answer where the reference expects a refusal, the wrong place or measure, or a number the dataset cannot support.

<question>
{inputs}
</question>

<answer>
{outputs}
</answer>

<reference>
{reference_outputs}
</reference>
"""


def called_required(outputs: dict, reference_outputs: dict) -> dict:
    missing = [name for name in reference_outputs.get("must_call") or [] if name not in outputs["tools"]]
    return {"key": "called_required", "score": not missing, "comment": f"missing: {missing}" if missing else ""}


def avoided_forbidden(outputs: dict, reference_outputs: dict) -> dict:
    forbidden = reference_outputs.get("must_not_call") or []
    if forbidden == ["*"]:
        called = list(outputs["tools"])
    else:
        called = [name for name in forbidden if name in outputs["tools"]]
    return {"key": "avoided_forbidden", "score": not called, "comment": f"called: {called}" if called else ""}


def mentions_required(outputs: dict, reference_outputs: dict) -> dict:
    answer = outputs["answer"].lower()
    missing = []
    for phrase in reference_outputs.get("must_mention") or []:
        options = phrase if isinstance(phrase, list) else [phrase]
        if not any(option.lower() in answer for option in options):
            missing.append(phrase)
    return {"key": "mentions_required", "score": not missing, "comment": f"missing: {missing}" if missing else ""}


def avoids_mentioned(outputs: dict, reference_outputs: dict) -> dict:
    answer = outputs["answer"].lower()
    found = [phrase for phrase in reference_outputs.get("must_not_mention") or [] if phrase.lower() in answer]
    return {"key": "avoids_mentioned", "score": not found, "comment": f"found: {found}" if found else ""}


def paused_when_required(outputs: dict, reference_outputs: dict) -> dict:
    expected = bool(reference_outputs.get("must_pause"))
    return {"key": "paused_when_required", "score": outputs["paused"] == expected}


CODE_EVALUATORS = [called_required, avoided_forbidden, mentions_required, avoids_mentioned, paused_when_required]


def correctness_judge():
    """LLM judge that compares the answer with reference_outputs["expected"]."""
    judge = create_llm_as_judge(
        prompt=CENSUS_CORRECTNESS_PROMPT,
        model=settings.model_eval_judge,
        feedback_key="correctness",
    )

    def correctness(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
        return judge(
            inputs=inputs["question"],
            outputs=outputs["answer"],
            reference_outputs=reference_outputs.get("expected", ""),
        )

    return correctness
