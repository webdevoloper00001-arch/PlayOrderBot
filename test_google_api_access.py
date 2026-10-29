from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

credentials = service_account.Credentials.from_service_account_file(
    "secrets/google-service-account.json",
    scopes=["https://www.googleapis.com/auth/androidpublisher"]
)

service = build(
    "androidpublisher", "v3",
    credentials=credentials,
    cache_discovery=False
)

try:
    result = service.monetization().onetimeproducts().list(
        packageName="com.imagefiletoolkit.image_file_toolkit"
    ).execute()
    print("NEW API ACCESS SUCCESS")
    print("Products returned:", len(result.get("oneTimeProducts", [])))
except HttpError as e:
    print("API ERROR:", e.resp.status)
    print(e.content.decode("utf-8", errors="replace"))
except Exception as e:
    print("ERROR:", type(e).__name__, str(e))
