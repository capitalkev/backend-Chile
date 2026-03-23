from fastapi import Depends
from sqlalchemy.orm import Session

from src.application.contactos.add_contacto import AddContacto
from src.application.contactos.delete_contactos import DeleteContacto
from src.application.contactos.get import GetContactos
from src.application.contactos.get_sugeridos import GetSugeridos
from src.infrastructure.postgresql.repositories.contactos.contactos import (
    ContactosRepository,
)
from src.infrastructure.postgresql.connection import get_db


def get_contacto(db: Session = Depends(get_db)) -> GetContactos:
    repository = ContactosRepository(db)
    return GetContactos(repository)


def get_sugeridos(db: Session = Depends(get_db)) -> GetSugeridos:
    repository = ContactosRepository(db)
    return GetSugeridos(repository)


def add_contactos(db: Session = Depends(get_db)) -> AddContacto:
    repository = ContactosRepository(db)
    return AddContacto(repository)


def delete_contacto(db: Session = Depends(get_db)) -> DeleteContacto:
    repository = ContactosRepository(db)
    return DeleteContacto(repository)
