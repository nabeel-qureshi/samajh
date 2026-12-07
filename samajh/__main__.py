"""Start Samajh:  python -m samajh"""
from __future__ import annotations

import argparse
import secrets
import socket
import threading
import webbrowser

import uvicorn

from . import __version__
from .server import create_app


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    ap = argparse.ArgumentParser(prog="samajh", description="Free, offline analytics for beginners.")
    ap.add_argument("--port", type=int, default=0, help="port to use (default: a free one)")
    ap.add_argument("--no-browser", action="store_true", help="don't open the browser automatically")
    args = ap.parse_args()

    port = args.port or free_port()
    key = secrets.token_urlsafe(18)
    url = f"http://127.0.0.1:{port}/?key={key}"
    print(f"\n  Samajh {__version__} is running on this computer only.")
    print(f"  Open this link if your browser didn't open by itself:\n\n    {url}\n")
    print("  Keep this window open while you work. Close it to stop Samajh.\n")
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(create_app(key, port), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
