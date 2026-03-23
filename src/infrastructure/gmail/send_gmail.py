import logging
from typing import Optional, Dict
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.mime.text import MIMEText
from email import encoders
from google.oauth2.credentials import Credentials
from googleapiclient.errors import HttpError
from googleapiclient.discovery import build


from src.infrastructure.gmail.utils import (
    obtener_mensaje_parseado,
    extraer_header,
    copiar_contenido_mensaje,
    enviar_mensaje_gmail,
)


from src.infrastructure.formatos.formatos import format_chilean_number, format_date_short
from src.infrastructure.config import settings


CORREOS_AGENTES = [
    "kevin.tupac@capitalexpress.cl",
    "operacionCE@capitalexpress.cl",
    "operaciones@capitalexpress.cl",
    "asistentes_comerciales@capitalexpress.cl",
]


logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def autenticar_gmail():
    """
    Autentica y crea el servicio de Gmail API

    Returns:
        Resource: Servicio de Gmail API autenticado
    """
    try:
        logger.info("[GMAIL AUTH] Obteniendo token de Gmail...")
        token_dict = settings.get_gmail_token()

        if not token_dict:
            logger.error("[GMAIL AUTH] Token de Gmail no encontrado o vacío")
            return None

        logger.info("[GMAIL AUTH] Token obtenido, creando credenciales...")
        creds = Credentials.from_authorized_user_info(token_dict, settings.GMAIL_SCOPES)

        logger.info("[GMAIL AUTH] Construyendo servicio de Gmail...")
        service = build("gmail", "v1", credentials=creds)
        logger.info("[GMAIL AUTH] Servicio de Gmail creado exitosamente")
        return service

    except FileNotFoundError as e:
        logger.error(f"[GMAIL AUTH] Archivo de token no encontrado: {str(e)}")
        return None
    except KeyError as e:
        logger.error(f"[GMAIL AUTH] Token mal formateado, falta campo: {str(e)}")
        return None
    except Exception as e:
        logger.error(
            f"[GMAIL AUTH] Error al autenticar Gmail: {type(e).__name__}: {str(e)}"
        )
        return None


def enviar_correo_multiples(
    servicio,
    destinatarios: str,
    files,
    datos_pdfs,
) -> Optional[Dict]:
    """
    Envía un correo electrónico a uno o múltiples destinatarios usando Gmail API
    """
    try:
        lista_destinatarios = [
            email.strip() for email in destinatarios.split(",") if email.strip()
        ]
        if not lista_destinatarios:
            logger.error("No se proporcionaron destinatarios válidos")
            return None

        # Obtener nombre del emisor para el asunto
        operacion = datos_pdfs.get("operacion", {})
        emisor_nombre = operacion.get("emisor_razon_social", "N/A")

        mensaje = MIMEMultipart()
        mensaje["to"] = ", ".join(lista_destinatarios)
        mensaje["cc"] = ", ".join(CORREOS_AGENTES)
        mensaje["from"] = "me"
        mensaje["subject"] = f"Confirmación de Cesión de Facturas - {emisor_nombre}"

        cuerpo = cuerpo_template(datos_pdfs, destinatarios)
        mensaje.attach(cuerpo)

        # Adjuntar PDFs correspondientes
        if files:
            for file in files:
                try:
                    # Resetear el puntero del archivo al inicio
                    file.file.seek(0)

                    # Leer el contenido del archivo
                    contenido_pdf = file.file.read()

                    if not contenido_pdf:
                        logger.warning(f"Archivo vacío, omitiendo: {file.filename}")
                        continue

                    # Crear el adjunto MIME
                    parte = MIMEBase("application", "octet-stream")
                    parte.set_payload(contenido_pdf)

                    # Codificar en base64
                    encoders.encode_base64(parte)

                    # Sanitizar nombre del archivo para evitar "noname"
                    filename_safe = file.filename
                    # Usar RFC 2231 para codificar caracteres especiales
                    parte.add_header(
                        "Content-Disposition", "attachment", filename=filename_safe
                    )

                    # Adjuntar al mensaje
                    mensaje.attach(parte)

                    logger.info(f"PDF adjuntado: {file.filename}")

                except Exception as e:
                    logger.error(f"Error al adjuntar {file.filename}: {e}")

        # Enviar el correo
        resultado = enviar_mensaje_gmail(servicio, mensaje)

        if resultado:
            mensaje_id = resultado["id"]
            thread_id = resultado.get("threadId")
            logger.info(
                f"Correo enviado a {len(lista_destinatarios)} destinatario(s). ID: {mensaje_id}"
            )
            return {
                "mensaje_id": mensaje_id,
                "destinatarios": lista_destinatarios,
                "thread_id": thread_id,
            }

        logger.warning("No se pudo enviar el correo")
        return None

    except Exception as error:
        logger.error(f"Error al enviar correo: {error}")
        return None


