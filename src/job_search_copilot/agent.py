import json
import logging
import sys

from dotenv import load_dotenv
from openai import OpenAI
from openai.types.responses.response import Response

from job_search_copilot.prompts import get_instructions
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
        instructions=get_instructions(),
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


def run_agent(prompt: str) -> str | None:
    """Run the agent until it produces a final answer."""

    messages = [{"role": "user", "content": prompt}]
    for iteration in range(MAX_ITERATIONS):
        logger.info(
            "Agent iteration %s/%s",
            iteration + 1,
            MAX_ITERATIONS,
        )
        response = call_llm(messages=messages, tools=tools)

        # Preserve all output, including reasonsing items.
        messages += response.output

        # Identify all requested function calls.
        function_calls = [
            item for item in response.output if item.type == "function_call"
        ]

        # No more tool calls: return the final answer.
        if not function_calls:
            if response.output_text:
                return response.output_text
            raise RuntimeError("No tool calls or final text returned")

        # Execute each requested tool.
        for item in function_calls:
            args = json.loads(item.arguments)

            logger.info("Calling tool: %s with arguments %s", item.name, args)

            result = TOOL_FUNCTIONS[item.name](**args)

            # Ensure the tool output is a string.
            if not isinstance(result, str):
                result = json.dumps(result)

            messages.append({
                "type": "function_call_output",
                "call_id": item.call_id,
                "output": result,
            })

    # If there are still tool calls but we've hit max iteration, stop loop to prevent
    # high token usage.
    raise RuntimeError(f"Hit max iterations: {MAX_ITERATIONS} without a final answer")


if __name__ == "__main__":
    # Usage: uv run python -m job_search_copilot.agent "Any new recruiter emails?"
    prompt = " ".join(sys.argv[1:]) or (
        "Read my resume, then find job listings that match my experience. "
        "Rank the best fits and, for each one, explain why it's a match "
        "and any gaps I should address."
    )
    print(run_agent(prompt))
