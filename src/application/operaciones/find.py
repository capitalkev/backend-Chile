from src.domain.interfaces import OperacionInterface


class FindOperacion:
    def __init__(self, repository: OperacionInterface):
        self.repository = repository

    def execute(self, operacion_id) -> list[dict]:
        facturas = self.repository.facturas_por_id(operacion_id)
        operacion = self.repository.get_id_op(operacion_id)
        if not facturas:
            return None

        deudores_dict = {}

        for factura in facturas:
            rut = factura["receptor_rut"] or ""

            if rut not in deudores_dict:
                deudores_dict[rut] = {
                    "nombre": factura["receptor_razon_social"] or "Sin nombre",
                    "ruc": rut.split("-")[0].replace(".", "").strip(),
                    "facturas": [],
                    "gestiones": [],
                    "contactos": [],
                }

            deudores_dict[rut]["facturas"].append(
                {
                    "folio": str(factura["folio"]),
                    "tipoDTE": factura["tipo_dte"] or "33",
                    "montoFactura": float(factura["monto_total"])
                    if factura["monto_total"]
                    else 0,
                    "fechaEmision": factura["fecha_emision"] or "",
                    "estado": "Pendiente",
                }
            )

        # Agregar contador de correos por deudor
        for rut, deudor_data in deudores_dict.items():
            rut_limpio = rut.split("-")[0].replace(".", "").strip()
            contador = self.repository.obtener_contador_por_deudor(operacion_id, rut_limpio)
            deudor_data["correo_contador"] = contador

        return {
            "operacion": {
                "id": operacion.id,
                "operation_id": operacion.operation_id,
                "emisor_razon_social": operacion.emisor_razon_social,
                "emisor_rut": operacion.emisor_rut,
                "total_monto": float(operacion.total_monto)
                if operacion.total_monto
                else 0,
                "tasa": float(operacion.tasa) if operacion.tasa else 0,
                "comision": operacion.comision,
                "created_at": operacion.created_at.isoformat()
                if operacion.created_at
                else None,
                "usuario_id": operacion.usuario_id,
                "drive_folder_url": operacion.drive_folder_url,
                "correo_contador": operacion.correo_contador or 0,
            },
            "deudores": list(deudores_dict.values()),
        }
