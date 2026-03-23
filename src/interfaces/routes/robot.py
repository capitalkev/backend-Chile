from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Form
from typing import List
import json

from src.application.robot.operaciones import RobotOperacion, ArchivoPDF
from src.interfaces.dependencias.robot import get_robot_operacion
from src.domain.models import FrontendData


router = APIRouter(prefix="/robot", tags=["Robot"])


@router.post("/parse-pdfs", response_model=dict)
def parse_pdfs(
    files: List[UploadFile] = File(..., description="Lista de archivos PDF a procesar"),
    action: RobotOperacion = Depends(get_robot_operacion),
):
    # Validar que todos los archivos sean PDFs
    for f in files:
        if not f.filename.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400, detail=f"El archivo '{f.filename}' no es un PDF válido"
            )

    archivos_pdf = [ArchivoPDF(f.filename, f.file.read()) for f in files]
    return action.parse_pdfs(archivos_pdf)


@router.post("/operacion-robot", response_model=dict)
def procesar_operacion_completa(
    files: List[UploadFile] = File(...),
    data_frontend: str = Form(...),
    datos_pdfs: str = Form(...),
    supporting_files: List[UploadFile] = File(default=[]),
    action: RobotOperacion = Depends(get_robot_operacion),
):
    for f in files:
        if not f.filename.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400, detail=f"El archivo '{f.filename}' no es un PDF válido"
            )

    try:
        data_frontend_dict = json.loads(data_frontend)
        FrontendData(**data_frontend_dict)
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=400, detail=f"data_frontend no es un JSON válido: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=400, detail=f"Validación de data_frontend falló: {str(e)}"
        )

    try:
        datos_pdfs_dict = json.loads(datos_pdfs)
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=400, detail=f"datos_pdfs no es un JSON válido: {str(e)}"
        )

    archivos_pdf = [ArchivoPDF(f.filename, f.file.read()) for f in files]
    archivos_support = [ArchivoPDF(f.filename, f.file.read()) for f in supporting_files]
    return action.execute(
        archivos_pdf, data_frontend_dict, datos_pdfs_dict, archivos_support
    )
