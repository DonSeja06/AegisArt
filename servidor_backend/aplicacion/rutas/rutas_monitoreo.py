import io
import os
import uuid
from datetime import datetime, timedelta
from typing import Optional
from PIL import Image
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session
from aplicacion.nucleo.base_datos import obtener_bd
from aplicacion.nucleo.configuracion import configuracion
from aplicacion.nucleo.seguridad import (
    obtener_usuario_actual,
    decodificar_token_usuario,
    esquema_oauth2,
    obtener_permisos_moderador,
)
from aplicacion.nucleo.utilidades import formatear_fecha_es
from aplicacion.modelos.modelos_bd import (
    Usuario, Obra, Coincidencia, EscaneoUrl, Notificacion
)
from aplicacion.esquemas.esquemas_api import (
    EscanearUrlSolicitud,
    ActualizarEstadoCoincidenciaSolicitud
)
from aplicacion.servicios.servicio_imagenes import (
    validar_archivo_imagen,
    calcular_sha256_archivo,
    extraer_y_verificar_marca_dct_dwt
)
from aplicacion.servicios.servicio_similitud import (
    descargar_imagenes_desde_url_temporal,
    detectar_nombre_plataforma,
    comparar_similitud_obras,
    calcular_hashes_multivista,
    obtener_embedding_clip
)
from aplicacion.servicios.servicio_reporte_pdf import generar_pdf_reporte_evidencia

enrutador = APIRouter(prefix="/api/monitoreo", tags=["Monitoreo, Coincidencias y Reportes"])

UMBRAL_COINCIDENCIA = 65.0


def _url_imagen_copia(coincidencia: Coincidencia, url_img_orig: str) -> str:
    ruta = coincidencia.ruta_imagen_copia or ""
    if "analizadas_url" in ruta:
        return f"{configuracion.BACKEND_PUBLIC_URL}/archivos/analizadas_url/{os.path.basename(ruta)}"
    if "protegidas" in ruta:
        return f"{configuracion.BACKEND_PUBLIC_URL}/archivos/protegidas/{os.path.basename(ruta)}"
    return url_img_orig


