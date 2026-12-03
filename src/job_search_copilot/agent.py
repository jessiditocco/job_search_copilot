import json
import logging

from dotenv import load_dotenv
from openai import OpenAI
from openai.types.responses.response import Response

from job_search_copilot.tools import TOOL_FUNCTIONS, tools

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()

client = OpenAI()

MODEL = "gpt-5-mini"
MAX_ITERATIONS = 10
MAX_OUTPUT_TOKENS = 8000


def call_llm(messages, tools=None):
    """Make an API call to LLM via OpenAI Python SDK."""
    resp: Response = client.responses.create(
        model=MODEL,
        input=messages,
        tools=tools or [],
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )
    if resp.usage:
        logger.info(
            "Token usage: input=%s, output=%s, total=%s",
            resp.usage.input_tokens,
            resp.usage.output_tokens,
            resp.usage.total_tokens,
        )
    if resp.status == "incomplete":
        raise RuntimeError(f"Incomplete response: {resp.incomplete_details}")

    return resp


if __name__ == "__main__":
    input_messages = [
        {
            "role": "user",
            "content": (
                "Read my resume, then find job listings that match my experience. "
                "Rank the best fits and, for each one, explain why it's a match "
                "and any gaps I should address."
            ),
        }
    ]

    for _ in range(MAX_ITERATIONS):
        response: Response = call_llm(input_messages, tools)
        input_messages += response.output

        function_calls = [
            item for item in response.output if item.type == "function_call"
        ]
        if not function_calls:
            break

        for call in function_calls:
            args = json.loads(call.arguments)
            output = TOOL_FUNCTIONS[call.name](**args)
            input_messages.append({
                "type": "function_call_output",
                "call_id": call.call_id,
                "output": output,
            })
    else:
        raise RuntimeError(
            f"Hit max iterations:{MAX_ITERATIONS} without a final answer"
        )

    print(response.output_text)
