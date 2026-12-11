#!/usr/bin/env python3
"""Store a local OpenRouter key without echoing it or putting it in shell history."""
import getpass
import os
from pathlib import Path
import sys
import tempfile


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Run this script in your Mac Terminal so the key can be entered privately.")
    key = getpass.getpass("OpenRouter API key (hidden): ").strip()
    if not key or any(char in key for char in "\r\n\x00"):
        raise SystemExit("No valid key entered. Nothing was changed.")
    root = Path(__file__).resolve().parents[1]
    destination = root / ".env"
    lines = destination.read_text().splitlines() if destination.exists() else []
    updates = {"OPENROUTER_API_KEY": key, "SMALL_WORLD_TAG_ON_SAVE": "1"}
    kept = [line for line in lines if line.split("=", 1)[0].strip() not in updates]
    content = "\n".join(kept + [name + "=" + value for name, value in updates.items()]) + "\n"
    fd, temporary = tempfile.mkstemp(prefix=".env-", dir=root)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as handle:
            handle.write(content)
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print("Saved locally. The key was not displayed and .env is excluded from Git.")
    print("Restart the development server to load it.")


if __name__ == "__main__":
    main()
