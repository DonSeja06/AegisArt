import re
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional


# ================= US-01 y US-07: AUTENTICACIÓN Y PERFIL =================
class RegistroUsuarioSolicitud(BaseModel):
    nombre_apellido: str = Field(..., min_length=3, max_length=120)
    dni: str = Field(...)
    correo: EmailStr
    celular: str = Field(...)
    contrasena: str = Field(..., min_length=8, max_length=100)

    @field_validator("nombre_apellido")
    @classmethod
    def validar_nombre_limpio(cls, v: str) -> str:
        limpio = v.strip()
        if len(limpio) < 3:
            raise ValueError("Ingresa tu nombre y apellido (mínimo 3 caracteres).")
        return limpio

    @field_validator("dni")
    @classmethod
    def validar_dni_peru(cls, v: str) -> str:
        limpio = v.strip()
        if not re.fullmatch(r"\d{8}", limpio):
            raise ValueError("Ingresa 8 dígitos, sin espacios.")
        return limpio

    @field_validator("celular")
    @classmethod
    def validar_celular_peru(cls, v: str) -> str:
        limpio = re.sub(r"\s+", "", v)
        clean = re.sub(r"^\+51", "", limpio)
        if clean and re.fullmatch(r"9\d{8}", clean):
            return f"+51 {clean[:3]} {clean[3:6]} {clean[6:]}"
        raise ValueError("Ingresa 9 dígitos después de +51, empezando por 9.")


class InicioSesionSolicitud(BaseModel):
    correo: EmailStr
    contrasena: str


class RecuperarCuentaSolicitud(BaseModel):
    correo: EmailStr


class CambiarContrasenaSolicitud(BaseModel):
    correo: EmailStr
    nueva_contrasena: str = Field(..., min_length=8, max_length=100)
    token_recuperacion: Optional[str] = None


class ActualizarPerfilSolicitud(BaseModel):
    nombre_apellido: str = Field(..., min_length=3, max_length=120)
    correo: EmailStr
    especialidad: str = Field(default="Artista digital", min_length=2, max_length=80)
    nueva_contrasena: Optional[str] = None


class PreferenciasTemaSolicitud(BaseModel):
    tema: str = Field(...)

    @field_validator("tema")
    @classmethod
    def validar_tema(cls, v: str) -> str:
        val = (v or "").strip().lower()
        if val not in ("claro", "oscuro"):
            raise ValueError("El tema debe ser 'claro' u 'oscuro'.")
        return val


class MetodoPagoSolicitud(BaseModel):
    titular: str = Field(..., min_length=3, max_length=120)
    ultimos_4: str = Field(...)
    vencimiento: str = Field(...)

    @field_validator("ultimos_4")
    @classmethod
    def validar_ultimos_4(cls, v: str) -> str:
        limpio = re.sub(r"\D", "", v)
        if len(limpio) < 4:
            raise ValueError("Ingresa al menos los últimos 4 dígitos de la tarjeta.")
        return limpio[-4:]

    @field_validator("vencimiento")
    @classmethod
    def validar_vencimiento(cls, v: str) -> str:
        limpio = v.strip()
        if not re.fullmatch(r"(0[1-9]|1[0-2])/\d{2}", limpio):
            raise ValueError("Usa el formato MM/AA (ejemplo: 10/28).")
        return limpio


# ================= US-06: PLANES DE SUSCRIPCIÓN =================
class PlanSuscripcionSolicitud(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=40)
    descripcion: str = Field(..., min_length=1, max_length=200)
    precio: float = Field(..., ge=0.0, le=9999.99)
    moneda: str = Field(default="PEN")
    periodicidad: str = Field(...)
    obras_protegidas: int = Field(..., gt=0, le=1000)
    obras_monitoreo: int = Field(..., gt=0, le=1000)
    frecuencia_monitoreo: str = Field(...)
    estado: str = Field(default="Activo")

    @field_validator("nombre")
    @classmethod
    def validar_nombre_plan(cls, v: str) -> str:
        limpio = v.strip()
        if not limpio:
            raise ValueError("El nombre del plan es obligatorio.")
        return limpio

    @field_validator("descripcion")
    @classmethod
    def validar_desc_plan(cls, v: str) -> str:
        limpio = v.strip()
        if not limpio:
            raise ValueError("La descripción del plan es obligatoria.")
        return limpio

    @field_validator("obras_monitoreo")
    @classmethod
    def validar_limite_monitoreo(cls, v: int, info) -> int:
        protegidas = info.data.get("obras_protegidas")
        if protegidas is not None and v > protegidas:
            raise ValueError("Indica cuántas obras se monitorearán. No debe superar las protegidas.")
        return v


class CambiarPlanArtistaSolicitud(BaseModel):
    plan_id: int = Field(..., gt=0)


# ================= US-05: MONITOREO POR URL TEMPORAL =================
class EscanearUrlSolicitud(BaseModel):
    url_temporal: str = Field(..., min_length=5, max_length=2500)
    obra_id: Optional[int] = None


class ActualizarEstadoCoincidenciaSolicitud(BaseModel):
    estado_artista: str  # Confirmado | Descartado | Reclamo


# ================= US-10, US-13, US-15: MODERACIÓN Y ADMINISTRACIÓN =================
class DecisionModeradorSolicitud(BaseModel):
    decision: str  # Aceptada | Rechazada | Aprobada | Reportada
    comentarios: Optional[str] = ""


class CrearModeradorSolicitud(BaseModel):
    nombre_apellido: str = Field(..., min_length=3, max_length=120)
    dni: str = Field(...)
    correo: EmailStr
    celular: str = Field(...)
    contrasena: str = Field(..., min_length=8, max_length=100)
    activo: bool = True
    permisos: dict[str, bool] = Field(default_factory=lambda: {
        "puede_revisar_sospechosas": True,
        "puede_resolver_apelaciones": True,
        "puede_ver_metricas_ia": True,
        "puede_gestionar_reportes": True,
    })

    @field_validator("dni")
    @classmethod
    def validar_dni_mod(cls, v: str) -> str:
        limpio = v.strip()
        if not re.fullmatch(r"\d{8}", limpio):
            raise ValueError("El DNI del moderador debe tener 8 dígitos.")
        return limpio

    @field_validator("celular")
    @classmethod
    def validar_cel_mod(cls, v: str) -> str:
        limpio = re.sub(r"\s+", "", v)
        clean = re.sub(r"^\+51", "", limpio)
        if clean and re.fullmatch(r"9\d{8}", clean):
            return f"+51 {clean[:3]} {clean[3:6]} {clean[6:]}"
        raise ValueError("Ingresa 9 dígitos después de +51, empezando por 9.")


class ActualizarPermisosModeradorSolicitud(BaseModel):
    activo: bool = True
    permisos: dict[str, bool]


class ResolverReportePlagioSolicitud(BaseModel):
    decision: str  # Aprobado | Rechazado
    clasificacion_caso: str = Field(..., min_length=3, max_length=80)
    comentarios: str = Field(..., min_length=10, max_length=500)


# ================= US-16: CENTRO DE AYUDA =================
class ConsultaAyudaSolicitud(BaseModel):
    asunto: str = Field(..., min_length=3, max_length=120)
    mensaje: str = Field(..., min_length=10, max_length=500)
