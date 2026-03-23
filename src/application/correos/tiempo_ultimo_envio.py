from src.domain.interfaces import OperacionInterface


class TiempoUltimoEnvio:
    def __init__(self, repository: OperacionInterface):
        self.repository = repository

    def execute(self, operacion_id: str, rut_deudor: str) -> dict:
        """
        Obtiene información sobre el último envío de correo.

        Args:
            operacion_id: ID de la operación
            rut_deudor: RUT del deudor

        Returns:
            dict con:
            - encontrado: bool
            - ult_envio: timestamp del último envío
            - created_at: timestamp de creación
            - contador: número de correos enviados
            - tiempo_transcurrido_segundos: segundos desde el último envío
            - tiempo_transcurrido_texto: formato legible
        """
        return self.repository.obtener_tiempo_ultimo_envio(operacion_id, rut_deudor)
