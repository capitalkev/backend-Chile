from src.domain.interfaces import DriverInterface
import logging

logger = logging.getLogger(__name__)


class DriveOperacion:
    def __init__(self, repository: DriverInterface):
        self.repository = repository
        self.drive_service = self.repository.get_drive_service()

    def execute_primario(self, operacion_id, carpeta_padre):
        id_folder = self.repository.create_subfolder(self.drive_service, operacion_id, carpeta_padre)
        return {
            "success": True,
            "folder_id": id_folder,
            "drive_folder_url": f"https://drive.google.com/drive/folders/{id_folder}",
            "operation_id": operacion_id
        }

    def execute_secundario(self, files, carpeta_hijo):
        return self.repository.upload_to_folder(self.drive_service, files, carpeta_hijo)