import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from aplicacion.nucleo.configuracion import configuracion

_url_bd = os.getenv("URL_BASE_DATOS", configuracion.URL_BASE_DATOS)
_connect_args = {"check_same_thread": False} if _url_bd.startswith("sqlite") else {}

motor_bd = create_engine(_url_bd, echo=False, connect_args=_connect_args)
SesionLocal = sessionmaker(autocommit=False, autoflush=False, bind=motor_bd)
Base = declarative_base()


def obtener_bd():
    bd = SesionLocal()
    try:
        yield bd
    finally:
        bd.close()
