from fastapi import APIRouter, Depends

from src.interfaces.dependencias.operaciones import (
    get_send_gmail,
    get_find_op,
    get_reenviar,
    get_tiempo_ultimo_envio,
)
from src.application.operaciones.find import FindOperacion
from src.application.correos.send_gmail import SendGmail
from src.application.correos.reenviar import ReenviarGmail
from src.application.correos.tiempo_ultimo_envio import TiempoUltimoEnvio


SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]


router = APIRouter(prefix="/correos", tags=["correos"])


@router.post("/send-gmail/")
def send_gmail(
    destinatarios: str,
    operacion_id: str,
    rut_deudor: str,
    action: SendGmail = Depends(get_send_gmail),
    cuerpo: FindOperacion = Depends(get_find_op),
):
    return action.execute(destinatarios, operacion_id, rut_deudor, cuerpo)


@router.get("/reenviar/")
def reenviar_multiples_endpoint(
    destinatarios: str,
    operacion_id: str,
    rut_deudor: str,
    action: ReenviarGmail = Depends(get_reenviar),
):
    return action.execute(destinatarios, operacion_id, rut_deudor)


@router.get("/ultimo-envio/")
def ultimo_envio_endpoint(
    operacion_id: str,
    rut_deudor: str,
    action: TiempoUltimoEnvio = Depends(get_tiempo_ultimo_envio),
):
    """
    Obtiene el tiempo transcurrido desde el último envío de correo.

    Retorna:
    - ult_envio: timestamp del último envío
    - created_at: timestamp de creación (primer envío)
    - contador: número de correos enviados
    - tiempo_transcurrido_segundos: segundos desde el último envío
    - tiempo_transcurrido_texto: formato legible (ej: "2 horas 30 minutos")
    """
    return action.execute(operacion_id, rut_deudor)
