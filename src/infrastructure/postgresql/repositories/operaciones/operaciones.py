from sqlalchemy.orm import Session
from sqlalchemy import text, CursorResult
from src.domain.interfaces import OperacionInterface
from src.domain.models import OperacionBase, Operacion
from typing import Optional
from datetime import datetime
import json
import os

# Ruta al caché de cesiones (compartido con el microservicio)
CESIONES_CACHE_FILE = os.getenv("CESIONES_CACHE_FILE", "cesiones_cache.json")


class OperacionRepository(OperacionInterface):
    """Implementación del repositorio usando SQLAlchemy"""

    def __init__(self, db: Session):
        self.db = db

    def listar(self) -> list[OperacionBase]:
        sql = "SELECT * FROM operaciones where valor != TRUE ORDER BY created_at DESC limit 500 "
        result = self.db.execute(text(sql))

        operaciones = []
        for row in result:
            data = row._mapping
            operacion = OperacionBase(
                id=data["operation_id"],
                cliente=data["emisor_razon_social"] or "Sin nombre",
                monto=float(data["total_monto"]) if data["total_monto"] else 0.0,
                ruc_cliente=(data["emisor_rut"] or "").split("-")[0].strip(),
                ejecutivo=str(data["usuario_id"])
                if data["usuario_id"]
                else "Sin asignar",
                estado=data.get("estado") or "Pendiente",
                porcentaje=int(data.get("porcentaje") or 0),
            )
            operaciones.append(operacion)

        return operaciones

    def facturas_por_id(self, operacion_id: str) -> dict:
        """
        Trae las facturas SOLO de la operación solicitada
        """
        sql = """
            select * from facturas where operacion_id = :operacion_id;
        """
        result = self.db.execute(text(sql), {"operacion_id": operacion_id})
        facturas = [dict(row._mapping) for row in result]

        return facturas

    def get_id_op(self, operation_id: str) -> Optional[Operacion]:
        sql = """
            SELECT * from operaciones where operation_id = :operation_id;
        """
        result = self.db.execute(text(sql), {"operation_id": operation_id})
        row = result.fetchone()

        if not row:
            return None

        data = dict(row._mapping)
        return Operacion(**data)

    def check_operacion(self, operation_id: str) -> bool:
        sql = """
            UPDATE operaciones SET valor = TRUE WHERE operation_id = :operation_id
        """
        self.db.execute(text(sql), {"operation_id": operation_id})
        self.db.commit()
        return True

    def incrementar_contador_correos(self, operacion_id: str, rut_deudor: str) -> bool:
        """
        Incrementa el contador de correos enviados para una operación y actualiza ult_envio.
        Retorna True si se actualizó correctamente, False si hubo error.
        """
        operacion_id_limpio = operacion_id.strip() if operacion_id else None

        if not operacion_id_limpio:
            print("[ERROR] operacion_id está vacío o es None")
            return False

        try:
            sql = """
                UPDATE facturas
                SET contador = contador + 1,
                    ult_envio = CURRENT_TIMESTAMP
                WHERE receptor_rut LIKE :rut_deudor
                AND operacion_id = :operation_id;
            """

            params = {
                "rut_deudor": f"%{rut_deudor}%",
                "operation_id": operacion_id_limpio,
            }

            result = self.db.execute(text(sql), params)
            self.db.commit()

            if result.rowcount > 0:
                print(
                    f"[INFO] Contador de correos incrementado para operación: {operacion_id_limpio}"
                )
                return True
            else:
                print(
                    f"[WARNING] No se encontró operación con operation_id: {operacion_id_limpio}"
                )
                return False

        except Exception as e:
            print(f"[ERROR] Error al incrementar contador de correos: {str(e)}")
            self.db.rollback()
            return False

    def obtener_contador_por_deudor(self, operacion_id: str, rut_deudor: str) -> int:
        """
        Obtiene el número de correos enviados a un deudor específico.
        """
        try:
            sql = """
                SELECT max(contador) as total
                FROM facturas
                WHERE operacion_id = :operacion_id AND receptor_rut LIKE :rut_deudor
            """
            params = {
                "operacion_id": operacion_id,
                "rut_deudor": f"%{rut_deudor}%",
            }

            result = self.db.execute(text(sql), params).fetchone()
            return result[0] if result else 0

        except Exception as e:
            print(f"[ERROR] Error al obtener contador: {str(e)}")
            return 0

    def actualizar_id_correo(
        self, operacion_id: str, rut_deudor: str, id_correo
    ) -> bool:
        try:
            sql = """
                UPDATE facturas
                SET id_correo = :id_correo
                WHERE receptor_rut LIKE :rut_deudor
                AND operacion_id = :operation_id;
            """
            params = {
                "rut_deudor": f"%{rut_deudor}%",
                "operation_id": operacion_id,
                "id_correo": id_correo,
            }

            self.db.execute(text(sql), params)
            self.db.commit()

        except Exception as e:
            print(f"[ERROR] Error al incrementar contador de correos: {str(e)}")
            self.db.rollback()
            return False

    def obtener_id_correo(self, operacion_id: str, rut_deudor: str) -> str:
        try:
            sql = """
                SELECT max(id_correo) as total
                FROM facturas
                WHERE operacion_id = :operacion_id AND receptor_rut LIKE :rut_deudor
            """
            params = {
                "operacion_id": operacion_id,
                "rut_deudor": f"%{rut_deudor}%",
            }

            result = self.db.execute(text(sql), params).fetchone()
            return result[0] if result else 0

        except Exception as e:
            print(f"[ERROR] Error al obtener contador: {str(e)}")
            return 0

    def obtener_tiempo_ultimo_envio(self, operacion_id: str, rut_deudor: str) -> dict:
        """
        Obtiene información sobre el último envío de correo para un deudor específico.
        Retorna un dict con:
        - ult_envio: timestamp del último envío
        - created_at: timestamp de creación (primer envío)
        - tiempo_transcurrido_segundos: segundos desde el último envío
        - tiempo_transcurrido_texto: formato legible (ej: "2 horas 30 minutos")
        """
        try:
            sql = """
                SELECT
                    ult_envio,
                    created_at,
                    contador,
                    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - COALESCE(ult_envio, created_at))) as segundos_transcurridos
                FROM facturas
                WHERE operacion_id = :operacion_id AND receptor_rut LIKE :rut_deudor
                LIMIT 1
            """
            params = {
                "operacion_id": operacion_id,
                "rut_deudor": f"%{rut_deudor}%",
            }

            result = self.db.execute(text(sql), params).fetchone()

            if not result:
                return {
                    "encontrado": False,
                    "mensaje": "No se encontró la factura para el deudor especificado",
                }

            data = dict(result._mapping)
            segundos = int(data["segundos_transcurridos"] or 0)

            # Calcular tiempo legible
            tiempo_texto = self._formatear_tiempo(segundos)

            return {
                "encontrado": True,
                "ult_envio": str(data["ult_envio"]) if data["ult_envio"] else None,
                "created_at": str(data["created_at"]) if data["created_at"] else None,
                "contador": data["contador"] or 0,
                "tiempo_transcurrido_segundos": segundos,
                "tiempo_transcurrido_texto": tiempo_texto,
            }

        except Exception as e:
            print(f"[ERROR] Error al obtener tiempo último envío: {str(e)}")
            return {
                "encontrado": False,
                "error": str(e),
            }

    def _formatear_tiempo(self, segundos: int) -> str:
        """Convierte segundos a formato legible (días, horas, minutos)"""
        if segundos < 60:
            return f"{segundos} segundos"

        minutos = segundos // 60
        if minutos < 60:
            return f"{minutos} minutos"

        horas = minutos // 60
        minutos_restantes = minutos % 60
        if horas < 24:
            if minutos_restantes > 0:
                return f"{horas} horas {minutos_restantes} minutos"
            return f"{horas} horas"

        dias = horas // 24
        horas_restantes = horas % 24
        if horas_restantes > 0:
            return f"{dias} días {horas_restantes} horas"
        return f"{dias} días"

    def guardar_op(
        self,
        operacion_id: str,
        data_frontend: dict,
        datos_pdfs: dict,
        drive_folder_url: str,
        trello_card_id: str,
        gmail_result: dict,
    ) -> dict:
        """
        Guarda una operación completa con todas sus facturas.

        Args:
            operacion_id: ID único de la operación
            data_frontend: Datos del frontend con email_registrado, tasa, comision
            datos_pdfs: Datos extraídos de los PDFs con facturas y emisor
            drive_folder_url: URL de la carpeta de Drive
            trello_card_id: ID de la tarjeta de Trello
            gmail_result: Resultado del envío de correos con mensaje_id por deudor

        Returns:
            Dict con el resultado del guardado
        """
        try:
            # 1. Calcular el monto total sumando todas las facturas
            total_monto = 0.0
            if "resultados" in datos_pdfs:
                for resultado in datos_pdfs["resultados"]:
                    if "data" in resultado and "monto_total" in resultado["data"]:
                        monto = resultado["data"]["monto_total"]
                        if monto:
                            total_monto += float(monto)

            # 2. Guardar la operación en la tabla operaciones
            sql_operacion = """
                INSERT INTO operaciones (
                    operation_id,
                    usuario_id,
                    emisor_rut,
                    emisor_razon_social,
                    total_monto,
                    tasa,
                    comision,
                    created_at,
                    trello_card_id,
                    estado,
                    drive_folder_url
                ) VALUES (
                    :operation_id,
                    :usuario_id,
                    :emisor_rut,
                    :emisor_razon_social,
                    :total_monto,
                    :tasa,
                    :comision,
                    CURRENT_TIMESTAMP,
                    :trello_card_id,
                    :estado,
                    :drive_folder_url
                )
            """

            params_operacion = {
                "operation_id": operacion_id,
                "usuario_id": data_frontend.get("email_registrado", ""),
                "emisor_rut": datos_pdfs.get("operacion", {}).get("emisor_rut", ""),
                "emisor_razon_social": datos_pdfs.get("operacion", {}).get(
                    "emisor_razon_social", ""
                ),
                "total_monto": total_monto,
                "tasa": data_frontend.get("tasa", 0.0),
                "comision": int(data_frontend.get("comision", 0)),
                "trello_card_id": trello_card_id,
                "estado": "cedida ok",
                "drive_folder_url": drive_folder_url,
            }

            self.db.execute(text(sql_operacion), params_operacion)
            print(f"[INFO] Operación guardada: {operacion_id}")

            # 3. Crear un mapa de rut_deudor -> mensaje_id desde gmail_result
            mensaje_id_map = {}
            if "resultados" in gmail_result:
                for resultado_gmail in gmail_result["resultados"]:
                    rut = resultado_gmail.get("rut", "")
                    mensaje_id = resultado_gmail.get("mensaje_id", "sin_id")
                    if rut:
                        mensaje_id_map[rut] = mensaje_id

            # 4. Guardar cada factura en la tabla facturas
            sql_factura = """
                INSERT INTO facturas (
                    operacion_id,
                    tipo_dte,
                    folio,
                    monto_total,
                    fecha_emision,
                    receptor_rut,
                    receptor_razon_social,
                    pdf_filename,
                    source,
                    created_at,
                    is_verified,
                    contador,
                    id_correo
                ) VALUES (
                    :operacion_id,
                    :tipo_dte,
                    :folio,
                    :monto_total,
                    :fecha_emision,
                    :receptor_rut,
                    :receptor_razon_social,
                    :pdf_filename,
                    :source,
                    CURRENT_TIMESTAMP,
                    false,
                    0,
                    :id_correo
                )
            """

            facturas_guardadas = 0
            if "resultados" in datos_pdfs:
                for resultado in datos_pdfs["resultados"]:
                    if "data" in resultado:
                        data = resultado["data"]
                        filename = resultado.get("filename", "")
                        receptor_rut = data.get("receptor_rut", "")

                        # Buscar el mensaje_id correspondiente a este receptor_rut
                        # Limpiar el RUT para hacer la comparación (quitar guiones y puntos)
                        rut_limpio = receptor_rut.replace("-", "").replace(".", "")
                        id_correo = "sin_id"

                        for rut_gmail, mensaje_id in mensaje_id_map.items():
                            rut_gmail_limpio = rut_gmail.replace("-", "").replace(
                                ".", ""
                            )
                            if rut_limpio.startswith(
                                rut_gmail_limpio
                            ) or rut_gmail_limpio.startswith(rut_limpio):
                                id_correo = mensaje_id
                                break

                        params_factura = {
                            "operacion_id": operacion_id,  # Nota: aquí usamos operacion_id (no operation_id)
                            "tipo_dte": data.get("tipo_dte", ""),
                            "folio": data.get("folio"),
                            "monto_total": float(data.get("monto_total", 0))
                            if data.get("monto_total")
                            else None,
                            "fecha_emision": data.get("fecha_emision", ""),
                            "receptor_rut": receptor_rut,
                            "receptor_razon_social": data.get(
                                "receptor_razon_social", ""
                            ),
                            "pdf_filename": filename,
                            "source": data.get("source", ""),
                            "id_correo": id_correo,
                        }

                        self.db.execute(text(sql_factura), params_factura)
                        facturas_guardadas += 1

            # Commit de todas las transacciones
            self.db.commit()
            print(
                f"[INFO] {facturas_guardadas} facturas guardadas para operación: {operacion_id}"
            )

            return {
                "success": True,
                "operacion_id": operacion_id,
                "total_monto": total_monto,
                "facturas_guardadas": facturas_guardadas,
                "message": f"Operación y {facturas_guardadas} facturas guardadas correctamente",
            }

        except Exception as e:
            print(f"[ERROR] Error al guardar operación: {str(e)}")
            self.db.rollback()
            return {
                "success": False,
                "error": str(e),
                "message": "Error al guardar la operación",
            }

    def actualizar_todos_estados_bulk(self) -> dict:
        """
        OPTIMIZADO: Actualiza estados usando SQL puro (sin loops en Python).
        """
        try:
            print("[BULK-UPDATE] Iniciando...")

            # Cargar caché de cesiones
            cesiones_index = {}
            try:
                # Buscar en varias rutas posibles
                rutas_posibles = [
                    CESIONES_CACHE_FILE,
                    "services/cesiones_cache.json",
                    "../cesiones_cache.json",
                    "/app/cesiones_cache.json",
                ]
                for ruta in rutas_posibles:
                    if os.path.exists(ruta):
                        with open(ruta, "r", encoding="utf-8") as f:
                            cache_data = json.load(f)
                            cesiones_index = cache_data.get("index", {})
                        print(
                            f"[BULK-UPDATE] Caché cargado desde {ruta}: {len(cesiones_index)} cesiones"
                        )
                        break
                else:
                    print("[BULK-UPDATE] No se encontró archivo de caché")
            except Exception as e:
                print(f"[WARNING] Error leyendo caché: {e}")

            # Obtener facturas con su operación
            sql = """
                SELECT f.operacion_id, f.folio, f.fecha_emision, o.emisor_rut
                FROM facturas f
                JOIN operaciones o ON f.operacion_id = o.operation_id
            """
            result = self.db.execute(text(sql))
            facturas = [dict(row._mapping) for row in result]
            print(f"[BULK-UPDATE] {len(facturas)} facturas encontradas")

            if not facturas:
                return {"success": True, "actualizadas": 0}

            # Agrupar y calcular
            ops = {}
            for f in facturas:
                op_id = f["operacion_id"]
                if op_id not in ops:
                    ops[op_id] = {
                        "rut": f["emisor_rut"],
                        "a": 0,
                        "p": 0,
                        "o": 0,
                        "t": 0,
                    }

                ops[op_id]["t"] += 1
                rut = (f["emisor_rut"] or "").replace(".", "").replace(" ", "").upper()
                key = f"{rut}|{f['folio']}"
                cesion = cesiones_index.get(key, {})

                # Calcular días desde emisión
                dias = 0
                if f["fecha_emision"]:
                    try:
                        fecha = (
                            f["fecha_emision"]
                            if not isinstance(f["fecha_emision"], str)
                            else datetime.strptime(f["fecha_emision"], "%Y-%m-%d")
                        )
                        dias = (datetime.now() - fecha).days
                    except:
                        pass

                if cesion.get("estaAnulado") or cesion.get("estaReclamado"):
                    ops[op_id]["o"] += 1
                elif cesion.get("estaAceptado") or dias >= 8:
                    ops[op_id]["a"] += 1
                else:
                    ops[op_id]["p"] += 1

            # Construir UPDATE con CASE (1 sola query)
            case_estado = "CASE operation_id "
            case_porcentaje = "CASE operation_id "
            ids = []

            for op_id, d in ops.items():
                pct = round((d["a"] / d["t"]) * 100) if d["t"] > 0 else 0
                if d["o"] > 0:
                    estado = "Observadas"
                elif d["a"] == d["t"]:
                    estado = "Cedida OK"
                elif d["a"] > 0:
                    estado = "Cedida Parcial"
                else:
                    estado = "Pendiente"

                case_estado += f"WHEN '{op_id}' THEN '{estado}' "
                case_porcentaje += f"WHEN '{op_id}' THEN {pct} "
                ids.append(f"'{op_id}'")

            case_estado += "END"
            case_porcentaje += "END"

            if ids:
                update_sql = f"""
                    UPDATE operaciones
                    SET estado = {case_estado}, porcentaje = {case_porcentaje}
                    WHERE operation_id IN ({','.join(ids)})
                """
                self.db.execute(text(update_sql))
                self.db.commit()

            print(f"[BULK-UPDATE] {len(ops)} operaciones actualizadas")
            return {"success": True, "actualizadas": len(ops)}

        except Exception as e:
            print(f"[ERROR] Bulk update: {str(e)}")
            self.db.rollback()
            return {"success": False, "error": str(e)}
