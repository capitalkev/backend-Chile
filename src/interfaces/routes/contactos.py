from fastapi import APIRouter, Depends
from typing import List

from src.application.contactos.get import GetContactos
from src.application.contactos.get_sugeridos import GetSugeridos
from src.application.contactos.add_contacto import AddContacto
from src.application.contactos.delete_contactos import DeleteContacto

from src.domain.models import Contacto, AddContactosRequest, DeleteContactosResponse
from src.interfaces.dependencias.contactos import (
    get_contacto,
    get_sugeridos,
    add_contactos,
    delete_contacto,
)

router = APIRouter(prefix="/contactos", tags=["contactos"])


@router.get("/sugeridos", response_model=list)
def contactos_sugeridos(
    ruc_cliente: int, ruc_deudor: int, action: GetSugeridos = Depends(get_sugeridos)
):
    return action.execute(ruc_cliente, ruc_deudor)


@router.post("/add-contactos", response_model=list)
def agregar_contactos(
    request: AddContactosRequest,
    action: AddContacto = Depends(add_contactos),
):
    insertados = action.execute(request.ruc_cliente, request.ruc_deudor, request.emails)
    return insertados


@router.delete("/delete-contacto", response_model=DeleteContactosResponse)
def eliminar_contactos(
    request: AddContactosRequest, action: DeleteContacto = Depends(delete_contacto)
):
    eliminados = action.execute(request.ruc_cliente, request.ruc_deudor, request.emails)
    return {"status": "success", "eliminados": eliminados}


@router.get("/{rut_receptor}", response_model=List[Contacto])
def obtener_contactos(rut_receptor: int, action: GetContactos = Depends(get_contacto)):
    return action.execute(rut_receptor)
