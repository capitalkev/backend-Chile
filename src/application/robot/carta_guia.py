from src.domain.interfaces import GuiaInterface
from src.domain.models import CartaGuiaRequest, EmisorData, ReceptorData, FacturaData
import os
from typing import Dict, Any


class GuiaOperacion:
    def __init__(self, repository: GuiaInterface):
        self.repository = repository

    def execute(self, datos_pdfs: Dict[str, Any]):
        """
        Genera una carta guía en formato Excel a partir de los datos procesados de PDFs.

        Args:
            datos_pdfs: Diccionario con estructura:
                {
                    "operation_id": str,
                    "operacion": { "emisor_rut", "emisor_razon_social", "operation_id" },
                    "deudores": [{ "rut", "nombre", "facturas": [...] }],
                    "resultados": [{ "filename", "data": {...} }]
                }

        Returns:
            FileResponse con el archivo Excel generado
        """
        # Obtener datos del emisor desde operacion
        operacion = datos_pdfs.get("operacion", {})
        if not operacion:
            raise ValueError("No se encontró información de operación")

        # Obtener deudores
        deudores = datos_pdfs.get("deudores", [])
        if not deudores:
            raise ValueError("No hay deudores para generar carta guía")

        # Crear mapa de folio -> tipo_dte desde resultados
        resultados = datos_pdfs.get("resultados", [])
        tipo_dte_por_folio = {}
        for resultado in resultados:
            data = resultado.get("data", {})
            if data:
                folio = data.get("folio")
                tipo_dte = data.get("tipo_dte")
                if folio and tipo_dte:
                    tipo_dte_por_folio[folio] = tipo_dte

        # Recolectar TODAS las facturas de TODOS los deudores
        todas_las_facturas = []
        for deudor in deudores:
            facturas_deudor = deudor.get("facturas", [])
            for factura in facturas_deudor:
                todas_las_facturas.append(
                    FacturaData(
                        tipo_dte=tipo_dte_por_folio.get(factura["folio"], "33"),
                        folio=factura["folio"],
                        monto_total=float(factura["montoFactura"]),
                        fecha_emision=factura["fechaEmision"],
                        plazo_dias=30,  # TODO: Obtener de data_frontend cuando esté disponible
                    )
                )

        if not todas_las_facturas:
            raise ValueError("No hay facturas para generar carta guía")

        # Usar el primer deudor como receptor (para compatibilidad con el modelo)
        # Aunque la carta guía es general, el modelo requiere un receptor
        primer_deudor = deudores[0]

        # Construir CartaGuiaRequest con TODAS las facturas de TODOS los deudores
        request = CartaGuiaRequest(
            emisor=EmisorData(
                rut=operacion.get("emisor_rut", ""),
                razon_social=operacion.get("emisor_razon_social", ""),
            ),
            receptor=ReceptorData(
                rut=primer_deudor.get("rut", ""),
                razon_social=primer_deudor.get("nombre", ""),
            ),
            facturas=todas_las_facturas,  # ✨ TODAS las facturas de TODOS los deudores
        )

        # Obtener ruta de plantilla (mismo directorio que este archivo)
        plantilla_path = os.path.normpath(
            os.path.join(os.path.dirname(__file__), "carta_guia_plantilla.xlsx")
        )

        if not os.path.exists(plantilla_path):
            raise FileNotFoundError(f"Plantilla no encontrada: {plantilla_path}")

        # Generar archivo Excel usando el repositorio
        output_path = self.repository.generar_carta_guia_excel(request, plantilla_path)

        # Retornar solo datos serializables (sin FileResponse)
        return {
            "file_path": output_path,
            "filename": os.path.basename(output_path),
            "success": True,
        }
