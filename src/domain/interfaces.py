from typing import Protocol, List, Optional
from src.domain.models import OperacionBase, Operacion, FacturaInfo, AuthToken


class OperacionInterface(Protocol):
    """Contrato que debe cumplir cualquier implementación de base de datos"""

    def listar(self) -> List[OperacionBase]:
        """Busca todas las operaciones en el sistema"""
        pass

    def facturas_por_id(self, operacion_id: str):
        """Busca una facturas específica por su ID"""
        pass
    
    def check_operacion(self, operacion_id: str) -> bool:
        """Verifica si una operación existe por su ID"""
        pass

    def get_id_op(self, operation_id: str) -> Optional[Operacion]:
        """Busca una operación específica por su ID"""
        pass

    def incrementar_contador_correos(self, operacion_id: str, rut_deudor: str) -> bool:
        """Incrementa el contador de correos enviados para una operación"""
        pass

    def obtener_contador_por_deudor(self, operacion_id: str, rut_deudor: str) -> int:
        """Obtiene el contador de correos enviados a un deudor"""
        pass

    def actualizar_id_correo(
        self, operacion_id: str, rut_deudor: str, id_correo
    ) -> bool:
        pass

    def obtener_id_correo(self, operacion_id: str, rut_deudor: str) -> str:
        pass

    def obtener_tiempo_ultimo_envio(self, operacion_id: str, rut_deudor: str) -> dict:
        """Obtiene información sobre el último envío de correo para un deudor específico"""
        pass

    def guardar_op(
        self,
        operacion_id: str,
        data_frontend: dict,
        datos_pdfs: dict,
        drive_folder_url: str,
        trello_card_id: str,
        gmail_result: dict,
    ) -> dict:
        """Guarda una operación completa con sus facturas"""
        pass

class ContactoInterface(Protocol):
    def get_contacto_ruc(self, rut_receptor: int):
        pass

    def get_sugeridos_ruc(self, rut_receptor: int, rut_deudor: int):
        pass

    def add_contactos_ruc(self, rut_receptor: int, rut_deudor: int, emails: list):
        pass

    def delete_contactos_ruc(
        self, ruc_cliente: int, ruc_deudor: int, emails: list
    ) -> list:
        pass


class PDFParserInterface(Protocol):
    """Contrato para servicios de procesamiento de PDFs"""

    def extraer_info_factura(self, pdf_path: str) -> Optional[FacturaInfo]:
        """Extrae información estructurada de una factura en PDF"""
        pass

    def extraer_rut_receptor(self, pdf_path: str) -> Optional[str]:
        """Extrae únicamente el RUT del receptor de una factura"""
        pass


class AuthInterface(Protocol):
    """Contrato para Auth Seguridad"""

    def verify_token(self, token: str) -> AuthToken:
        pass

    def find_by_email(self, email):
        pass

    def create(self, email, nombre: str):
        pass


class TrelloInterface(Protocol):
    """Contrato para Trello"""

    def trello_card(self, title: str, descripcion: str) -> str:
        """Crea una tarjeta de Trello y retorna el card_id"""
        ...

    def trello_title(self, operacion_data: dict) -> str:
        """Genera el título de la tarjeta de Trello"""
        ...

    def trello_descripcion(
        self, operacion_data: dict, operacion_id: str, drive_folder_url: str
    ) -> str:
        """Genera la descripción de la tarjeta de Trello"""
        ...

    def attach_files_to_card(self, card_id: str, files: List) -> dict:
        """Adjunta archivos a una tarjeta de Trello"""
        ...


class GuiaInterface(Protocol):
    """Contrato para Carta Guia"""

    def generar_carta_guia_excel(self, request, plantilla_path: str) -> str:
        """Genera una carta guía en formato Excel y retorna la ruta del archivo generado"""
        ...

    def calcular_fecha_vencimiento(self, fecha_emision: str, plazo_dias: int) -> str:
        """Calcula la fecha de vencimiento basada en fecha de emisión y plazo"""
        ...


class DriverInterface(Protocol):
    """Contrato para Google Drive"""

    def get_drive_service(self):
        """Obtiene el servicio autenticado de Google Drive"""
        ...

    def create_subfolder(self, service, folder_name: str, parent_folder_id: str) -> str:
        """Crea una subcarpeta en Drive y retorna su ID"""
        ...

    def upload_file_to_drive(self, service, file_path: str, folder_id: str) -> dict:
        """Sube un archivo a Drive y retorna información del archivo"""
        ...

    def upload_to_folder(self, service, files: List, folder_id: str) -> dict:
        """Sube múltiples archivos a una carpeta de Drive"""
        ...


class GmailServiceInterface(Protocol):
    """Contrato para servicio de Gmail"""

    def autenticar_gmail(self):
        """Autentica y retorna el servicio de Gmail"""
        ...

    def enviar_correo_multiples(
        self, servicio, destinatarios: str, files: List, datos_pdfs: dict
    ) -> Optional[dict]:
        """Envía un correo con múltiples archivos adjuntos a los destinatarios especificados"""
        ...

    def reenviar_a_multiples_destinatarios(
        self, servicio, destinatarios: str, mensaje_id: str
    ) -> Optional[dict]:
        """Reenvía un correo existente a múltiples destinatarios"""
        ...
