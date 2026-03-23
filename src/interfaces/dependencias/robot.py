from fastapi import Depends
from sqlalchemy.orm import Session

from src.domain.interfaces import PDFParserInterface
from src.infrastructure.pdf.parser import ChileanPDFParser
from src.infrastructure.carta_guia.carta_guia import GuiaOperaciones
from src.infrastructure.postgresql.repositories.operaciones.operaciones import (
    OperacionRepository,
)
from src.infrastructure.drive.drive import DriveOperaciones
from src.infrastructure.trello.trello import TrelloOperaciones
from src.infrastructure.gmail.send_gmail import GmailService

from src.application.robot.pdf import PDFOperacion
from src.application.robot.operaciones import RobotOperacion
from src.application.correos.send_gmail import SendGmail
from src.application.robot.carta_guia import GuiaOperacion
from src.application.robot.drive import DriveOperacion
from src.application.robot.trello import TrelloOperacion
from src.application.operaciones.add_op import AddOperacion
from src.infrastructure.postgresql.connection import get_db


def get_pdf_parser() -> PDFParserInterface:
    """Factory para obtener instancia del parser de PDFs"""
    return ChileanPDFParser(dpi=300)


def get_robot_operacion(db: Session = Depends(get_db)) -> RobotOperacion:
    """
    Factory para obtener instancia de RobotOperacion con todas sus dependencias inyectadas.

    RobotOperacion orquesta todo el proceso de procesamiento de PDFs:
    - Parseo de PDFs (PDFOperacion)
    - Envío de correos (SendGmail)
    - Generación de carta guía (GuiaOperacion)
    """
    # Crear repositorios de infraestructura
    operacion_repository = OperacionRepository(db)
    pdf_parser = ChileanPDFParser(dpi=300)
    guia_impl = GuiaOperaciones()
    drive_impl = DriveOperaciones()
    trello_impl = TrelloOperaciones()
    gmail_service = GmailService()

    # Crear casos de uso con sus dependencias
    pdf_operacion = PDFOperacion(repository=pdf_parser)
    send_gmail = SendGmail(gmail_service=gmail_service, repository=operacion_repository)
    guia_operacion = GuiaOperacion(repository=guia_impl)
    drive = DriveOperacion(repository=drive_impl)
    trello = TrelloOperacion(repository=trello_impl)
    add_operacion = AddOperacion(repository=operacion_repository)

    # Crear y retornar RobotOperacion con todas las dependencias
    return RobotOperacion(
        parser=pdf_operacion,
        gmail=send_gmail,
        guia=guia_operacion,
        drive=drive,
        trello=trello,
        repository=add_operacion,
    )
