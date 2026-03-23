from fastapi import APIRouter, Depends

from src.interfaces.dependencias.operaciones import (
    get_check_op,
    get_listar_op,
    get_find_op,
    get_operacion_repository,
)
from src.application.operaciones.get_all import ListarOperaciones
from src.application.operaciones.find import FindOperacion
from src.application.operaciones.check import CheckOperacion


router = APIRouter(prefix="/operaciones", tags=["Operaciones"])


@router.get("/", response_model=dict)
def listar_operaciones(action: ListarOperaciones = Depends(get_listar_op)):
    return action.execute()


@router.get("/{operacion_id}", response_model=dict)
def find_operacion(operacion_id: str, action: FindOperacion = Depends(get_find_op)):
    return action.execute(operacion_id)


@router.post("/cerrar-operacion/{operacion_id}", response_model=dict)
def cerrar_operacion(operacion_id: str, action: CheckOperacion = Depends(get_check_op)):
    return action.execute(operacion_id)


@router.post("/actualizar-estados", response_model=dict)
def actualizar_todos_estados(repository=Depends(get_operacion_repository)):
    """
    OPTIMIZADO: Actualiza el estado de todas las operaciones en una sola pasada.
    - 1 query BD para todas las facturas
    - 1 llamada HTTP bulk a cesiones
    - 1 batch UPDATE
    """
    return repository.actualizar_todos_estados_bulk()
