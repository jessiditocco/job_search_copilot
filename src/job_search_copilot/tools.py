import json
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from job_search_copilot.mocks.job_listings import SAMPLE_LISTINGS

tools = [
    {
        "type": "function",
        "name": "get_job_listings",
        "strict": True,
        "description": (
            "Fetch current job listings matching a search query. "
            "Use this when you need listings to evaluate against a user's resume"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Job title or keywords, e.g. 'backend engineer' or 'python'",
                },
                "location": {
                    "type": ["string", "null"],
                    "description": "City name or 'remote'. Use null to search all locations.",
                },
            },
            "required": ["query", "location"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "get_resume",
        "strict": True,
        "description": (
            "Read the user's resume and return its full text. "
            "Call this before evaluating job listings so you can compare "
            "them against the user's skills and experience."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        },
    },
]


def get_job_listings(query, location=None) -> str:
    """Return listings whose title or description match the query, optionally filtered by location."""
    keywords = query.lower().split()
    results = []
    for job in SAMPLE_LISTINGS:
        text = f"{job['title']} {job['description']}".lower()
        if not any(word in text for word in keywords):
            continue
        if location and location.lower() not in job["location"].lower():
            continue
        results.append(job)
    return json.dumps(obj=results)


def get_resume() -> str:
    """Fetch and read resume from local filepath."""
    # parents is 0th index, so 2 up is index 1
    file_path = Path(__file__).parents[1] / "data" / "resume.pdf"
    try:
        reader = PdfReader(file_path)
    except FileNotFoundError:
        return f"Error: resume not found at {file_path}"
    except PdfReadError as e:
        return f"Error: could not read resume PDF: {e}"

    resume = []
    for pages in reader.pages:
        resume.append(pages.extract_text())

    text = "\n".join(resume).strip()
    if not text:
        return (
            "Error: no text could be extracted from the resume "
            "(it may be a scanned image)"
        )
    return text


# def get_preferences():
#     pass


TOOL_FUNCTIONS = {
    "get_job_listings": get_job_listings,
    "get_resume": get_resume,
}
