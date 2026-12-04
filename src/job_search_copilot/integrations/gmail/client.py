from __future__ import annotations

import base64
import logging
import sys
from functools import cache
from typing import TYPE_CHECKING

from googleapiclient.discovery import build

from job_search_copilot.integrations.gmail.auth import get_credentials
from job_search_copilot.integrations.gmail.errors import EmailParseError
from job_search_copilot.integrations.gmail.models import Email

if TYPE_CHECKING:
    # Only exists in google-api-python-client-stubs, not at runtime
    from googleapiclient._apis.gmail.v1 import (
        GmailResource,
        Message,
        MessagePart,
        MessagePartHeader,
    )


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


def decode_base64url(data: str) -> str:
    """Decode Gmail's base64url-encoded body data into text."""
    return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")


def extract_body(payload: MessagePart) -> str:
    """Return the email's plain-text body, or "" if it has none.

    An email's parts form a tree: multipart/* parts are containers whose
    children may themselves be containers (e.g. an email with an attachment is
    multipart/mixed > multipart/alternative > text/plain). The nesting depends
    on the sender's mail client, so search the whole tree for the first
    text/plain part rather than assuming a fixed depth.
    """
    to_visit = [payload]
    while to_visit:
        part = to_visit.pop(0)
        # Attached .txt files are also text/plain, but have a filename.
        if part.get("mimeType") == "text/plain" and not part.get("filename"):
            data = part.get("body", {}).get("data")
            if data:
                return decode_base64url(data)
        to_visit.extend(part.get("parts", []))
    return ""


def extract_headers(headers: list[MessagePartHeader]) -> dict:
    """Return the email's subject, sender, and date from its headers.

    Header names are matched case-insensitively, as email headers are
    case-insensitive by spec. Missing headers get placeholder values.
    """
    by_name = {h.get("name", "").lower(): h.get("value", "") for h in headers}
    return {
        "subject": by_name.get("subject", "No Subject"),
        "sender": by_name.get("from", "Unknown Sender"),
        "date": by_name.get("date", "Unknown Date"),
    }


def parse_email(message: Message) -> Email:
    """Parse headers and body from the message and return a canonicalized email."""
    payload = message.get("payload")
    message_id = message.get("id")
    thread_id = message.get("threadId")

    if not message_id:
        raise EmailParseError("Message has no ID")
    if not thread_id:
        raise EmailParseError(f"Message {message_id} has no thread ID")
    if not payload:
        raise EmailParseError(f"Message {message_id} has no payload")

    headers = payload.get("headers")
    if not headers:
        raise EmailParseError(f"Message {message_id} has no headers")
    parsed_headers = extract_headers(headers)

    return Email(
        id=message_id,
        thread_id=thread_id,
        sender=parsed_headers["sender"],
        subject=parsed_headers["subject"],
        date=parsed_headers["date"],
        # HTML-only emails have no text/plain part; fall back to the snippet.
        body=extract_body(payload) or message.get("snippet", ""),
    )


def main() -> None:
    """Manually test the client by printing parsed emails for a search query.

    Usage:
        uv run python -m job_search_copilot.integrations.gmail.client "has:attachment"
    """
    logging.basicConfig(level=logging.INFO)
    query = sys.argv[1] if len(sys.argv) > 1 else "in:inbox"
    service = get_gmail_service()
    for result in search_emails(service, query=query, max_results=3):
        message_id = result.get("id")
        if not message_id:
            continue
        try:
            email = parse_email(get_email(service, message_id))
        except EmailParseError:
            logger.exception("Could not parse message %s", message_id)
            continue
        print(email.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
