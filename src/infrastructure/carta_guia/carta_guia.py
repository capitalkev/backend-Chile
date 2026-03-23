from datetime import datetime, timedelta
import os
import tempfile
import shutil
from openpyxl import load_workbook
from src.domain.interfaces import GuiaInterface
from src.domain.models import CartaGuiaRequest

    
class GuiaOperaciones(GuiaInterface):
    def __init__(self):
        pass

    def generar_carta_guia_excel(self, request: CartaGuiaRequest, plantilla_path: str) -> str:
        """
        Genera un archivo Excel de carta guía copiando la plantilla y rellenando filas.

        Args:
            request: Datos de la operación
            plantilla_path: Ruta al archivo plantilla .xlsx

        Returns:
            Ruta al archivo Excel generado
        """
        # Generar nombre de archivo único
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        rut_limpio = request.receptor.rut.replace(".", "").replace("-", "")
        filename = f"carta_guia_{rut_limpio}_{timestamp}.xlsx"
        output_path = os.path.join(tempfile.gettempdir(), filename)

        # Copiar plantilla y abrir workbook
        shutil.copy(plantilla_path, output_path)
        wb = load_workbook(output_path)
        ws = wb.active

        # Datos del emisor en celdas fijas
        ws.cell(row=6, column=4).value = request.emisor.razon_social
        ws.cell(row=8, column=4).value = request.emisor.rut

        # Rellenar facturas a partir de la fila 18
        fila_inicio = 18
        for idx, factura in enumerate(request.facturas):
            fila = fila_inicio + idx
            receptor = factura.receptor or request.receptor
            vencimiento = self.calcular_fecha_vencimiento(factura.plazo_dias)

            # Escribir datos de la factura (columnas C-M)
            ws.cell(row=fila, column=3).value = request.emisor.rut
            ws.cell(row=fila, column=4).value = int(factura.tipo_dte)
            ws.cell(row=fila, column=5).value = factura.folio
            ws.cell(row=fila, column=6).value = receptor.rut
            ws.cell(row=fila, column=7).value = receptor.razon_social
            ws.cell(row=fila, column=10).value = vencimiento["dia"]
            ws.cell(row=fila, column=11).value = vencimiento["mes"]
            ws.cell(row=fila, column=12).value = vencimiento["anio"]
            ws.cell(row=fila, column=13).value = int(factura.monto_total)

        wb.save(output_path)
        print(f"Carta guia generada: {output_path}")

        return output_path

    def calcular_fecha_vencimiento(self, plazo_dias: int) -> dict:
        
        fecha_actual = datetime.now()
        vencimiento = fecha_actual + timedelta(days=plazo_dias)

        return {
            "dia": vencimiento.day,
            "mes": vencimiento.month,
            "anio": vencimiento.year
        }