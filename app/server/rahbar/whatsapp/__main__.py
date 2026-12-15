"""Deployment entry point for the course website and WhatsApp."""

import argparse
import os
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles

from .app import create_whatsapp_app
from .public import WebhookOnly

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--webhook-only", action="store_true", help="Expose only the webhook on port 8001"
    )
    args = parser.parse_args()
    application = create_whatsapp_app()
    port = os.environ.get("PORT")
    if port and not args.webhook_only:
        dist = Path("app/web/.cache/dist")
        if dist.is_dir():
            application.mount("/", StaticFiles(directory=dist, html=True), name="web")
    # Meta's verification request contains the verify token in its query string.
    uvicorn.run(
        WebhookOnly(application) if args.webhook_only else application,
        host="0.0.0.0" if port and not args.webhook_only else "127.0.0.1",
        port=8001 if args.webhook_only else int(port or 8000),
        access_log=False,
    )
