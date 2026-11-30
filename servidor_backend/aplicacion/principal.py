import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from aplicacion.nucleo.configuracion import configuracion
from aplicacion.nucleo.base_datos import motor_bd, Base
from aplicacion.rutas import (
    rutas_autenticacion,
    rutas_obras,
    rutas_monitoreo,
    rutas_planes,
    rutas_moderacion_admin,
    rutas_ayuda,
)

os.makedirs("archivos_subidos/originales", exist_ok=True)
os.makedirs("archivos_subidos/protegidas", exist_ok=True)
os.makedirs("archivos_subidos/analizadas_url", exist_ok=True)
os.makedirs("archivos_subidos/evidencias_plagio", exist_ok=True)


@asynccontextmanager
async def ciclo_vida_app(app: FastAPI):
    if os.getenv("AEGISART_TESTING") != "1":
        Base.metadata.create_all(bind=motor_bd)
    yield


app = FastAPI(
    title=configuracion.NOMBRE_PROYECTO,
    version=configuracion.VERSION,
    description="API Backend en español para AegisArt: protección contra IA, certificación Blockchain, monitoreo de copias y moderación.",
    lifespan=ciclo_vida_app,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/archivos", StaticFiles(directory="archivos_subidos"), name="archivos")

app.include_router(rutas_autenticacion.enrutador)
app.include_router(rutas_obras.enrutador)
app.include_router(rutas_monitoreo.enrutador)
app.include_router(rutas_planes.enrutador)
app.include_router(rutas_moderacion_admin.enrutador)
app.include_router(rutas_ayuda.enrutador)


@app.get("/")
def estado_servidor():
    return {
        "sistema": "AegisArt API",
        "estado": "Operativo",
        "version": configuracion.VERSION,
    }