def _ejecutar_comparacion_multiobra(
    bd: Session,
    usuario_actual: Usuario,
    rutas_candidatas: list[str],
    obras_a_comparar: list[Obra],
    plataforma: str,
    url_origen: str,
) -> dict:
    """
    Compara una o varias imágenes candidatas contra una o varias obras del artista
    y registra TODAS las coincidencias válidas (>= 65%) detectadas.
    """
    coincidencias_creadas: list[dict] = []
    mejor_global = {
        "porcentaje_similitud": 0.0,
        "similitud_visual_phash": 0.0,
        "similitud_semantica_clip": 0.0,
        "marca_invisible_identificada": False,
        "obra_comparada": obras_a_comparar[0].titulo,
        "obra_id": obras_a_comparar[0].id,
    }

    siguiente_num = (bd.query(func.max(Coincidencia.id)).scalar() or 0) + 3
    obras_ya_emparejadas: set[int] = set()

    for ruta_cand in rutas_candidatas:
        hashes_mv = calcular_hashes_multivista(ruta_cand)
        vec_clip_cand = obtener_embedding_clip(ruta_cand)
        marca_cand, firma_cand = extraer_y_verificar_marca_dct_dwt(ruta_cand)
        hash_cand = calcular_sha256_archivo(ruta_cand)[:18]

        for obra in obras_a_comparar:
            if not obra.huella:
                continue
            comp = comparar_similitud_obras(
                phash_original=obra.huella.hash_phash,
                embedding_original_json=obra.huella.embedding_clip_json,
                ruta_imagen_candidata=ruta_cand,
                phash_candidata=hashes_mv["orig"],
                embedding_candidata=vec_clip_cand,
                marca_detectada_candidata=marca_cand,
                hash_copia_candidata=hash_cand,
                firma_detectada_candidata=firma_cand,
                codigo_obra_original=obra.codigo_obra,
                phash_candidata_multivista=hashes_mv,
            )
            porc = float(comp["porcentaje_similitud"])

            if porc > mejor_global["porcentaje_similitud"]:
                mejor_global = {
                    "porcentaje_similitud": porc,
                    "similitud_visual_phash": comp["similitud_visual_phash"],
                    "similitud_semantica_clip": comp["similitud_semantica_clip"],
                    "marca_invisible_identificada": comp["marca_invisible_identificada"],
                    "obra_comparada": obra.titulo,
                    "obra_id": obra.id,
                }

            if porc >= UMBRAL_COINCIDENCIA and obra.id not in obras_ya_emparejadas:
                obras_ya_emparejadas.add(obra.id)
                codigo_caso = f"AEG-2026-{siguiente_num:03d}"
                while bd.query(Coincidencia).filter(Coincidencia.codigo_caso == codigo_caso).first():
                    siguiente_num += 1
                    codigo_caso = f"AEG-2026-{siguiente_num:03d}"
                siguiente_num += 1

                coinc = Coincidencia(
                    codigo_caso=codigo_caso,
                    obra_original_id=obra.id,
                    plataforma=plataforma,
                    url_detectada=url_origen[:500],
                    ruta_imagen_copia=ruta_cand,
                    porcentaje_similitud=porc,
                    similitud_visual_phash=float(comp["similitud_visual_phash"]),
                    similitud_semantica_clip=float(comp["similitud_semantica_clip"]),
                    diferencias_detectadas=comp["diferencias_detectadas"],
                    marca_invisible_identificada=bool(comp["marca_invisible_identificada"]),
                    hash_copia_detectada=comp["hash_copia_detectada"],
                    estado_artista="Pendiente",
                    enviado_a_moderacion=porc >= 90.0,
                    motivo_reporte="Coincidencia automática >= 90%" if porc >= 90.0 else None,
                    estado_moderador="En revisión" if porc >= 90.0 else None,
                )
                obra.estado = "Coincidencia encontrada"
                bd.add(coinc)
                bd.flush()

                bd.add(Notificacion(
                    usuario_destino_id=usuario_actual.id,
                    rol_destino="artista",
                    titulo=f"Nueva coincidencia ({porc}%)",
                    mensaje=f"Se detectó una copia potencial de '{obra.titulo}' en {plataforma}.",
                    tipo="coincidencia",
                    referencia_codigo=codigo_caso,
                ))

                if porc >= 90.0:
                    for mod in bd.query(Usuario).filter(
                        Usuario.rol.in_(["moderador", "dueno"]),
                        Usuario.activo == True
                    ).all():
                        if mod.rol == "dueno" or obtener_permisos_moderador(mod).get("puede_resolver_apelaciones", True):
                            bd.add(Notificacion(
                                usuario_destino_id=mod.id,
                                rol_destino="moderador",
                                titulo=f"Coincidencia crítica ({porc}%): {codigo_caso}",
                                mensaje=f"Similitud detectada en {plataforma} sobre '{obra.titulo}'.",
                                tipo="coincidencia",
                                referencia_codigo=codigo_caso,
                            ))

                coincidencias_creadas.append({
                    "coincidencia_id": coinc.id,
                    "codigo_caso": coinc.codigo_caso,
                    "obra_id": obra.id,
                    "titulo_obra": obra.titulo,
                    "porcentaje_similitud": porc,
                    "similitud_visual_phash": float(comp["similitud_visual_phash"]),
                    "similitud_semantica_clip": float(comp["similitud_semantica_clip"]),
                    "marca_invisible_identificada": bool(comp["marca_invisible_identificada"]),
                    "diferencias_detectadas": comp["diferencias_detectadas"],
                })

    coincidencias_creadas.sort(key=lambda x: x["porcentaje_similitud"], reverse=True)

    nuevo_escaneo = EscaneoUrl(
        usuario_id=usuario_actual.id,
        obra_objetivo_id=mejor_global["obra_id"],
        url_ingresada=url_origen[:500],
        plataforma_detectada=plataforma,
        coincidencias_halladas=len(coincidencias_creadas),
        mayor_similitud=mejor_global["porcentaje_similitud"],
        estado_escaneo=(
            f"{len(coincidencias_creadas)} coincidencia{'s' if len(coincidencias_creadas) != 1 else ''} detectada{'s' if len(coincidencias_creadas) != 1 else ''}"
            if coincidencias_creadas else "Sin coincidencias"
        ),
    )
    bd.add(nuevo_escaneo)
    bd.commit()

    top = coincidencias_creadas[0] if coincidencias_creadas else None
    if len(coincidencias_creadas) > 1:
        mensaje = f"Se detectaron {len(coincidencias_creadas)} coincidencias (mayor similitud: {top['porcentaje_similitud']}% en '{top['titulo_obra']}')."
    elif top:
        mensaje = f"Se detectó una similitud del {top['porcentaje_similitud']}% con tu obra '{top['titulo_obra']}'."
    else:
        mensaje = f"Análisis finalizado ({mejor_global['porcentaje_similitud']}% de similitud máxima). No se encontraron copias significativas."

    return {
        "mensaje": mensaje,
        "coincidencia_detectada": len(coincidencias_creadas) > 0,
        "total_coincidencias_detectadas": len(coincidencias_creadas),
        "coincidencias_detectadas": coincidencias_creadas,
        "porcentaje_similitud": top["porcentaje_similitud"] if top else mejor_global["porcentaje_similitud"],
        "similitud_visual_phash": top["similitud_visual_phash"] if top else mejor_global["similitud_visual_phash"],
        "similitud_semantica_clip": top["similitud_semantica_clip"] if top else mejor_global["similitud_semantica_clip"],
        "marca_invisible_identificada": top["marca_invisible_identificada"] if top else mejor_global["marca_invisible_identificada"],
        "obra_comparada": top["titulo_obra"] if top else mejor_global["obra_comparada"],
        "coincidencia_id": top["coincidencia_id"] if top else None,
        "codigo_caso": top["codigo_caso"] if top else None,
    }


