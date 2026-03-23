from src.domain.interfaces import DriverInterface
from googleapiclient.http import MediaIoBaseUpload
import io
import os

from googleapiclient.discovery import build
from google.oauth2 import service_account

from src.infrastructure.config import settings


class DriveOperaciones(DriverInterface):
    def __init__(self):
        self.scope = settings.DRIVE_SCOPES

    def get_drive_service(self):
        try:
            cred_dict = settings.get_drive_credentials()
            creds = service_account.Credentials.from_service_account_info(
                cred_dict, scopes=self.scope
            )
            return build("drive", "v3", credentials=creds)
        except Exception as e:
            raise RuntimeError(f"Error al autenticar con Drive: {str(e)}")

    def create_subfolder(self, servicio, operacion_id, carpeta_padre):
        try:
            query = f"name='{operacion_id}' and '{carpeta_padre}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false"
            results = (
                servicio.files()
                .list(
                    q=query,
                    fields="files(id, name)",
                    supportsAllDrives=True,
                    includeItemsFromAllDrives=True,
                )
                .execute()
            )

            files = results.get("files", [])
            if files:
                return files[0]["id"]

            folder_metadata = {
                "name": operacion_id,
                "mimeType": "application/vnd.google-apps.folder",
                "parents": [carpeta_padre],
            }
            folder = (
                servicio.files()
                .create(body=folder_metadata, fields="id", supportsAllDrives=True)
                .execute()
            )

            return folder.get("id")

        except Exception as e:
            raise RuntimeError(f"Error creando subcarpeta: {str(e)}")

    def upload_file_to_drive(
        self, servicio, file_content, filename, carpeta_hijo, mime_type
    ):
        try:
            file_metadata = {"name": filename, "parents": [carpeta_hijo]}
            media = MediaIoBaseUpload(
                io.BytesIO(file_content), mimetype=mime_type, resumable=True
            )

            file = (
                servicio.files()
                .create(
                    body=file_metadata,
                    media_body=media,
                    fields="id, name, webViewLink",
                    supportsAllDrives=True,
                )
                .execute()
            )

            return file

        except Exception as e:
            raise RuntimeError(f"Error subiendo archivo: {str(e)}")

    def upload_to_folder(self, service, files, carpeta_hijo):
        uploaded_files = []
        errors = []

        for file in files:
            try:
                # Diferenciar entre UploadFile y path string
                if isinstance(file, str):
                    # Es un path local (ej: carta guía)
                    with open(file, "rb") as f:
                        content = f.read()
                    filename = os.path.basename(file)
                else:
                    filename = getattr(file, "filename", "archivo")
                    
                    if hasattr(file, "content"):
                        # Es un objeto ArchivoPDF
                        content = file.content
                    elif hasattr(file, "file"):
                        # Es un objeto UploadFile
                        file.file.seek(0)
                        content = file.file.read()
                    elif hasattr(file, "read"):
                        content = file.read()
                    else:
                        raise ValueError(f"Formato de archivo no soportado para: {filename}")

                if filename.lower().endswith(".pdf"):
                    mime_type = "application/pdf"
                elif filename.lower().endswith((".xlsx", ".xls")):
                    mime_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                else:
                    mime_type = "application/octet-stream"

                result = self.upload_file_to_drive(
                    service, content, filename, carpeta_hijo, mime_type
                )

                uploaded_files.append(
                    {
                        "filename": filename,
                        "file_id": result.get("id"),
                        "web_view_link": result.get("webViewLink"),
                        "success": True,
                    }
                )

            except Exception as e:
                # Obtener filename para el error
                if isinstance(file, str):
                    error_filename = os.path.basename(file)
                else:
                    error_filename = file.filename

                errors.append(
                    {"filename": error_filename, "error": str(e), "success": False}
                )

        return {
            "success": len(errors) == 0,
            "total_files": len(files),
            "uploaded_count": len(uploaded_files),
            "error_count": len(errors),
            "uploaded_files": uploaded_files,
            "errors": errors,
            "folder_id": carpeta_hijo,
            "drive_folder_url": f"https://drive.google.com/drive/folders/{carpeta_hijo}",
        }
