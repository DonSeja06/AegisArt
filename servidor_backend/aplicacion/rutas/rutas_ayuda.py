import unicodedata
from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from aplicacion.nucleo.base_datos import obtener_bd
from aplicacion.nucleo.seguridad import obtener_usuario_actual
from aplicacion.modelos.modelos_bd import Usuario, ConsultaAyuda
from aplicacion.esquemas.esquemas_api import ConsultaAyudaSolicitud

enrutador = APIRouter(prefix="/api/ayuda", tags=["Centro de Ayuda"])


ARTICULOS_AYUDA = [
    {
        "id": "que-es-aegisart",
        "categoria": "Primeros pasos",
        "titulo": "¿Qué hace AegisArt y cómo protege mis ilustraciones?",
        "resumen": "Suite integral de defensa preventiva, certificación criptográfica en Blockchain y rastreo visual de copias digitales.",
        "contenido": (
            "AegisArt blinda tu obra antes de publicarla en redes sociales. Primero aplica una perturbación adversarial "
            "imperceptible que dificulta el aprendizaje no autorizado por IA generativa; incrusta una marca esteganográfica invisible "
            "en el dominio frecuencial (DCT/DWT); y finalmente registra la huella SHA-256 con sello temporal inmutable en Blockchain. "
            "Luego monitorea coincidencias y genera reportes técnicos en PDF listos para reclamos DMCA."
        ),
        "pasos": [
            "1. Sube tu ilustración en PNG, JPG o WEBP (máximo 20 MB) y elige tu nivel de protección.",
            "2. Descarga tu obra protegida junto con su Certificado Digital de Autoría.",
            "3. Monitorea URLs o recibe alertas ante copias detectadas y descarga tu evidencia técnica en PDF."
        ]
    },
    {
        "id": "escudo-anti-ia",
        "categoria": "Protección y Blockchain",
        "titulo": "¿La protección contra IA o la marca invisible alteran la calidad visual de mi obra?",
        "resumen": "El escudo actúa en frecuencias matemáticas imperceptibles para preservar tus colores y trazos intactos.",
        "contenido": (
            "No. La perturbación adversarial tipo Glaze se calibra según el nivel elegido (Ligera, Equilibrada o Máxima) "
            "sobre bordes de textura, y la firma esteganográfica DCT/DWT se incrusta en el canal de luminancia sin dejar marcas visibles "
            "como los sellos de agua tradicionales. Tu obra luce limpia para portafolios y redes."
        ),
        "pasos": [
            "• Ligera: Huella SHA-256, marca invisible DCT/DWT y certificado Blockchain.",
            "• Equilibrada (recomendada): Suma defensa adversarial balanceada sin distorsión perceptible.",
            "• Máxima: Refuerza las micro-perturbaciones y prioriza la vigilancia en plataforma."
        ]
    },
    {
        "id": "blockchain-certificado",
        "categoria": "Protección y Blockchain",
        "titulo": "¿Para qué sirve el Certificado Digital y el registro en Blockchain?",
        "resumen": "Genera una Prueba de Génesis inalterable con fecha exacta y hash criptográfico SHA-256.",
        "contenido": (
            "Las plataformas sociales suelen borrar metadatos EXIF al comprimir las imágenes. Al registrar el hash SHA-256 "
            "y el código de tu obra en el contrato inteligente RegistroAegisArt, obtienes una constancia temporal verificable "
            "de que poseías el archivo original antes de cualquier republicación no autorizada."
        ),
        "pasos": [
            "1. Cada registro genera un código de certificado (ej. AEG-2026-0024) y hash de transacción.",
            "2. Puedes consultar cualquier certificado desde la sección 'Certificados' o el detalle de tu obra."
        ]
    },
    {
        "id": "obra-inspirada",
        "categoria": "Protección y Blockchain",
        "titulo": "¿Cuándo debo declarar que mi obra fue inspirada en otra?",
        "resumen": "Permite transparentar homenajes o estudios derivados evitando alertas automáticas de plagio.",
        "contenido": (
            "Si realizaste una obra derivada o un homenaje basado en una creación ya registrada en AegisArt, activa la casilla "
            "de obra inspirada en el formulario de carga y selecciona la pieza de referencia. Nuestro modelo de inteligencia artificial "
            "considerará esa declaración y además enviará un aviso cortés por correo electrónico al autor original."
        ),
        "pasos": [
            "1. Marca '¿Esta obra está inspirada en otra obra de AegisArt?' al subir tu pieza.",
            "2. Selecciona la obra original en el selector del catálogo.",
            "3. El sistema registra el linaje de forma transparente."
        ]
    },
    {
        "id": "monitoreo-coincidencias",
        "categoria": "Monitoreo y Plagio",
        "titulo": "¿Cómo funciona el monitoreo por URL y el análisis de coincidencias?",
        "resumen": "Combina pHash perceptual multivista, embeddings semánticos CLIP (512-d) y detección de firma invisible.",
        "contenido": (
            "Cuando pegas una URL externa o subes una imagen sospechosa en Monitoreo, AegisArt compara la estructura visual "
            "(incluyendo recortes y espejos horizontales) y el contenido semántico frente a tus obras protegidas. Si la similitud "
            "supera el 65%, se registra una coincidencia para que la revises lado a lado y generes tu reporte PDF."
        ),
        "pasos": [
            "1. Pega el enlace de la imagen o súbela desde tu dispositivo en 'Monitoreo'.",
            "2. Revisa todas las coincidencias encontradas ordenadas por porcentaje de similitud.",
            "3. Descarga el Reporte Técnico en PDF para respaldar reclamos DMCA / Take-Down."
        ]
    },
    {
        "id": "reclamar-autoria",
        "categoria": "Monitoreo y Plagio",
        "titulo": "¿Qué hago si alguien subió mi obra primero a AegisArt sin autorización?",
        "resumen": "Puedes explorar el catálogo, comparar tu archivo original y enviar un reclamo formal a moderación.",
        "contenido": (
            "Ingresa a la sección 'Explorar y reclamar', busca la publicación no autorizada o sube tu archivo original para localizar "
            "coincidencias en el catálogo de otros usuarios. Desde ahí puedes presentar un reclamo adjuntando tu evidencia o boceto "
            "original; un moderador verificará las pruebas y clasificará el caso."
        ),
        "pasos": [
            "1. Abre 'Explorar y reclamar' desde el menú lateral.",
            "2. Selecciona la obra infractora y haz clic en 'Reportar plagio / Reclamar autoría'.",
            "3. Adjunta tu descripción y archivo de prueba para evaluación del equipo de moderación."
        ]
    },
    {
        "id": "planes-apariencia",
        "categoria": "Cuenta y Planes",
        "titulo": "¿Cómo gestiono mi suscripción, contraseña y modo claro u oscuro?",
        "resumen": "Personaliza tu entorno de trabajo, recupera tu acceso y administra tus límites de protección.",
        "contenido": (
            "En 'Configuración' puedes actualizar tus datos personales, cambiar tu contraseña, consultar los correos de aviso "
            "recibidos y alternar entre Modo Claro y Modo Oscuro según tu preferencia de trabajo. En 'Pagos y suscripciones' "
            "puedes cambiar de plan activo, actualizar tu método de pago y revisar tus comprobantes."
        ),
        "pasos": [
            "• Modo Claro/Oscuro: Disponible en el selector rápido superior y en Configuración -> Apariencia.",
            "• Recuperación de acceso: Usa '¿Olvidaste tu contraseña?' en el inicio de sesión para obtener un código válido por 15 minutos."
        ]
    },
]