@enrutador.get("/estado")
def obtener_estado_monitoreo(
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Calcula en tiempo real desde PostgreSQL las coincidencias por plataforma
    y el historial de escaneos realizados por el artista.
    """
    obras_ids = [o.id for o in bd.query(Obra).filter(Obra.autor_id == usuario_actual.id).all()]
    coincidencias_usuario = bd.query(Coincidencia).filter(
        Coincidencia.obra_original_id.in_(obras_ids)
    ).all() if obras_ids else []

    escaneos = bd.query(EscaneoUrl).filter(
        EscaneoUrl.usuario_id == usuario_actual.id
    ).order_by(EscaneoUrl.id.desc()).limit(10).all()

    nombres_plataformas = [
        ("Pinterest", 48),
        ("Instagram", 65),
        ("Behance", 78),
        ("ArtStation", 92),
        ("X / Twitter", 44),
        ("Tumblr", 56),
        ("Reddit", 74),
        ("Google Images", 90),
        ("AegisArt (Catálogo interno)", 100),
        ("Archivo local verificado", 100),
        ("URL Web Externa", 100),
    ]

    historial_dinamico = []
    for nombre_plat, progreso_base in nombres_plataformas:
        cant = sum(1 for c in coincidencias_usuario if c.plataforma.lower() == nombre_plat.lower())
        if nombre_plat in ("URL Web Externa", "AegisArt (Catálogo interno)", "Archivo local verificado") and cant == 0:
            if not (nombre_plat == "URL Web Externa" and escaneos):
                continue
        historial_dinamico.append({
            "nombre": nombre_plat,
            "progreso": progreso_base,
            "estado": f"{cant} coincidencia{'s' if cant != 1 else ''}" if cant > 0 else "Sin cambios",
            "alerta": cant > 0
        })

    return {
        "plataformas_monitoreadas": len(historial_dinamico),
        "ultima_revision": "en tiempo real",
        "estado_global": "Activo" if obras_ids else "Sin obras en vigilancia",
        "historial_plataformas": historial_dinamico,
        "escaneos_url_recientes": [
            {
                "id": e.id,
                "url_ingresada": e.url_ingresada,
                "plataforma_detectada": e.plataforma_detectada,
                "coincidencias_halladas": e.coincidencias_halladas,
                "mayor_similitud": e.mayor_similitud,
                "estado_escaneo": e.estado_escaneo,
                "fecha": e.fecha_escaneo.strftime("%d/%m/%Y %H:%M")
            }
            for e in escaneos
        ]
    }


@enrutador.post("/escanear-url")
def analizar_url_temporal(
    datos: EscanearUrlSolicitud,
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Descarga la(s) imagen(es) de una URL externa y las compara contra las obras del artista,
    detectando y registrando una o múltiples coincidencias (>= 65%).
    """
    url_limpia = datos.url_temporal.strip()
    if not url_limpia or len(url_limpia) < 5:
        raise HTTPException(status_code=400, detail="Ingresa una URL válida para analizar.")

    consulta_obras = bd.query(Obra).filter(Obra.autor_id == usuario_actual.id)
    if datos.obra_id:
        consulta_obras = consulta_obras.filter(Obra.id == datos.obra_id)
    obras_a_comparar = consulta_obras.all()

    if not obras_a_comparar:
        raise HTTPException(
            status_code=400,
            detail="Primero debes tener al menos una obra registrada en AegisArt para buscar similitudes."
        )

    try:
        rutas_descargadas = descargar_imagenes_desde_url_temporal(url_limpia, max_imagenes=4)
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"No se pudo obtener una imagen válida desde la URL proporcionada: {e}"
        )

    plataforma = detectar_nombre_plataforma(url_limpia)
    return _ejecutar_comparacion_multiobra(
        bd=bd,
        usuario_actual=usuario_actual,
        rutas_candidatas=rutas_descargadas,
        obras_a_comparar=obras_a_comparar,
        plataforma=plataforma,
        url_origen=url_limpia,
    )


