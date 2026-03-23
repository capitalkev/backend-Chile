from typing import List, Dict, Any
from datetime import datetime
import uuid

from src.application.robot.pdf import PDFOperacion
from src.application.correos.send_gmail import SendGmail
from src.application.robot.carta_guia import GuiaOperacion
from src.application.robot.drive import DriveOperacion
from src.application.robot.trello import TrelloOperacion
from src.application.operaciones.add_op import AddOperacion


# DTO para archivos PDF
class ArchivoPDF:
    def __init__(self, filename: str, content: bytes):
        self.filename = filename
        self.content = content


def generar_operacion_id() -> str:
    """
    Genera un ID único para la operación con el formato:
    "Chile-YYYYMMDD-XXXXXXXX"
    donde XXXXXXXX es un identificador UUID de 8 caracteres
    """
    fecha_actual = datetime.now().strftime("%Y%m%d")
    unique_id = uuid.uuid4().hex[:8]
    return f"Chile-{fecha_actual}-{unique_id}"


class RobotOperacion:
    def __init__(
        self,
        parser: PDFOperacion,
        gmail: SendGmail,
        guia: GuiaOperacion,
        drive: DriveOperacion,
        trello: TrelloOperacion,
        repository: AddOperacion,
    ):
        self.parser = parser
        self.gmail = gmail
        self.guia = guia
        self.drive = drive
        self.trello = trello
        self.repository = repository

    def parse_pdfs(self, files: List[ArchivoPDF]) -> dict:
        """
        Paso 1: Parsea los PDFs y retorna los datos extraídos para mostrar al usuario.
        NO genera operacion_id aún, eso se hace en el paso 2.

        Args:
            files: Lista de archivos PDF subidos por el usuario

        Returns:
            Diccionario con los datos extraídos de los PDFs:
            {
                "total_archivos": int,
                "exitosos": int,
                "fallidos": int,
                "resultados": [{ "filename": str, "data": {...} }],
                "operacion": { "emisor_rut": str, "emisor_razon_social": str, ... },
                "deudores": [{ "rut": str, "nombre": str, "facturas": [...] }]
            }
        """
        # Usar un ID temporal solo para el parseo, no se guardará
        operacion_id_temporal = "TEMP-PARSE"
        datos_pdfs = self.parser.execute(files, operacion_id_temporal)

        # Remover el operation_id del resultado porque no es real aún
        if "operation_id" in datos_pdfs:
            del datos_pdfs["operation_id"]

        return datos_pdfs

    def execute(
        self,
        files: List[ArchivoPDF],
        data_frontend: Dict[str, Any],
        datos_pdfs: Dict[str, Any],
        supporting_files: List[ArchivoPDF] = None,
    ) -> dict:
        """
        Paso 2: Ejecuta el proceso completo de operación (Gmail, Drive, Trello, BD).
        AQUÍ se genera el operacion_id único para esta operación.
        Cada paso se ejecuta de forma independiente: si uno falla, los demás continúan.

        Args:
            files: Lista de archivos PDF (se suben a Drive, Trello y se envían por correo)
            data_frontend: Datos ingresados por el usuario (tasa, comisión, plazos, correos)
            datos_pdfs: Datos parseados en el paso 1 (NO se vuelven a parsear)
            supporting_files: Archivos de respaldo (HES, OC, contratos) - van a Drive y Trello, NO a Gmail

        Returns:
            Diccionario con los resultados de todas las operaciones
        """
        if supporting_files is None:
            supporting_files = []
        # Generar el ID único de la operación
        operacion_id = generar_operacion_id()

        # 1. Usar los datos ya parseados del paso 1 y agregar el operation_id
        datos_pdfs = datos_pdfs.copy()
        datos_pdfs["operation_id"] = operacion_id

        # Actualizar el operation_id en la estructura operacion si existe
        if "operacion" in datos_pdfs:
            datos_pdfs["operacion"]["operation_id"] = operacion_id

        # Inicializar resultados
        carta_guia_result = {"success": False, "error": None}
        carta_guia_path = None
        data_drive = {"folder_id": None, "drive_folder_url": None}
        resultado_drive = {"success": False, "error": None}
        trello_result = {"success": False, "error": None}
        save_result = {"success": False, "error": None}
        gmail_result = {"success": False, "error": None}

        # 2. Generar carta guía
        try:
            carta_guia_result = self.guia.execute(datos_pdfs)
            carta_guia_path = carta_guia_result.get("file_path")
        except Exception as e:
            carta_guia_result = {"success": False, "error": str(e)}

        # 3. Crear carpeta en Drive
        try:
            data_drive = self.drive.execute_primario(
                operacion_id, carpeta_padre="1JffzELG3LMIeQ-v-KeHxmg1Jrm6VeSUH"
            )
        except Exception as e:
            data_drive = {
                "folder_id": None,
                "drive_folder_url": None,
                "success": False,
                "error": str(e),
            }

        # 4. Subir archivos a Drive
        archivos_para_drive = list(files)
        if carta_guia_path:
            archivos_para_drive.append(carta_guia_path)

        archivos_para_drive.extend(supporting_files)

        if data_drive.get("folder_id"):
            try:
                resultado_drive = self.drive.execute_secundario(
                    archivos_para_drive, data_drive["folder_id"]
                )
            except Exception as e:
                resultado_drive = {"success": False, "error": str(e)}

        # 5. Crear tarjeta en Trello
        try:
            trello_result = self.trello.execute(
                datos_pdfs=datos_pdfs,
                data_frontend=data_frontend,
                operacion_id=operacion_id,
                url_drive=data_drive.get("drive_folder_url", ""),
                files=archivos_para_drive,
            )
        except Exception as e:
            trello_result = {"success": False, "error": str(e)}

        # 6. Guardar operación y facturas en PostgreSQL
        try:
            save_result = self.repository.execute(
                operacion_id=operacion_id,
                data_frontend=data_frontend,
                datos_pdfs=datos_pdfs,
                drive_folder_url=data_drive.get("drive_folder_url", ""),
                trello_card_id=trello_result.get("card_id", ""),
                gmail_result={"resultados": []},
            )
        except Exception as e:
            save_result = {"success": False, "error": str(e)}

        # 7. Enviar correos
        try:
            gmail_result = self.gmail.execute(
                files, datos_pdfs, data_frontend, operacion_id
            )
        except Exception as e:
            gmail_result = {"success": False, "error": str(e)}

        return {
            "operacion_id": operacion_id,
            "datos_pdfs": datos_pdfs,
            "gmail_result": gmail_result,
            "carta_guia": carta_guia_result,
            "drive": resultado_drive,
            "trello": trello_result,
            "database": save_result,
        }
