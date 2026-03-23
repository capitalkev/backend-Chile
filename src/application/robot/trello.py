from src.domain.interfaces import TrelloInterface


class TrelloOperacion:
    def __init__(self, repository: TrelloInterface):
        self.repository = repository

    def execute(self, datos_pdfs: dict, data_frontend: dict, operacion_id: str, url_drive: str, files: list = None):
        """
        Crea una tarjeta de Trello con la información de la operación.

        Args:
            datos_pdfs: Diccionario con operacion, deudores, resultados
            data_frontend: Diccionario con email_registrado, tasa, comision, deudores
            operacion_id: ID de la operación
            url_drive: URL de la carpeta de Google Drive
            files: Lista de archivos (PDFs + carta guía) para adjuntar (opcional)
        """
        # Transformar datos al formato que espera el repositorio
        operacion_data = self._transformar_datos(datos_pdfs, data_frontend)

        title = self.repository.trello_title(operacion_data)

        descripcion = self.repository.trello_descripcion(
            operacion_data,
            operacion_id,
            drive_folder_url=url_drive
        )

        card_id = self.repository.trello_card(title, descripcion)

        # Adjuntar archivos a la tarjeta
        attachments_result = None
        if card_id and files:
            attachments_result = self.repository.attach_files_to_card(card_id, files)

        return {
            "success": True,
            "card_id": card_id,
            "title": title,
            "attachments": attachments_result
        }

    def _transformar_datos(self, datos_pdfs: dict, data_frontend: dict) -> dict:
        """
        Transforma datos_pdfs y data_frontend al formato que espera el repositorio de Trello.
        """
        operacion = datos_pdfs.get("operacion", {})
        deudores = datos_pdfs.get("deudores", [])

        return {
            "usuario_email": (data_frontend or {}).get("email_registrado", "N/A"),
            "emisor": {
                "razon_social": operacion.get("emisor_razon_social", "N/A"),
                "rut": operacion.get("emisor_rut", "N/A")
            },
            "lotes": [
                {
                    "receptor": {
                        "rut": deudor.get("rut", "N/A"),
                        "razon_social": deudor.get("nombre", "N/A")
                    },
                    "invoices": [
                        {
                            "ted": {
                                "documento": {
                                    "monto_total": factura.get("montoFactura", 0)
                                }
                            }
                        }
                        for factura in deudor.get("facturas", [])
                    ]
                }
                for deudor in deudores
            ],
            "tasa": (data_frontend or {}).get("tasa", "N/A"),
            "comision": (data_frontend or {}).get("comision", "N/A")
        }
