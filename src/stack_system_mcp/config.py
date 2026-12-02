"""Where this machine talks to, and where the session lives.

TheStack runs one Firebase project for every account, so the project id and the
backend hosts are public constants (they are shipped in the web app's JavaScript
and are not credentials). The *account* is the Firebase user that signs in, and
nothing about that user belongs in this repository.

``STACK_APP_URL`` exists for a future move of the web app; the default is the
Chrome/web app.
"""

from __future__ import annotations

import os

APP_URL = os.environ.get("STACK_APP_URL", "https://app.thestacksystem.com").rstrip("/")
SIGNIN_PATH = "/en/signin"

PROJECT_ID = "the-stack-482f9"
FUNCTIONS_BASE = f"https://us-central1-{PROJECT_ID}.cloudfunctions.net"
FIRESTORE_BASE = (
    f"https://firestore.googleapis.com/v1/projects/{PROJECT_ID}/databases/(default)/documents"
)

# The web app's language. Every callable takes it; English keeps the labels the
# tools are shaped around.
LOCALE = os.environ.get("STACK_LOCALE", "en")

KEYCHAIN_SERVICE = "stack-system-mcp"
KEYCHAIN_ACCOUNT = "default"