def reenviar_a_multiples_destinatarios(
    servicio, destinatarios: str, mensaje_id
) -> Optional[Dict]:
    try:
        mensaje_completo = (
            servicio.users()
            .messages()
            .get(userId="me", id=mensaje_id, format="full")
            .execute()
        )

        thread_id = mensaje_completo.get("threadId")
        headers = mensaje_completo.get("payload", {}).get("headers", [])
        message_id_original = extraer_header(headers, "Message-ID")
        references_original = extraer_header(headers, "References")
        asunto_original = extraer_header(headers, "Subject")

        if not asunto_original:
            logger.warning(
                "ALERTA: No se encontró asunto original. El hilo podría romperse."
            )
            asunto_original = "Respuesta"

        lista_destinatarios = [
            email.strip() for email in destinatarios.split(",") if email.strip()
        ]
        if not lista_destinatarios:
            return None

        nuevo_mensaje = MIMEMultipart()
        nuevo_mensaje["to"] = ", ".join(lista_destinatarios)
        nuevo_mensaje["cc"] = ", ".join(CORREOS_AGENTES)
        nuevo_mensaje["from"] = "me"
        nuevo_mensaje["subject"] = asunto_original

        if message_id_original:
            if not message_id_original.startswith("<"):
                message_id_original = f"<{message_id_original}>"

            nuevo_mensaje["In-Reply-To"] = message_id_original

            if references_original:
                nuevo_mensaje["References"] = (
                    f"{references_original} {message_id_original}"
                )
            else:
                nuevo_mensaje["References"] = message_id_original

        mensaje_parseado = obtener_mensaje_parseado(servicio, mensaje_id)
        copiar_contenido_mensaje(mensaje_parseado, nuevo_mensaje)
        resultado = enviar_mensaje_gmail(servicio, nuevo_mensaje, thread_id)

        if resultado:
            logger.info(f"Respuesta anidada enviada al Thread: {thread_id}")
            return {
                "mensaje_id": resultado["id"],
                "destinatarios": lista_destinatarios,
                "thread_id": thread_id,
            }

        return None

    except HttpError as error:
        logger.error(f"Error Gmail API: {error}")
        return None
    except Exception as error:
        logger.error(f"Error inesperado: {error}")
        return None


