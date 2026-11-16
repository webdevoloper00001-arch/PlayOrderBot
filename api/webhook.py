"""
Vercel Python Serverless Function Entrypoint for PlayOrderBot Telegram Webhook.
"""

from pathlib import Path
import sys

ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.webhook import WebhookHTTPRequestHandler


class handler(WebhookHTTPRequestHandler):
    """Vercel @vercel/python HTTP request handler."""
