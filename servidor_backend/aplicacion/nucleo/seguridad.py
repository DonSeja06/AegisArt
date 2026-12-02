import json
from typing import Optional
import bcrypt
from datetime import datetime, timedelta
from jose import jwt, JWTError
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from aplicacion.nucleo.configuracion import configuracion
from aplicacion.nucleo.base_datos import obtener_bd
from aplicacion.modelos.modelos_bd import Usuario

esquema_oauth2 = OAuth2PasswordBearer(tokenUrl="/api/autenticacion/iniciar-sesion", auto_error=False)

PERMISOS_MODERADOR_DEFAULT = {
    "puede_revisar_sospechosas": True,
    "puede_resolver_apelaciones": True,
    "puede_ver_metricas_ia": True,
    "puede_gestionar_reportes": True,
}


def obtener_permisos_moderador(usuario: Usuario) -> dict[str, bool]:
    if usuario.rol == "dueno":
        return {k: True for k in PERMISOS_MODERADOR_DEFAULT}
    if usuario.rol != "moderador":
        return {k: False for k in PERMISOS_MODERADOR_DEFAULT}
    if not usuario.permisos_moderador_json:
        return dict(PERMISOS_MODERADOR_DEFAULT)
    try:
        datos = json.loads(usuario.permisos_moderador_json)
        return {k: bool(datos.get(k, True)) for k in PERMISOS_MODERADOR_DEFAULT}
    except Exception:
        return dict(PERMISOS_MODERADOR_DEFAULT)


def encriptar_contrasena(contrasena_plana: str) -> str:
    sal = bcrypt.gensalt()
    return bcrypt.hashpw(contrasena_plana.encode("utf-8"), sal).decode("utf-8")


def verificar_contrasena(contrasena_plana: str, contrasena_hash: str) -> bool:
    try:
        return bcrypt.checkpw(
            contrasena_plana.encode("utf-8"),
            contrasena_hash.encode("utf-8")
        )
    except Exception:
        return False


def crear_token_acceso(datos: dict) -> str:
    copia_datos = datos.copy()
    expiracion = datetime.utcnow() + timedelta(minutes=configuracion.MINUTOS_EXPIRACION_TOKEN)
    copia_datos.update({"exp": expiracion})
    return jwt.encode(
        copia_datos,
        configuracion.CLAVE_SECRETA_JWT,
        algorithm=configuracion.ALGORITMO_JWT
    )


def decodificar_token_usuario(token: str, bd: Session) -> Usuario:
    try:
        payload = jwt.decode(
            token,
            configuracion.CLAVE_SECRETA_JWT,
            algorithms=[configuracion.ALGORITMO_JWT]
        )
        correo: str = payload.get("sub")
        if correo is None:
            raise HTTPException(status_code=401, detail="Token inválido")
    except JWTError:
        raise HTTPException(status_code=401, detail="Token expirado o inválido")

    usuario = bd.query(Usuario).filter(Usuario.correo == correo).first()
    if not usuario:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    if hasattr(usuario, "activo") and not usuario.activo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tu cuenta ha sido suspendida temporalmente por el administrador."
        )
    return usuario


def obtener_usuario_actual(
    token: str = Depends(esquema_oauth2),
    bd: Session = Depends(obtener_bd)
) -> Usuario:
    """
    Obtiene el usuario autenticado mediante token JWT obligatorio.
    """
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Debes iniciar sesión para acceder a este recurso."
        )
    return decodificar_token_usuario(token, bd)


def obtener_usuario_token_flexible(
    token_q: Optional[str] = Query(None, alias="token"),
    token_hdr: Optional[str] = Depends(esquema_oauth2),
    bd: Session = Depends(obtener_bd)
) -> Usuario:
    """
    Obtiene el usuario autenticado por cabecera Bearer o parámetro ?token= para descargas directas.
    """
    token = token_hdr or token_q
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Debes iniciar sesión para descargar este recurso."
        )
    return decodificar_token_usuario(token, bd)


def requerir_moderador(usuario_actual: Usuario = Depends(obtener_usuario_actual)) -> Usuario:
    if usuario_actual.rol not in ("moderador", "dueno"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta sección requiere permisos de moderación."
        )
    return usuario_actual


def requerir_permiso_moderador(clave_permiso: str):
    def _validador(usuario_actual: Usuario = Depends(requerir_moderador)) -> Usuario:
        if usuario_actual.rol == "dueno":
            return usuario_actual
        permisos = obtener_permisos_moderador(usuario_actual)
        if not permisos.get(clave_permiso, False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tu cuenta de moderador no tiene permisos habilitados para esta acción."
            )
        return usuario_actual
    return _validador


def requerir_dueno(usuario_actual: Usuario = Depends(obtener_usuario_actual)) -> Usuario:
    if usuario_actual.rol != "dueno":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acceso exclusivo para el dueño o administrador de la plataforma."
        )
    return usuario_actual
