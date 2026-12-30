"""
Store a Garmin Connect Personal API key for the downloader.

The script prompts the user for their API key, verifies it against Garmin's
servers and then saves it to a file only the user can read.
"""

import os
import sys
from getpass import getpass

import requests
from garmin_personal_api import (
    DEFAULT_API_KEY_FILE,
    GarminPersonalApiError,
    PersonalApiAuthenticator,
)


def save_api_key(api_key):
    """
    Save the API key to the default key file, readable by the user only.

    :param api_key: The Garmin Connect Personal API key
    :return: Path of the file the key was written to
    """
    path = DEFAULT_API_KEY_FILE.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)

    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as key_file:
        key_file.write(api_key)

    # The mode passed to os.open is ignored if the file already existed.
    path.chmod(0o600)

    return path


def main():
    """
    Main entry point for the Garmin authentication script.

    Prompts the user for their Personal API key, checks that Garmin accepts
    it, and saves it. An existing key is kept if the new one is rejected.
    """
    api_key = getpass("Enter Garmin Connect Personal API key: ").strip()

    try:
        with PersonalApiAuthenticator() as authenticator:
            authenticator.obtain_token(api_key, force_refresh=True)

        path = save_api_key(api_key)
    except (GarminPersonalApiError, requests.RequestException, OSError) as exc:
        sys.exit(f"Authentication failed: {exc}")

    print(f"Authentication successful! API key saved to {path}")


if __name__ == "__main__":
    main()
