import os
from dotenv import load_dotenv

from datetime import datetime
import requests
from src.domain.interfaces import TrelloInterface
from src.infrastructure.formatos.formatos import (
    format_amount_with_mm,
    format_chilean_number,
)


load_dotenv()

TRELLO_API_KEY = os.getenv("TRELLO_API_KEY")
TRELLO_TOKEN = os.getenv("TRELLO_TOKEN")
TRELLO_LIST_ID = os.getenv("TRELLO_LIST_ID")


class TrelloOperaciones(TrelloInterface):
    def __init__(self):
        pass

    def trello_card(self, title, descripcion):
        if not TRELLO_API_KEY or not TRELLO_TOKEN or not TRELLO_LIST_ID:
            print(f"TRELLO: ERROR - Credenciales incompletas (API_KEY: {bool(TRELLO_API_KEY)}, TOKEN: {bool(TRELLO_TOKEN)}, LIST_ID: {bool(TRELLO_LIST_ID)})")
            return None

        auth_params = {"key": TRELLO_API_KEY, "token": TRELLO_TOKEN}

        card_payload = {"idList": TRELLO_LIST_ID, "name": title, "desc": descripcion}

        url = "https://api.trello.com/1/cards"
        response = requests.post(url, params=auth_params, json=card_payload)

        if response.status_code != 200:
            print(f"TRELLO: ERROR al crear tarjeta - Status: {response.status_code}, Response: {response.text}")
            return None

        card_data = response.json()
        card_id = card_data.get("id")

        if not card_id:
            print("TRELLO: ERROR - No se recibió ID de tarjeta en la respuesta")
            return None

        print(f"TRELLO: Tarjeta creada exitosamente con ID: {card_id}")

        return card_id

    def trello_title(self, operacion_data):
        usuario_email = operacion_data.get("usuario_email")
        emisor = operacion_data.get("emisor", {})
        lotes = operacion_data.get("lotes", [])

        emisor_name = emisor.get("razon_social", "N/A")

        total_monto = sum(
            sum(
                inv.get("ted", {}).get("documento", {}).get("monto_total", 0)
                for inv in lote.get("invoices", [])
            )
            for lote in lotes
        )

        formatted_amount = format_amount_with_mm(total_monto)
        current_date = datetime.now().strftime("%d.%m")

        ejecutivo_nombre = "N/A"
        if usuario_email:
            email_local = usuario_email.split("@")[0]
            ejecutivo_nombre = email_local.split(".")[0]

        title = f"🤖 {current_date} // CLIENTE: {emisor_name} // MONTO: {formatted_amount} // {ejecutivo_nombre}"

        return title

    def trello_descripcion(
        self,
        operacion_data,
        operacion_id,
        drive_folder_url: str = "https://drive.google.com"
    ):
        lotes = operacion_data.get("lotes", [])
        tasa = operacion_data.get("tasa", "N/A")
        comision = operacion_data.get("comision", "N/A")

        # Calcular monto total de la operación
        total_monto = sum(
            sum(
                inv.get("ted", {}).get("documento", {}).get("monto_total", 0)
                for inv in lote.get("invoices", [])
            )
            for lote in lotes
        )
        deudores_lines = []
        for lote in lotes:
            receptor = lote.get("receptor", {})
            rut = receptor.get("rut", "N/A")
            razon_social = receptor.get("razon_social", "N/A")
            deudores_lines.append(f"RUT {rut}: {razon_social}")

        debtors_markdown = "\n".join(deudores_lines)

        # Formatear comisión con formato chileno
        try:
            comision_formatted = f"${format_chilean_number(float(comision))}"
        except:
            comision_formatted = f"${comision}"

        # Formatear monto con formato chileno
        amount_str = f"${format_chilean_number(total_monto)}"

        # Formatear tasa con formato chileno (si tiene decimales)
        try:
            tasa_formatted = format_chilean_number(float(tasa), decimals=2)
        except:
            tasa_formatted = str(tasa)

        # Crear sección de errores si hay receptores sin correo
        #error_section = ""
        #if receptores_sin_correo and len(receptores_sin_correo) > 0:
         #   error_lines = "\n".join(
          #      [f"- {razon_social}" for razon_social in receptores_sin_correo]
           # )
            #error_section = f"""---

        #**⚠️ ERROR SIN CORREO:**
        #{error_lines}"""

        # Crear descripción con formato Markdown (sin indentación extra para evitar formato de código)
        descripcion = f"""**ID Operación:** {operacion_id}

**Deudores:**
{debtors_markdown}

**Tasa:** {tasa_formatted}%
**Comisión:** {comision_formatted}
**Monto Operación:** {amount_str}
**Carpeta Drive:** [Abrir en Google Drive]({drive_folder_url})"""

        return descripcion

    def attach_files_to_card(self, card_id: str, files: list):
        """
        Adjunta archivos a una tarjeta de Trello.

        Args:
            card_id: ID de la tarjeta de Trello
            files: Lista de archivos (UploadFile o paths strings)
        """
        if not TRELLO_API_KEY or not TRELLO_TOKEN:
            print("TRELLO: ERROR - API_KEY o TOKEN no configurados")
            return {
                "success": False,
                "error": "Credenciales de Trello no configuradas",
                "total_files": len(files),
                "attached_count": 0,
                "error_count": len(files),
            }

        auth_params = {"key": TRELLO_API_KEY, "token": TRELLO_TOKEN}
        url = f"https://api.trello.com/1/cards/{card_id}/attachments"

        print(f"TRELLO: Intentando adjuntar {len(files)} archivos a tarjeta {card_id}")

        attached_files = []
        errors = []

        for file in files:
            try:
                if isinstance(file, str):
                    if not os.path.exists(file):
                        raise FileNotFoundError(f"Archivo no encontrado: {file}")
                    with open(file, 'rb') as f:
                        file_content = f.read()
                    filename = os.path.basename(file)
                else:
                    filename = getattr(file, "filename", "adjunto")
                    
                    if hasattr(file, "content"):
                        # Es un objeto ArchivoPDF
                        file_content = file.content
                    elif hasattr(file, "file"):
                        # Es un objeto UploadFile
                        file.file.seek(0)
                        file_content = file.file.read()
                    elif hasattr(file, "read"):
                        file_content = file.read()
                    else:
                        raise ValueError(f"Formato de archivo no soportado para: {filename}")

                if not file_content:
                    raise ValueError(f"Archivo vacío: {filename}")

                files_payload = {'file': (filename, file_content)}
                response = requests.post(url, params=auth_params, files=files_payload)

                # Verificar respuesta
                if response.status_code != 200:
                    print(f"TRELLO: ERROR al adjuntar {filename} - Status: {response.status_code}, Response: {response.text}")
                    errors.append({
                        "filename": filename,
                        "error": f"Status {response.status_code}: {response.text}",
                        "success": False
                    })
                    continue
                response_data = response.json()
                attachment_id = response_data.get("id")

                if not attachment_id:
                    print(f"TRELLO: ADVERTENCIA - No se recibió ID de adjunto para {filename}")
                    errors.append({
                        "filename": filename,
                        "error": "No se recibió confirmación de adjunto",
                        "success": False
                    })
                    continue

                attached_files.append({
                    "filename": filename,
                    "attachment_id": attachment_id,
                    "success": True
                })

                print(f"TRELLO: Archivo adjuntado exitosamente: {filename} (ID: {attachment_id})")

            except Exception as e:
                error_filename = file if isinstance(file, str) else getattr(file, 'filename', str(file))
                errors.append({
                    "filename": error_filename,
                    "error": str(e),
                    "success": False
                })
                print(f"TRELLO: Error al adjuntar {error_filename}: {str(e)}")

        print(f"TRELLO: Resultado final - Adjuntados: {len(attached_files)}, Errores: {len(errors)}")

        return {
            "success": len(errors) == 0,
            "total_files": len(files),
            "attached_count": len(attached_files),
            "error_count": len(errors),
            "attached_files": attached_files,
            "errors": errors
        }
