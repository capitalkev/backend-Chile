"""
Microservicio de Cesiones
=========================
API independiente para consultar estados de cesiones.
Auto-sync en background para mantener datos actualizados.

Ejecutar: uvicorn services.cesiones_service:app --port 8001
"""

import os
import json
import requests
import asyncio
from datetime import date, timedelta, datetime
from typing import Optional, Dict, List
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

# Configuración
API_KEY_CESIONES = os.getenv("API_KEY_CESIONES")
BASE_URL = os.getenv("BASE_URL", "https://rest.monitordecesiones.cl/v1")
CACHE_FILE = os.getenv("CESIONES_CACHE_FILE", "cesiones_cache.json")
AUTO_SYNC_INTERVAL = int(os.getenv("AUTO_SYNC_INTERVAL_MINUTES", "5"))
AUTO_SYNC_DIAS = int(os.getenv("AUTO_SYNC_DIAS", "7"))

# Flag para controlar el background task
sync_task: Optional[asyncio.Task] = None
is_syncing: bool = False

app = FastAPI(
    title="API Cesiones",
    description="Microservicio para consultar estados de cesiones",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

cesiones_index: Dict[str, Dict] = {}
last_sync: Optional[datetime] = None


def cargar_cache():
    """Carga el caché desde archivo JSON al índice en memoria"""
    global cesiones_index, last_sync

    if not os.path.exists(CACHE_FILE):
        return

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            cesiones_index = data.get("index", {})
            last_sync_str = data.get("last_sync")
            if last_sync_str:
                last_sync = datetime.fromisoformat(last_sync_str)
            print(f"[INFO] Caché cargado: {len(cesiones_index)} cesiones")
    except Exception as e:
        print(f"[ERROR] Error cargando caché: {e}")


def guardar_cache():
    """Guarda el índice en memoria al archivo JSON"""
    global last_sync

    last_sync = datetime.now()
    data = {
        "last_sync": last_sync.isoformat(),
        "total": len(cesiones_index),
        "index": cesiones_index
    }

    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def normalizar_rut(rut: str) -> str:
    """Normaliza el RUT quitando puntos y espacios, manteniendo el guión"""
    if not rut:
        return ""
    # Quitar puntos y espacios
    rut = rut.replace(".", "").replace(" ", "").strip().upper()
    return rut


def crear_key(rut_emisor: str, folio: str) -> str:
    """Crea la clave para el índice: rut|folio (RUT normalizado)"""
    return f"{normalizar_rut(rut_emisor)}|{folio}"


def sync_interno(dias: int = 7) -> dict:
    """Sincroniza cesiones internamente (sin HTTP)"""
    global is_syncing

    if not API_KEY_CESIONES:
        return {"success": False, "error": "API_KEY no configurada"}

    if is_syncing:
        return {"success": False, "error": "Sync en progreso"}

    is_syncing = True
    try:
        hoy = date.today()
        inicio = hoy - timedelta(days=dias)

        headers = {"x-api-key": API_KEY_CESIONES, "Accept": "application/json"}
        url = f"{BASE_URL}/cesiones/{inicio.strftime('%Y-%m-%d')}/{hoy.strftime('%Y-%m-%d')}"

        print(f"[AUTO-SYNC] Sincronizando cesiones: {url}")
        response = requests.get(url, headers=headers, timeout=120)
        response.raise_for_status()

        data = response.json()
        cesiones = data.get("data", data.get("cesiones", []))

        if isinstance(data, list):
            cesiones = data

        nuevas = 0
        actualizadas = 0

        for cesion in cesiones:
            key = crear_key(cesion.get("rutEmisor", ""), cesion.get("folio", ""))

            if key in cesiones_index:
                actualizadas += 1
            else:
                nuevas += 1

            cesiones_index[key] = {
                "estaAnulado": cesion.get("estaAnulado", False),
                "estaRebajado": cesion.get("estaRebajado", False),
                "estaReclamado": cesion.get("estaReclamado", False),
                "estaAceptado": cesion.get("estaAceptado", False),
                "fechaCesion": cesion.get("fechaCesion"),
            }

        guardar_cache()
        print(f"[AUTO-SYNC] Completado: {nuevas} nuevas, {actualizadas} actualizadas, {len(cesiones_index)} total")

        return {
            "success": True,
            "nuevas": nuevas,
            "actualizadas": actualizadas,
            "total_en_cache": len(cesiones_index)
        }
    except Exception as e:
        print(f"[AUTO-SYNC] Error: {e}")
        return {"success": False, "error": str(e)}
    finally:
        is_syncing = False


async def background_sync_task():
    """Task que corre en background y sincroniza cada X minutos"""
    print(f"[AUTO-SYNC] Iniciado. Intervalo: {AUTO_SYNC_INTERVAL} minutos")

    # Sync inicial al arrancar (30 días para cargar historial completo)
    await asyncio.sleep(2)
    print("[AUTO-SYNC] Sync inicial: 30 días")
    sync_interno(30)

    # Auto-sync periódico (7 días, más rápido)
    while True:
        await asyncio.sleep(AUTO_SYNC_INTERVAL * 60)
        sync_interno(AUTO_SYNC_DIAS)


@app.on_event("startup")
async def startup():
    """Carga el caché e inicia el auto-sync"""
    global sync_task
    cargar_cache()
    sync_task = asyncio.create_task(background_sync_task())


@app.on_event("shutdown")
async def shutdown():
    """Cancela el background task al cerrar"""
    global sync_task
    if sync_task:
        sync_task.cancel()
        try:
            await sync_task
        except asyncio.CancelledError:
            pass


@app.get("/")
def health():
    """Health check"""
    return {
        "status": "ok",
        "cesiones_en_cache": len(cesiones_index),
        "last_sync": last_sync.isoformat() if last_sync else None
    }


@app.post("/sync")
def sincronizar(dias: int = Query(30, ge=1, le=90)):
    """
    Sincroniza las cesiones desde la API externa.
    Descarga los últimos N días y actualiza el caché.
    """
    if not API_KEY_CESIONES:
        raise HTTPException(status_code=500, detail="API_KEY no configurada")

    try:
        hoy = date.today()
        inicio = hoy - timedelta(days=dias)

        headers = {"x-api-key": API_KEY_CESIONES, "Accept": "application/json"}
        url = f"{BASE_URL}/cesiones/{inicio.strftime('%Y-%m-%d')}/{hoy.strftime('%Y-%m-%d')}"

        print(f"[INFO] Sincronizando cesiones: {url}")
        response = requests.get(url, headers=headers, timeout=120)
        response.raise_for_status()

        data = response.json()
        cesiones = data.get("data", data.get("cesiones", []))

        if isinstance(data, list):
            cesiones = data

        # Actualizar índice
        nuevas = 0
        actualizadas = 0

        for cesion in cesiones:
            key = crear_key(cesion.get("rutEmisor", ""), cesion.get("folio", ""))

            if key in cesiones_index:
                actualizadas += 1
            else:
                nuevas += 1

            cesiones_index[key] = {
                "estaAnulado": cesion.get("estaAnulado", False),
                "estaRebajado": cesion.get("estaRebajado", False),
                "estaReclamado": cesion.get("estaReclamado", False),
                "estaAceptado": cesion.get("estaAceptado", False),
                "fechaCesion": cesion.get("fechaCesion"),
            }

        guardar_cache()

        return {
            "success": True,
            "total_recibidas": len(cesiones),
            "nuevas": nuevas,
            "actualizadas": actualizadas,
            "total_en_cache": len(cesiones_index),
            "last_sync": last_sync.isoformat()
        }

    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Error consultando API externa: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/cesion")
def consultar_cesion(
    rut_emisor: str = Query(..., description="RUT del emisor (ej: 76964363-K)"),
    folio: str = Query(..., description="Número de folio")
):
    """
    Consulta el estado de una cesión por RUT emisor y folio.
    Búsqueda O(1) en el índice en memoria.
    """
    key = crear_key(rut_emisor, folio)

    if key in cesiones_index:
        return {
            "encontrado": True,
            "rutEmisor": rut_emisor,
            "folio": folio,
            **cesiones_index[key]
        }

    return {
        "encontrado": False,
        "rutEmisor": rut_emisor,
        "folio": folio,
        "estaAnulado": None,
        "estaRebajado": None,
        "estaReclamado": None,
        "estaAceptado": None,
        "fechaCesion": None,
    }


@app.post("/cesiones/bulk")
def consultar_multiples(facturas: List[Dict[str, str]]):
    """
    Consulta múltiples cesiones de una vez.

    Body: [{"rutEmisor": "76964363-K", "folio": "783"}, ...]
    """
    resultados = []

    for factura in facturas:
        rut = factura.get("rutEmisor", "")
        folio = factura.get("folio", "")
        key = crear_key(rut, folio)

        if key in cesiones_index:
            resultados.append({
                "rutEmisor": rut,
                "folio": folio,
                "encontrado": True,
                **cesiones_index[key]
            })
        else:
            resultados.append({
                "rutEmisor": rut,
                "folio": folio,
                "encontrado": False,
                "estaAnulado": None,
                "estaRebajado": None,
                "estaReclamado": None,
                "estaAceptado": None,
                "fechaCesion": None,
            })

    return {
        "total": len(resultados),
        "encontradas": sum(1 for r in resultados if r["encontrado"]),
        "resultados": resultados
    }


@app.get("/all")
def listar_cesiones(
    limit: int = Query(100, ge=1, le=5000),
    offset: int = Query(0, ge=0)
):
    """
    Lista todas las cesiones en caché con paginación.
    """
    items = list(cesiones_index.items())
    total = len(items)

    # Aplicar paginación
    items_paginados = items[offset:offset + limit]

    cesiones = []
    for key, estado in items_paginados:
        rut, folio = key.split("|")
        cesiones.append({
            "rutEmisor": rut,
            "folio": folio,
            **estado
        })

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "cesiones": cesiones
    }


@app.get("/stats")
def estadisticas():
    """Retorna estadísticas del caché"""
    if not cesiones_index:
        return {"total": 0, "last_sync": None}

    total_aceptadas = sum(1 for c in cesiones_index.values() if c.get("estaAceptado"))
    total_anuladas = sum(1 for c in cesiones_index.values() if c.get("estaAnulado"))
    total_rebajadas = sum(1 for c in cesiones_index.values() if c.get("estaRebajado"))
    total_reclamadas = sum(1 for c in cesiones_index.values() if c.get("estaReclamado"))

    return {
        "total": len(cesiones_index),
        "aceptadas": total_aceptadas,
        "anuladas": total_anuladas,
        "rebajadas": total_rebajadas,
        "reclamadas": total_reclamadas,
        "last_sync": last_sync.isoformat() if last_sync else None
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