def cuerpo_template(datos_completos: dict, destinatarios: str):
    """
    Genera el cuerpo HTML del correo a partir de los datos completos de la operación.

    Args:
        datos_completos: Diccionario con 'operacion' y 'deudores'
        destinatarios: String con emails separados por comas

    Returns:
        MIMEText: Objeto MIME con el HTML del correo
    """
    operacion = datos_completos.get("operacion", {})
    deudores = datos_completos.get("deudores", [])

    emisor_razon_social = operacion.get("emisor_razon_social", "N/A")
    emisor_rut = operacion.get("emisor_rut", "N/A")
    operation_id = operacion.get("operation_id", "N/A")

    # Generar tabla HTML iterando sobre deudores y sus facturas
    tabla_html = """
    <table class="invoice_table">
        <thead>
            <tr>
                <th>RAZÓN SOCIAL PAGADOR</th>
                <th>FACTURA</th>
                <th>MONTO</th>
                <th>FECHA DE EMISION</th>
            </tr>
        </thead>
        <tbody>
    """

    # Iterar sobre cada deudor y sus facturas
    for deudor in deudores:
        nombre_deudor = deudor.get("nombre", "N/A")
        facturas = deudor.get("facturas", [])

        for factura in facturas:
            folio = factura.get("folio", "N/A")
            monto = factura.get("montoFactura", 0)
            monto_formatted = format_chilean_number(monto)
            fecha_emision = factura.get("fechaEmision", "N/A")
            fecha_formatted = format_date_short(fecha_emision)

            tabla_html += f"""
                <tr>
                    <td>{nombre_deudor}</td>
                    <td>{folio}</td>
                    <td>$ {monto_formatted}</td>
                    <td>{fecha_formatted}</td>
                </tr>
            """

    tabla_html += "</tbody></table>"

    # Generar lista de correos de contacto
    lista_destinatarios = [
        email.strip() for email in destinatarios.split(",") if email.strip()
    ]
    correos_html = ""
    if lista_destinatarios and len(lista_destinatarios) > 0:
        correos_html = """
        <p><strong>Correos de contacto del receptor (para seguimiento):</strong></p>
        <ul style="margin-top: 5px; margin-bottom: 15px;">
        """
        for correo in lista_destinatarios:
            correos_html += f"<li>{correo}</li>\n"
        correos_html += "</ul>"

    # Generar el HTML completo del correo
    mensaje_html = f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
    <meta charset="UTF-8">
    <style>
        body {{ font-family: Arial, Helvetica, sans-serif; font-size: 13px; color: #000; }}
        .container {{ max-width: 800px; }}
        p, li {{ line-height: 1.5; }}
        ol {{ padding-left: 30px; }}
        table.invoice_table {{ width: 70%; border-collapse: collapse; margin-top: 15px; margin-bottom: 20px; }}
        table.invoice_table th, table.invoice_table td {{ border: 1px solid #777; padding: 6px; text-align: left; font-size: 12px; }}
        table.invoice_table th {{ background-color: #f0f0f0; font-weight: bold; }}
        .disclaimer {{ font-style: italic; font-size: 11px; margin-top: 25px; }}
    </style>
    </head>
    <body>
    <div class="container">
        <p>Estimados señores,</p>
        <p>Junto con saludar, me dirijo a ustedes. Con el fin de confirmar la recepción de la factura de su proveedor <strong>{emisor_razon_social} {emisor_rut}</strong>, está cediendo a Factoring Capital Express Servicios Financieros S.A. los siguientes documentos:</p>
        <ol>
            <li>¿Factura recepcionada con sus productos o servicios efectuados correctamente?</li>
            <li>¿Poseen Nota de Crédito?</li>
            <li>Fecha y forma de pago a Factoring.</li>
            <li>Correo electrónico de la persona a quién notificar.</li>
        </ol>
        <p><strong>Detalle de las facturas:</strong></p>
        {tabla_html}
        {correos_html}
        <p><strong>ID de operación:</strong> {operation_id}</p>
    </div>
    </body>
    </html>
    """

    return MIMEText(mensaje_html, "html")


class GmailService:
    """
    Implementación del servicio de Gmail que implementa GmailServiceInterface.
    Encapsula las funciones de autenticación y envío de correos.
    """

    def autenticar_gmail(self):
        """Autentica y retorna el servicio de Gmail"""
        return autenticar_gmail()

    def enviar_correo_multiples(self, servicio, destinatarios: str, files, datos_pdfs):
        """Envía un correo con múltiples archivos adjuntos"""
        return enviar_correo_multiples(servicio, destinatarios, files, datos_pdfs)

    def reenviar_a_multiples_destinatarios(
        self, servicio, destinatarios: str, mensaje_id: str
    ):
        """Reenvía un correo existente a múltiples destinatarios"""
        return reenviar_a_multiples_destinatarios(servicio, destinatarios, mensaje_id)
