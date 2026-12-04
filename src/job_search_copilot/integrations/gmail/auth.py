"""
https://developers.google.com/workspace/gmail/api/quickstart/python
"""

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def get_credentials() -> Credentials:
    """Get OAuth credentials for read-only access to the user's Gmail.

    Loads cached credentials from credentials/token.json, refreshing them if
    they have expired. If there are no usable cached credentials, opens a
    browser so the user can authorize the app using credentials/credentials.json.
    Any new or refreshed credentials are saved back to token.json.
    """
    project_root = Path(__file__).resolve().parents[4]
    cred_path = project_root / "credentials" / "credentials.json"
    token_path = project_root / "credentials" / "token.json"

    creds = None

    # The file token.json stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first
    # time.
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(
            str(token_path),
            SCOPES,
        )

    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(cred_path),
                SCOPES,
            )
            creds = flow.run_local_server(port=0)
            # run_local_server is typed as a union, but this flow always
            # returns OAuth user credentials.
            if not isinstance(creds, Credentials):
                raise TypeError(f"Unexpected credentials type: {type(creds)}")

        token_path.write_text(creds.to_json())
    return creds
