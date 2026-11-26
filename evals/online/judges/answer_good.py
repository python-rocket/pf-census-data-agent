"""Judge whether the census answer is a good reply. The score is yes or no.

FILTER selects the runs. SAMPLING_RATE is the fraction of those runs to score. MODEL is the
judge model. The prompt uses the whole run input and the whole run output.
"""

FILTER = "eq(is_root, true)"
SAMPLING_RATE = 1
MODEL = "gpt-6-sol"

PROMPT = """You check whether the census assistant's final answer is a good reply to the user's question.

A good answer is relevant, names the place and the measure when a number is given, and does not invent a figure that the run does not support.
Say yes only when the answer is a good reply. Say no when it is empty, off topic, or wrong.

<input>
{{input}}
</input>

<output>
{{output}}
</output>
"""

SCHEMA = {
    "title": "extract",
    "description": "Decide if the answer is good.",
    "type": "object",
    "properties": {
        "comment": {"type": "string", "description": "Reason for the score"},
        "answer_good": {
            "type": "boolean",
            "description": "True when the answer is a good reply. False when it is not.",
        },
    },
    "required": ["answer_good", "comment"],
    "strict": True,
}
