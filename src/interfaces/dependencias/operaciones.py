from fastapi import Depends
from sqlalchemy.orm import Session

from src.application.operaciones.get_all import ListarOperaciones
from src.application.operaciones.find import FindOperacion
from src.application.operaciones.check import CheckOperacion
from src.application.correos.send_gmail import SendGmail
from src.application.correos.reenviar import ReenviarGmail
from src.application.correos.tiempo_ultimo_envio import TiempoUltimoEnvio
from src.application.operaciones.add_op import AddOperacion
from src.infrastructure.postgresql.repositories.operaciones.operaciones import (
    OperacionRepository,
)
from src.infrastructure.gmail.send_gmail import GmailService
from src.infrastructure.postgresql.connection import get_db


def get_listar_op(db: Session = Depends(get_db)) -> ListarOperaciones:
    repository = OperacionRepository(db)
    return ListarOperaciones(repository)


def get_find_op(db: Session = Depends(get_db)) -> FindOperacion:
    repository = OperacionRepository(db)
    return FindOperacion(repository)


def get_check_op(db: Session = Depends(get_db)) -> CheckOperacion:
    repository = OperacionRepository(db)
    return CheckOperacion(repository)


def get_send_gmail(db: Session = Depends(get_db)) -> SendGmail:
    repository = OperacionRepository(db)
    gmail_service = GmailService()
    return SendGmail(gmail_service=gmail_service, repository=repository)


def get_reenviar(db: Session = Depends(get_db)) -> ReenviarGmail:
    repository = OperacionRepository(db)
    gmail_service = GmailService()
    return ReenviarGmail(repository=repository, gmail=gmail_service)


def add_operacion(db: Session = Depends(get_db)) -> AddOperacion:
    repository = OperacionRepository(db)
    return AddOperacion(repository)


def get_tiempo_ultimo_envio(db: Session = Depends(get_db)) -> TiempoUltimoEnvio:
    repository = OperacionRepository(db)
    return TiempoUltimoEnvio(repository)


def get_operacion_repository(db: Session = Depends(get_db)) -> OperacionRepository:
    return OperacionRepository(db)
