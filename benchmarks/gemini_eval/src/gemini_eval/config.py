"""Local credential fallback. Verification never constructs an API client."""

import logging
import os
from pathlib import Path

from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parents[4] / ".env"


def configure_api_key(env_file=None):
    """Load only the requested key, never overriding even an empty process entry.

    Use one explicit file, without directory searching, interpolation, shell execution,
    importing other settings, logging, or persisting the file/value in any output.
    """
    if "GEMINI_API_KEY" not in os.environ:
        path = ENV_FILE if env_file is None else Path(env_file)
        logger = logging.getLogger("dotenv.main")
        was_disabled = logger.disabled
        try:
            logger.disabled = True
            if path.is_file():
                value = dotenv_values(
                    path, verbose=False, interpolate=False, encoding="utf-8-sig"
                ).get("GEMINI_API_KEY")
                if value is not None:
                    os.environ.setdefault("GEMINI_API_KEY", value)
        except (OSError, UnicodeError, ValueError):
            # Deliberately omit exception details and credential-file contents.
            pass
        finally:
            logger.disabled = was_disabled
    return bool(os.environ.get("GEMINI_API_KEY", "").strip())


def main():
    print("configured" if configure_api_key() else "missing")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
