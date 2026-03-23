import os

from dotenv import load_dotenv

load_dotenv()
API_KEYS_ENV = os.getenv("API_KEYS", "default_api_key")
if not API_KEYS_ENV:
    raise RuntimeError("API_KEYS environment variable is not set.")
API_KEYS = [key.strip() for key in API_KEYS_ENV.split(",")]