def _normalizar_texto(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


@enrutador.get("/articulos")
def listar_articulos_ayuda(
    q: Optional[str] = None,
    categoria: Optional[str] = None
):
    """
    Devuelve la guía explicativa y preguntas frecuentes sobre el funcionamiento de AegisArt,
    con búsqueda insensible a tildes y mayúsculas y filtro por categoría.
    """
    categorias = ["Todas", "Primeros pasos", "Protección y Blockchain", "Monitoreo y Plagio", "Cuenta y Planes"]
    resultados = ARTICULOS_AYUDA

    if categoria and categoria != "Todas":
        resultados = [a for a in resultados if a["categoria"] == categoria]

    if q and q.strip():
        termino = _normalizar_texto(q.strip())
        filtrados = []
        for art in resultados:
            cuerpo_completo = " ".join([
                art["titulo"],
                art["resumen"],
                art["contenido"],
                art["categoria"],
                " ".join(art["pasos"]),
            ])
            if termino in _normalizar_texto(cuerpo_completo):
                filtrados.append(art)
        resultados = filtrados

    return {
        "categorias": categorias,
        "total": len(resultados),
        "articulos": resultados,
    }


@enrutador.post("/consultas")
def enviar_consulta_ayuda(
    datos: ConsultaAyudaSolicitud,
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    nueva = ConsultaAyuda(
        usuario_id=usuario_actual.id,
        asunto=datos.asunto.strip(),
        mensaje=datos.mensaje.strip(),
    )
    bd.add(nueva)
    bd.commit()
    bd.refresh(nueva)
    return {
        "mensaje": "Tu consulta fue enviada al equipo de soporte de AegisArt. Te responderemos pronto.",
        "consulta_id": nueva.id,
    }
