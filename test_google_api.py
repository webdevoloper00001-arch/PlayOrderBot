from google.oauth2 import service_account
from googleapiclient.discovery import build

KEY_FILE = "secrets/google-service-account.json"
SCOPES = ["https://www.googleapis.com/auth/androidpublisher"]

try:
    credentials = service_account.Credentials.from_service_account_file(
        KEY_FILE, scopes=SCOPES
    )
    service = build(
        "androidpublisher", "v3",
        credentials=credentials,
        cache_discovery=False
    )
    print("SUCCESS: Credentials loaded and API client created.")
    print("Service account:", credentials.service_account_email)
    print("Next: API access must be verified separately.")
except Exception as exc:
    print("ERROR:", type(exc).__name__, str(exc))
