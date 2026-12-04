import logging
import sys

from job_search_copilot.integrations.gmail.client import (
    get_email,
    get_gmail_service,
    search_emails,
)
from job_search_copilot.integrations.gmail.errors import EmailParseError
from job_search_copilot.integrations.gmail.models import Email
from job_search_copilot.integrations.gmail.parsing import parse_email

logger = logging.getLogger(__name__)


def fetch_emails(query: str, max_results: int = 10) -> list[Email]:
    """Search the user's emails and return the matching emails, parsed.

    Messages that can't be parsed are logged and skipped, so one malformed
    email doesn't fail the whole search.

    Args:
        query: A Gmail search query, using the same operators as the Gmail
            search box (e.g. "from:recruiter@example.com is:unread").
        max_results: The maximum number of messages to fetch.
    """
    service = get_gmail_service()
    emails = []
    for result in search_emails(service, query, max_results):
        message_id = result.get("id")
        if not message_id:
            continue
        try:
            emails.append(parse_email(get_email(service, message_id)))
        except EmailParseError:
            logger.warning("Skipping unparseable message %s", message_id, exc_info=True)
    return emails


def main() -> None:
    """Manually test by printing parsed emails for a search query.

    Usage:
        uv run python -m job_search_copilot.integrations.gmail.emails "has:attachment"
    """
    logging.basicConfig(level=logging.INFO)
    query = sys.argv[1] if len(sys.argv) > 1 else "in:inbox"
    for email in fetch_emails(query, max_results=3):
        print(email.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
