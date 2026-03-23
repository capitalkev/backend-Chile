# infrastructure/config.py
import os
import json
from pathlib import Path

# Esto detecta la raíz de tu proyecto automáticamente
ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings:
    GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
    DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive"]

    # Secrets como JSON (Cloud Run) o rutas locales
    @staticmethod
    def get_firebase_credentials():
        """Retorna dict de credenciales Firebase desde env var o archivo"""
        json_str = os.getenv("FIREBASE_SERVICE_ACCOUNT")
        if json_str:
            return json.loads(json_str)
        # Fallback a archivo local
        path = ROOT_DIR / "infrastructure" / "gmail" / "serviceAccountKey.json"
        if path.exists():
            with open(path) as f:
                return json.load(f)
        raise FileNotFoundError("No se encontró credencial Firebase")

    @staticmethod
    def get_drive_credentials():
        """Retorna dict de credenciales Drive desde env var o archivo"""
        json_str = os.getenv("DRIVE_SERVICE_ACCOUNT")
        if json_str:
            return json.loads(json_str)
        # Fallback a archivo local
        path = ROOT_DIR / "infrastructure" / "drive" / "service_account.json"
        if path.exists():
            with open(path) as f:
                return json.load(f)
        raise FileNotFoundError("No se encontró credencial Drive")

    @staticmethod
    def get_gmail_token():
        """Retorna dict de token Gmail desde env var o archivo"""
        json_str = os.getenv("GMAIL_TOKEN")
        if json_str:
            return json.loads(json_str)
        # Fallback a archivo local
        path = ROOT_DIR / "infrastructure" / "gmail" / "token.json"
        if path.exists():
            with open(path) as f:
                return json.load(f)
        raise FileNotFoundError("No se encontró token Gmail")


settings = Settings()
