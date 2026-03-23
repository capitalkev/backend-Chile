from src.domain.interfaces import PDFParserInterface
from fastapi import UploadFile
import tempfile
import os


class PDFOperacion:
    def __init__(self, repository: PDFParserInterface):
        self.repository = repository

    def execute(self, files, operation_id) -> dict:
        resultados = []

        for file in files:
            resultado = self._procesar_archivo(file)
            resultados.append(resultado)

        # Contar éxitos y fallos
        exitosos = sum(1 for r in resultados if r.get("success"))
        fallidos = len(resultados) - exitosos

        # Construir estructura para el template de correo
        operacion_data, deudores_data = self._construir_datos_email(resultados, operation_id)

        return {
            "operation_id": operation_id,
            "total_archivos": len(files),
            "exitosos": exitosos,
            "fallidos": fallidos,
            "resultados": resultados,
            "operacion": operacion_data,
            "deudores": deudores_data,
        }

    def _construir_datos_email(self, resultados: list, operation_id: str) -> tuple:
        """
        Construye la estructura de datos para el template de correo electrónico.

        Args:
            resultados: Lista de resultados del procesamiento de PDFs
            operation_id: ID de la operación

        Returns:
            tuple: (operacion_data, deudores_data)
        """
        # Filtrar solo resultados exitosos con datos
        resultados_exitosos = [r for r in resultados if r.get("data")]

        if not resultados_exitosos:
            return {}, []

        # Tomar datos del emisor del primer resultado (todos deberían tener el mismo emisor)
        primer_resultado = resultados_exitosos[0].get("data", {})
        operacion_data = {
            "emisor_razon_social": primer_resultado.get("emisor_razon_social", "N/A"),
            "emisor_rut": primer_resultado.get("emisor_rut", "N/A"),
            "operation_id": operation_id
        }

        # Agrupar facturas por receptor (deudor/pagador)
        deudores_dict = {}
        for resultado in resultados_exitosos:
            data = resultado.get("data", {})
            receptor_rut = data.get("receptor_rut", "")
            receptor_nombre = data.get("receptor_razon_social", "N/A")

            if receptor_rut not in deudores_dict:
                deudores_dict[receptor_rut] = {
                    "rut": receptor_rut,
                    "nombre": receptor_nombre,
                    "facturas": []
                }

            # Agregar factura al deudor correspondiente
            deudores_dict[receptor_rut]["facturas"].append({
                "folio": data.get("folio", "N/A"),
                "montoFactura": data.get("monto_total", 0),
                "fechaEmision": data.get("fecha_emision", "N/A")
            })

        # Convertir dict a lista
        deudores_data = list(deudores_dict.values())

        return operacion_data, deudores_data

    def _procesar_archivo(self, file: UploadFile) -> dict:
        """
        Procesa un único archivo PDF y extrae la información de la factura.

        Args:
            file: Archivo PDF subido por el usuario

        Returns:
            Diccionario con la información extraída de la factura
        """
        # Guardar el archivo temporalmente
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
            temp_path = temp_file.name
            # Soportar tanto `UploadFile` (con .file) como `ArchivoPDF` (con .content)
            if hasattr(file, "content"):
                content = file.content
            elif hasattr(file, "file"):
                content = file.file.read()
            elif hasattr(file, "read"):
                content = file.read()
            else:
                raise AttributeError("El objeto de archivo no tiene contenido legible")

            if isinstance(content, str):
                content = content.encode()

            temp_file.write(content)

        try:
            # Extraer información del PDF
            informacion = self.repository.extraer_info_factura(temp_path)

            if informacion is None:
                return {
                    "filename": file.filename,
                    "message": "No se pudo extraer información del PDF",
                }

            # Convertir el modelo Pydantic a diccionario
            return {
                "filename": file.filename,
                "data": informacion.model_dump(),
            }
        finally:
            # Limpiar el archivo temporal
            if os.path.exists(temp_path):
                os.unlink(temp_path)
