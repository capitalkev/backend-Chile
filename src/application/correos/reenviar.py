from src.domain.interfaces import OperacionInterface
from src.domain.interfaces import GmailServiceInterface


class ReenviarGmail:
    def __init__(self, repository: OperacionInterface, gmail: GmailServiceInterface):
        self.repository = repository
        self.gmail = gmail

    def execute(self, destinatarios, operacion_id, rut_deudor):
        servicio = self.gmail.autenticar_gmail()
        if not servicio:
            return {
                "status": "error",
                "message": "No se pudo crear el servicio de Gmail",
                "details": None,
            }

        mensaje_id = self.repository.obtener_id_correo(operacion_id, rut_deudor)
        resultado = self.gmail.reenviar_a_multiples_destinatarios(
            servicio, destinatarios, mensaje_id
        )
        if resultado:
            self.repository.incrementar_contador_correos(operacion_id, rut_deudor)
            self.repository.actualizar_id_correo(
                operacion_id, rut_deudor, resultado["mensaje_id"]
            )
            return {
                "status": "success",
                "message": "Correo enviado correctamente",
                "details": resultado,
            }
        else:
            return {
                "status": "error",
                "message": "No se pudo enviar el correo",
                "details": None,
            }
