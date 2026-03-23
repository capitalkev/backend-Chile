from src.domain.interfaces import GmailServiceInterface, OperacionInterface

import logging

logger = logging.getLogger(__name__)


def normalizar_rut(rut: str) -> str:
    """Normaliza un RUT chileno removiendo puntos y espacios, dejando solo números y guión."""
    if not rut:
        return ""
    # Remover puntos y espacios, mantener guión
    return rut.replace(".", "").replace(" ", "").strip().upper()


class SendGmail:
    def __init__(self, gmail_service: GmailServiceInterface, repository: OperacionInterface):
        self.gmail_service = gmail_service
        self.repository = repository

    def execute(self, files, datos_pdfs, data_frontend, operacion_id):
        """
        Envía correos separados a cada deudor con sus facturas correspondientes.

        Args:
            files: Lista de archivos PDF subidos
            datos_pdfs: Diccionario con operacion, deudores y resultados
            data_frontend: Diccionario con emails y datos de cada deudor
            operacion_id: ID de la operación
        """
        logger.info(f"[GMAIL] Iniciando envío de correos para operación: {operacion_id}")

        try:
            servicio = self.gmail_service.autenticar_gmail()
        except Exception as e:
            logger.error(f"[GMAIL] Error al autenticar Gmail: {str(e)}")
            return {"success": False, "error": f"Error de autenticación: {str(e)}"}

        if not servicio:
            logger.error("[GMAIL] No se pudo crear el servicio de Gmail")
            return {"success": False, "error": "No se pudo crear el servicio de Gmail"}

        deudores = datos_pdfs.get("deudores", [])
        operacion = datos_pdfs.get("operacion", {})
        resultados_completos = datos_pdfs.get("resultados", [])

        resultados_envios = []
        errores = []

        # Iterar sobre cada deudor para enviar correos separados
        for deudor in deudores:
            try:
                facturas_deudor = deudor.get("facturas", [])
                if not facturas_deudor:
                    continue

                # Obtener RUT del deudor directamente de la estructura
                rut_deudor = deudor.get("rut", "")
                if not rut_deudor:
                    logger.warning(f"[GMAIL] Deudor sin RUT: {deudor.get('nombre', 'Desconocido')}")
                    errores.append(
                        {
                            "deudor": deudor.get("nombre", "Desconocido"),
                            "error": "No se pudo obtener el RUT del deudor",
                        }
                    )
                    continue

                # Obtener email del deudor desde data_frontend
                email_deudor = self._obtener_email_deudor(rut_deudor, data_frontend)
                if not email_deudor:
                    logger.warning(f"[GMAIL] No se encontró email para deudor RUT: {rut_deudor}")
                    logger.debug(f"[GMAIL] data_frontend deudores: {data_frontend.get('deudores', [])}")
                    errores.append(
                        {
                            "deudor": deudor["nombre"],
                            "rut": rut_deudor,
                            "error": "No se encontró email en data_frontend",
                        }
                    )
                    continue

                # Filtrar archivos PDF que pertenecen a este deudor
                files_deudor = self._filtrar_archivos_por_deudor(
                    files, rut_deudor, resultados_completos
                )

                # Crear estructura de datos para este deudor específico
                datos_deudor = {"operacion": operacion, "deudores": [deudor]}

                # Enviar correo a este deudor
                logger.info(f"[GMAIL] Enviando correo a {email_deudor} con {len(files_deudor)} archivos")
                resultado = self.gmail_service.enviar_correo_multiples(
                    servicio=servicio,
                    destinatarios=email_deudor,
                    files=files_deudor,
                    datos_pdfs=datos_deudor,
                )

                if resultado:
                    logger.info(f"[GMAIL] Correo enviado exitosamente a {email_deudor}")
                    self.repository.incrementar_contador_correos(
                        operacion_id, rut_deudor
                    )
                    self.repository.actualizar_id_correo(
                        operacion_id, rut_deudor, resultado["mensaje_id"]
                    )
                    resultados_envios.append(
                        {
                            "deudor": deudor["nombre"],
                            "rut": rut_deudor,
                            "email": email_deudor,
                            "status": "success",
                            "mensaje_id": resultado["mensaje_id"],
                        }
                    )
                else:
                    errores.append(
                        {
                            "deudor": deudor["nombre"],
                            "rut": rut_deudor,
                            "error": "No se pudo enviar el correo",
                        }
                    )

            except Exception as e:
                errores.append(
                    {"deudor": deudor.get("nombre", "Desconocido"), "error": str(e)}
                )

        # Retornar resumen de envíos
        return {
            "status": "completed",
            "total_deudores": len(deudores),
            "exitosos": len(resultados_envios),
            "fallidos": len(errores),
            "resultados": resultados_envios,
            "errores": errores,
        }

    def _obtener_email_deudor(self, rut_deudor: str, data_frontend: dict) -> str:
        """Obtiene el email del deudor desde data_frontend."""
        if not data_frontend:
            logger.warning("[GMAIL] data_frontend está vacío")
            return ""

        deudores_frontend = data_frontend.get("deudores", [])
        rut_normalizado = normalizar_rut(rut_deudor)

        for deudor in deudores_frontend:
            rut_frontend = normalizar_rut(deudor.get("rut_deudor", ""))
            if rut_frontend == rut_normalizado:
                email = deudor.get("email_deudor", "")
                logger.info(f"[GMAIL] Email encontrado para RUT {rut_deudor}: {email}")
                return email

        logger.warning(f"[GMAIL] No se encontró match para RUT: {rut_deudor} (normalizado: {rut_normalizado})")
        logger.warning(f"[GMAIL] RUTs disponibles en frontend: {[normalizar_rut(d.get('rut_deudor', '')) for d in deudores_frontend]}")
        return ""

    def _filtrar_archivos_por_deudor(
        self, files: list, rut_deudor: str, resultados: list
    ) -> list:
        """Filtra los archivos PDF que pertenecen a un deudor específico."""
        archivos_deudor = []
        rut_normalizado = normalizar_rut(rut_deudor)

        # Crear un mapa de filename -> archivo para búsqueda eficiente
        archivo_por_nombre = {file.filename: file for file in files}

        # Buscar los resultados que pertenecen a este deudor
        for resultado in resultados:
            data = resultado.get("data", {})
            receptor_rut = normalizar_rut(data.get("receptor_rut", ""))
            if receptor_rut == rut_normalizado:
                filename = resultado.get("filename", "")
                if filename in archivo_por_nombre:
                    archivos_deudor.append(archivo_por_nombre[filename])
                    logger.info(f"[GMAIL] Archivo {filename} asignado a deudor {rut_deudor}")

        logger.info(f"[GMAIL] Total archivos filtrados para {rut_deudor}: {len(archivos_deudor)}")
        return archivos_deudor
