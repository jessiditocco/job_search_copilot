from __future__ import annotations

import logging
from functools import cache
from typing import TYPE_CHECKING

from googleapiclient.discovery import build

from job_search_copilot.integrations.gmail.auth import get_credentials

if TYPE_CHECKING:
    # Only exists in google-api-python-client-stubs, not at runtime
    from googleapiclient._apis.gmail.v1 import GmailResource, Message

logger = logging.getLogger(__name__)


@cache
def get_gmail_service() -> GmailResource:
    """Build an authenticated client for the Gmail API (v1).

    May open a browser for the user to sign in if there are no valid cached
    credentials (see get_credentials).
    """
    logger.info("Instantiating gmail client")
    creds = get_credentials()
    return build("gmail", "v1", credentials=creds)


def search_emails(
    service: GmailResource, query: str, max_results: int = 10
) -> list[Message]:
    """Search the user's emails and return the IDs of matching messages.

    Each result has only the message's "id" and "threadId". Pass an id to
    get_email to fetch the message's contents.

    Args:
        service: An authenticated Gmail API client from get_gmail_service.
        query: A Gmail search query, using the same operators as the Gmail
            search box (e.g. "from:recruiter@example.com is:unread").
        max_results: The maximum number of messages to fetch.
    """
    response = (
        service
        .users()
        .messages()
        .list(
            userId="me",
            q=query,
            maxResults=max_results,
        )
        .execute()
    )
    return response.get("messages", [])


def get_email(service: GmailResource, message_id: str) -> Message:
    """Fetch the full contents of a single email.

    Args:
        service: An authenticated Gmail API client from get_gmail_service.
        message_id: The message's ID, as returned by search_email_ids.
    """
    return (
        service
        .users()
        .messages()
        .get(
            userId="me",
            id=message_id,
            format="full",
        )
        .execute()
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    service = get_gmail_service()
    # Example query using standard Gmail search operators
    search_emails(service, query="from:ryanjordan@honeyhomes.com is:read")


if __name__ == "__main__":
    main()
