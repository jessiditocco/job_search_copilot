from pydantic import BaseModel


class Email(BaseModel):
    """A Gmail message, simplified to the fields the agent needs."""

    id: str
    thread_id: str
    sender: str
    subject: str
    date: str
    body: str
