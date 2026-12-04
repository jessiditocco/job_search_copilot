from __future__ import annotations

import base64
import binascii
from typing import TYPE_CHECKING

from job_search_copilot.integrations.gmail.errors import EmailParseError
from job_search_copilot.integrations.gmail.models import Email

if TYPE_CHECKING:
    # Only exists in google-api-python-client-stubs, not at runtime
    from googleapiclient._apis.gmail.v1 import (
        Message,
        MessagePart,
        MessagePartHeader,
    )


def decode_base64url(data: str) -> str:
    """Decode Gmail's base64url-encoded body data into text."""
    try:
        raw = base64.urlsafe_b64decode(data)
    except binascii.Error as e:
        raise EmailParseError("Email body is not valid base64url") from e
    return raw.decode("utf-8", errors="replace")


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