@enrutador.post("/escanear-archivo")
async def analizar_archivo_sospechoso(
    obra_id: Optional[int] = Form(None),
    plataforma: str = Form("Archivo local verificado"),
    archivo: UploadFile = File(...),
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Permite subir directamente una captura o imagen sospechosa encontrada en internet
    para compararla contra una o todas las obras del artista.
    """
    consulta_obras = bd.query(Obra).filter(Obra.autor_id == usuario_actual.id)
    if obra_id:
        consulta_obras = consulta_obras.filter(Obra.id == obra_id)
    obras_a_comparar = consulta_obras.all()

    if not obras_a_comparar:
        raise HTTPException(
            status_code=400,
            detail="Primero debes tener al menos una obra registrada en AegisArt para buscar similitudes."
        )

    bytes_archivo = await archivo.read()
    es_valido, msg_val, fmt_norm, _ = validar_archivo_imagen(archivo.filename or "", len(bytes_archivo))
    if not es_valido:
        raise HTTPException(status_code=400, detail=msg_val)

    try:
        with Image.open(io.BytesIO(bytes_archivo)) as img_verif:
            img_verif.verify()
    except Exception:
        raise HTTPException(status_code=400, detail="El archivo seleccionado no contiene una imagen válida o está dañado.")

    os.makedirs("archivos_subidos/analizadas_url", exist_ok=True)
    ruta_dest = os.path.join("archivos_subidos", "analizadas_url", f"upload_{uuid.uuid4().hex[:10]}.{fmt_norm.lower()}")
    with open(ruta_dest, "wb") as f:
        f.write(bytes_archivo)

    return _ejecutar_comparacion_multiobra(
        bd=bd,
        usuario_actual=usuario_actual,
        rutas_candidatas=[ruta_dest],
        obras_a_comparar=obras_a_comparar,
        plataforma=(plataforma or "Archivo local verificado").strip()[:50],
        url_origen=f"archivo://{os.path.basename(archivo.filename or 'sospechosa.png')}",
    )


@enrutador.get("/coincidencias")
def listar_coincidencias(
    filtro: str = "Todas",
    obra_id: Optional[int] = None,
    orden: str = "similitud_desc",
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Lista las coincidencias detectadas con filtros ('Todas', 'Similitud > 90%', 'Últimas 24 horas'),
    filtro por obra específica y ordenación por nivel de similitud o fecha.
    """
    obras_ids = [o.id for o in bd.query(Obra).filter(Obra.autor_id == usuario_actual.id).all()]
    if not obras_ids:
        return []

    consulta = bd.query(Coincidencia).filter(Coincidencia.obra_original_id.in_(obras_ids))
    if obra_id:
        consulta = consulta.filter(Coincidencia.obra_original_id == obra_id)

    if filtro == "Similitud > 90%":
        consulta = consulta.filter(Coincidencia.porcentaje_similitud >= 90.0)
    elif filtro == "Últimas 24 horas":
        hace_24h = datetime.utcnow() - timedelta(hours=24)
        consulta = consulta.filter(Coincidencia.fecha_deteccion >= hace_24h)

    if orden == "similitud_asc":
        consulta = consulta.order_by(Coincidencia.porcentaje_similitud.asc(), Coincidencia.id.desc())
    elif orden == "recientes":
        consulta = consulta.order_by(Coincidencia.fecha_deteccion.desc(), Coincidencia.id.desc())
    else:
        consulta = consulta.order_by(Coincidencia.porcentaje_similitud.desc(), Coincidencia.id.desc())

    lista = consulta.all()

    salida = []
    for c in lista:
        obra_orig = c.obra_original
        archivo_orig = os.path.basename(obra_orig.ruta_protegida or obra_orig.ruta_original)
        url_img_orig = f"{configuracion.BACKEND_PUBLIC_URL}/archivos/protegidas/{archivo_orig}"
        url_img_copia = _url_imagen_copia(c, url_img_orig)

        salida.append({
            "id": c.id,
            "codigo_caso": c.codigo_caso,
            "obra_id": obra_orig.id,
            "codigo_obra": obra_orig.codigo_obra,
            "titulo_obra": obra_orig.titulo,
            "plataforma": c.plataforma,
            "url_detectada": c.url_detectada,
            "porcentaje_similitud": c.porcentaje_similitud,
            "similitud_visual_phash": c.similitud_visual_phash,
            "similitud_semantica_clip": c.similitud_semantica_clip,
            "diferencias_detectadas": c.diferencias_detectadas,
            "marca_invisible_identificada": c.marca_invisible_identificada,
            "estado_artista": c.estado_artista,
            "url_imagen_original": url_img_orig,
            "url_imagen_copia": url_img_copia,
            "fecha_deteccion": formatear_fecha_es(c.fecha_deteccion, "corto_coma")
        })
    return salida


@enrutador.get("/coincidencias/{coincidencia_id}")
def obtener_detalle_coincidencia(
    coincidencia_id: int,
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    c = bd.query(Coincidencia).filter(Coincidencia.id == coincidencia_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Coincidencia no encontrada.")
    obra = c.obra_original
    if obra.autor_id != usuario_actual.id and usuario_actual.rol not in ("moderador", "dueno"):
        raise HTTPException(status_code=403, detail="No tienes permisos para ver esta coincidencia.")

    archivo_orig = os.path.basename(obra.ruta_protegida or obra.ruta_original)
    url_img_orig = f"{configuracion.BACKEND_PUBLIC_URL}/archivos/protegidas/{archivo_orig}"
    url_img_copia = _url_imagen_copia(c, url_img_orig)

    return {
        "id": c.id,
        "codigo_caso": c.codigo_caso,
        "obra_id": obra.id,
        "codigo_obra": obra.codigo_obra,
        "titulo_obra": obra.titulo,
        "autor": obra.autor.nombre_apellido if obra.autor else "Artista AegisArt",
        "plataforma": c.plataforma,
        "url_detectada": c.url_detectada,
        "porcentaje_similitud": c.porcentaje_similitud,
        "similitud_visual_phash": c.similitud_visual_phash,
        "similitud_semantica_clip": c.similitud_semantica_clip,
        "diferencias_detectadas": c.diferencias_detectadas,
        "marca_invisible_identificada": c.marca_invisible_identificada,
        "hash_original": obra.huella.hash_sha256 if obra.huella else "",
        "hash_original_corto": (obra.huella.hash_sha256[:10] + "..." + obra.huella.hash_sha256[-4:]) if obra.huella else "",
        "hash_copia_corto": c.hash_copia_detectada[:10] + "..." + c.hash_copia_detectada[-4:],
        "transaccion_blockchain": obra.registro_blockchain.hash_transaccion if obra.registro_blockchain else "",
        "codigo_certificado": obra.registro_blockchain.codigo_certificado if obra.registro_blockchain else "",
        "estado_artista": c.estado_artista,
        "estado_moderador": c.estado_moderador,
        "comentarios_moderador": c.comentarios_moderador,
        "url_imagen_original": url_img_orig,
        "url_imagen_copia": url_img_copia,
        "fecha_registro_obra": formatear_fecha_es(obra.fecha_registro, "dia_mes"),
        "fecha_deteccion": formatear_fecha_es(c.fecha_deteccion, "dia_mes")
    }


@enrutador.put("/coincidencias/{coincidencia_id}/estado")
def actualizar_estado_coincidencia(
    coincidencia_id: int,
    datos: ActualizarEstadoCoincidenciaSolicitud,
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    c = bd.query(Coincidencia).filter(Coincidencia.id == coincidencia_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Coincidencia no encontrada.")
    if c.obra_original.autor_id != usuario_actual.id and usuario_actual.rol not in ("moderador", "dueno"):
        raise HTTPException(status_code=403, detail="No puedes modificar una coincidencia que no pertenece a tus obras.")

    if datos.estado_artista not in ("Confirmado", "Descartado", "Reclamo", "Pendiente"):
        raise HTTPException(status_code=400, detail="Estado de coincidencia inválido.")

    if datos.estado_artista == "Reclamo":
        c.estado_artista = "Confirmado"
        c.enviado_a_moderacion = True
        c.estado_moderador = "En revisión"
        c.motivo_reporte = c.motivo_reporte or "Uso sin autorización"
        for mod in bd.query(Usuario).filter(
            Usuario.rol.in_(["moderador", "dueno"]),
            Usuario.activo == True
        ).all():
            if mod.rol == "dueno" or obtener_permisos_moderador(mod).get("puede_resolver_apelaciones", True):
                bd.add(Notificacion(
                    usuario_destino_id=mod.id,
                    rol_destino="moderador",
                    titulo=f"Apelación enviada a revisión: {c.codigo_caso}",
                    mensaje=f"Reclamo formal sobre '{c.obra_original.titulo}' ({c.porcentaje_similitud}% similitud).",
                    tipo="coincidencia",
                    referencia_codigo=c.codigo_caso
                ))
    else:
        c.estado_artista = datos.estado_artista

    bd.commit()
    return {"mensaje": f"Estado de la coincidencia actualizado a '{c.estado_artista}'."}


@enrutador.get("/coincidencias/{coincidencia_id}/descargar-reporte-pdf")
def descargar_reporte_autoria_pdf(
    coincidencia_id: int,
    token_q: Optional[str] = Query(None, alias="token"),
    token_hdr: Optional[str] = Depends(esquema_oauth2),
    bd: Session = Depends(obtener_bd)
):
    """
    Descarga el reporte de autoría legal en formato PDF con la evidencia técnica real de la coincidencia elegida.
    """
    token = token_hdr or token_q
    if not token:
        raise HTTPException(status_code=401, detail="Debes iniciar sesión para descargar el reporte PDF.")
    usuario_actual = decodificar_token_usuario(token, bd)

    c = bd.query(Coincidencia).filter(Coincidencia.id == coincidencia_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Coincidencia no encontrada.")

    obra = c.obra_original
    if obra.autor_id != usuario_actual.id and usuario_actual.rol not in ("moderador", "dueno"):
        raise HTTPException(status_code=403, detail="No tienes permisos para descargar este reporte.")

    datos_pdf = {
        "codigo_caso": c.codigo_caso,
        "titulo_obra": obra.titulo,
        "autor": obra.autor.nombre_apellido if obra.autor else "Artista AegisArt",
        "codigo_certificado": obra.registro_blockchain.codigo_certificado if obra.registro_blockchain else "Pendiente",
        "fecha_registro": formatear_fecha_es(obra.fecha_registro, "largo"),
        "hash_original": obra.huella.hash_sha256 if obra.huella else "Sin huella",
        "tx_blockchain": obra.registro_blockchain.hash_transaccion if obra.registro_blockchain else "Sin transacción",
        "direccion_contrato": obra.registro_blockchain.direccion_contrato if obra.registro_blockchain else "",
        "plataforma": c.plataforma,
        "url_detectada": c.url_detectada,
        "porcentaje_similitud": c.porcentaje_similitud,
        "marca_identificada": c.marca_invisible_identificada,
        "hash_copia": c.hash_copia_detectada,
        "diferencias": c.diferencias_detectadas
    }
    pdf_bytes = generar_pdf_reporte_evidencia(datos_pdf)
    nombre_descarga = f"Reporte_Evidencia_{c.codigo_caso}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nombre_descarga}"'}
    )
