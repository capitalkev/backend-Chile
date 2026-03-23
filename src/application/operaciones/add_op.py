from src.domain.interfaces import OperacionInterface
from typing import Dict, Any


class AddOperacion:
    def __init__(self, repository: OperacionInterface):
        self.repository = repository

    def execute(
        self,
        operacion_id: str,
        data_frontend: Dict[str, Any],
        datos_pdfs: Dict[str, Any],
        drive_folder_url: str,
        trello_card_id: str,
        gmail_result: Dict[str, Any]
    ) -> dict:
        """
        Guarda una operación completa con sus facturas.

        Args:
            operacion_id: ID único de la operación
            data_frontend: Datos del frontend (email, tasa, comisión, deudores)
            datos_pdfs: Datos extraídos de los PDFs (facturas, emisor, deudores)
            drive_folder_url: URL de la carpeta de Drive
            trello_card_id: ID de la tarjeta de Trello creada
            gmail_result: Resultado del envío de correos (con mensaje_id por deudor)

        Returns:
            Diccionario con el resultado del guardado
        """
        result = self.repository.guardar_op(
            operacion_id=operacion_id,
            data_frontend=data_frontend,
            datos_pdfs=datos_pdfs,
            drive_folder_url=drive_folder_url,
            trello_card_id=trello_card_id,
            gmail_result=gmail_result
        )

        return result