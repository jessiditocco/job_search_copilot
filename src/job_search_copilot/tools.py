import json
from pathlib import Path

from google.auth.exceptions import RefreshError, TransportError
from googleapiclient.errors import HttpError
from httplib2 import HttpLib2Error
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from job_search_copilot.integrations.gmail.emails import fetch_emails
from job_search_copilot.mocks.job_listings import SAMPLE_LISTINGS

DEFAULT_EMAIL_RESULTS = 10
MAX_EMAIL_RESULTS = 20
# Recruiter emails older than this are probably stale or the role has been filled.
EMAIL_SEARCH_DAYS = 90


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
                    "description": (
                        "Job title or keywords, e.g. 'backend engineer' or 'python'"
                    ),
                },
                "location": {
                    "type": ["string", "null"],
                    "description": (
                        "City name or 'remote'. Use null to search all locations."
                    ),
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
    {
        "type": "function",
        "name": "search_emails",
        "strict": True,
        "description": (
            "Search the user's Gmail and return matching emails as JSON, "
            "including each email's sender, subject, date, and body. "
            "Use this to find recruiter outreach, interview scheduling, "
            "application updates, or correspondence with a specific company. "
            f"Only emails from the last {EMAIL_SEARCH_DAYS} days are searched. "
            "If the user asks about older emails, explain that only the last "
            f"{EMAIL_SEARCH_DAYS} days can be searched."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "A Gmail search query, using the same operators as the "
                        "Gmail search box. Examples: 'from:honeyhomes.com', "
                        "'\"Honey Homes\"', 'subject:interview', "
                        "'from:(greenhouse.io OR lever.co)'. Results are limited "
                        f"to the last {EMAIL_SEARCH_DAYS} days, so don't add date "
                        "filters reaching further back."
                    ),
                },
                "max_results": {
                    "type": ["integer", "null"],
                    "description": (
                        "Maximum number of emails to return, up to 20. "
                        "Use null for the default of 10."
                    ),
                },
            },
            "required": ["query", "max_results"],
            "additionalProperties": False,
        },
    },
]


def get_job_listings(query, location=None) -> str:
    """Return listings whose title or description match the query.

    Optionally filters to listings whose location contains `location`.
    """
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
    # parents[0] is this file's dir, so the project root is 3 levels up
    file_path = Path(__file__).parents[2] / "data" / "resume.pdf"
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


def search_emails(query: str, max_results: int | None = None) -> str:
    """Search the user's recent Gmail and return the emails as JSON.

    Only emails from the last EMAIL_SEARCH_DAYS days are searched.

    Errors are returned as "Error: ..." strings so the model can react to them
    instead of the agent crashing.

    Args:
        query: A Gmail search query, e.g. "from:honeyhomes.com".
        max_results: The maximum number of emails to return, capped at
            MAX_EMAIL_RESULTS. None uses DEFAULT_EMAIL_RESULTS.
    """
    # If the model adds its own newer_than, Gmail applies both and the stricter
    # one takes effect.
    gmail_query = f"{query} newer_than:{EMAIL_SEARCH_DAYS}d"
    # The model sends null to use the default; cap whatever it asks for.
    max_results = min(max_results or DEFAULT_EMAIL_RESULTS, MAX_EMAIL_RESULTS)
    try:
        emails = fetch_emails(gmail_query, max_results)
    except RefreshError:
        return (
            "Error: Gmail access has expired or been revoked. Tell the user to "
            "delete credentials/token.json and restart the app to sign in again."
        )
    except HttpError as e:
        return f"Error: Gmail request failed ({e.status_code}): {e.reason}"
    # Offline or timed out, either while refreshing the login (TransportError)
    # or while calling the Gmail API (HttpLib2Error, OSError).
    except (TransportError, HttpLib2Error, OSError) as e:
        return f"Error: could not reach Gmail: {e}"
    return json.dumps([email.model_dump() for email in emails])


TOOL_FUNCTIONS = {
    "get_job_listings": get_job_listings,
    "get_resume": get_resume,
    "search_emails": search_emails,
}
