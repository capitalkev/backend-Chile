from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import List, Optional
from dataclasses import dataclass


class OperacionBase(BaseModel):
    id: str
    cliente: str
    monto: float
    ruc_cliente: str
    ejecutivo: str
    estado: str
    porcentaje: Optional[int] = 0


class Operacion(BaseModel):
    id: int
    operation_id: str
    usuario_id: str
    emisor_rut: str
    emisor_razon_social: str
    total_monto: float
    tasa: float
    comision: int
    created_at: datetime
    drive_folder_url: str
    correo_contador: Optional[int] = 0


class Contacto(BaseModel):
    email: str


class AddContactosRequest(BaseModel):
    ruc_cliente: int
    ruc_deudor: int
    emails: List[EmailStr]


class DeleteContactosResponse(BaseModel):
    status: str
    eliminados: List[str]


class FacturaInfo(BaseModel):
    """Información extraída de una factura chilena"""

    tipo_dte: Optional[str] = None
    folio: Optional[int] = None
    fecha_emision: Optional[str] = None
    monto_total: Optional[int] = None
    emisor_rut: Optional[str] = None
    emisor_razon_social: Optional[str] = None
    receptor_rut: Optional[str] = None
    receptor_razon_social: Optional[str] = None
    source: str
    ult_envio: Optional[str] = None

@dataclass
class AuthToken:
    """
    Token de autenticación verificado de Firebase.
    Representa la información del token sin consultar la BD.
    """

    email: str


@dataclass
class User:
    """
    Entidad de usuario del dominio.
    No depende de SQLAlchemy ni de ningún framework.
    """

    email: str
    nombre: str
    rol: str = "rol1"
    created_at: Optional[datetime] = None

    def __post_init__(self):
        """Validaciones de negocio"""
        if not self.email or "@" not in self.email:
            raise ValueError("Email inválido")

        if self.rol not in ["admin", "rol1", "rol2"]:
            raise ValueError(f"Rol '{self.rol}' no válido")

    def is_admin(self) -> bool:
        """Regla de negocio: verificar si es admin"""
        return self.rol == "admin"

    def can_access_facturas(self) -> bool:
        """Regla de negocio: puede acceder a facturas"""
        return self.rol in ["admin", "rol1"]

    def can_access_verificaciones(self) -> bool:
        """Regla de negocio: puede acceder a verificaciones"""
        return self.rol in ["admin", "rol2"]


class EmisorData(BaseModel):
    """Datos del emisor"""

    rut: str
    razon_social: str


class ReceptorData(BaseModel):
    """Datos del receptor/deudor"""

    rut: str
    razon_social: str


class FacturaData(BaseModel):
    """Datos de una factura individual"""

    tipo_dte: str
    folio: int
    monto_total: float
    fecha_emision: str
    plazo_dias: int
    receptor: Optional[ReceptorData] = None


class CartaGuiaRequest(BaseModel):
    """Request para generar carta guía"""

    emisor: EmisorData
    receptor: ReceptorData
    facturas: List[FacturaData]


# ============= Modelos para Frontend =============

class DeudorFrontendData(BaseModel):
    """Datos de un deudor desde el frontend"""
    rut_deudor: str = Field(..., description="RUT del deudor (debe coincidir con receptor_rut del PDF)")
    plazo_dias: int = Field(..., ge=1, le=365, description="Plazo en días para el deudor")
    email_deudor: str = Field(..., description="Email(s) del deudor separados por comas")


class FrontendData(BaseModel):
    """Datos enviados desde el frontend para crear una operación"""
    email_registrado: EmailStr = Field(..., description="Email del usuario registrado")
    tasa: float = Field(..., ge=0, description="Tasa de interés")
    comision: float = Field(..., ge=0, description="Comisión de factoring")
    deudores: List[DeudorFrontendData] = Field(..., min_items=1, description="Lista de deudores con sus datos")
