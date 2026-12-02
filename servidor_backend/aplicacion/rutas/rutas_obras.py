import os
import json
import hashlib
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, Response
from sqlalchemy import func
from sqlalchemy.orm import Session
from aplicacion.nucleo.base_datos import obtener_bd
from aplicacion.nucleo.configuracion import configuracion
from aplicacion.nucleo.seguridad import (
    obtener_usuario_actual,
    obtener_usuario_token_flexible,
    obtener_permisos_moderador,
)
from aplicacion.nucleo.utilidades import formatear_fecha_es
from aplicacion.modelos.modelos_bd import (
    Usuario, Obra, HuellaObra, RegistroBlockchain, Coincidencia, Notificacion, ReportePlagio
)
from aplicacion.servicios.servicio_imagenes import (
    validar_archivo_imagen,
    procesar_y_blindar_obra,
    extraer_y_verificar_marca_dct_dwt
)
from aplicacion.servicios.servicio_similitud import (
    calcular_hashes_multivista,
    obtener_embedding_clip,
    comparar_similitud_obras
)
from aplicacion.servicios.servicio_blockchain import (
    registrar_obra_en_blockchain,
    consultar_obra_en_blockchain
)
from aplicacion.servicios.servicio_nube_r2 import subir_obra_a_cloudflare_r2
from aplicacion.servicios.servicio_ia_apf3 import predecir_obra_sospechosa_ml
from aplicacion.servicios.servicio_correo import enviar_correo_inspiracion
from aplicacion.servicios.servicio_reporte_pdf import generar_pdf_autoria_obra

enrutador = APIRouter(prefix="/api/obras", tags=["Gestión y Protección de Obras"])

UMBRAL_SIMILITUD_INTERNA = 75.0
TIPOS_MIME_IMAGEN = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def _url_archivo_protegido(obra: Obra) -> str:
    archivo = os.path.basename(obra.ruta_protegida or obra.ruta_original)
    return f"{configuracion.BACKEND_PUBLIC_URL}/archivos/protegidas/{archivo}"


def _obtener_obra_autorizada(obra_id: int, usuario_actual: Usuario, bd: Session) -> Obra:
    """Recupera una obra verificando existencia y permisos del autor o moderación."""
    obra = bd.query(Obra).filter(Obra.id == obra_id).first()
    if not obra:
        raise HTTPException(status_code=404, detail="La obra solicitada no existe.")
    if obra.autor_id != usuario_actual.id and usuario_actual.rol not in ("moderador", "dueno"):
        raise HTTPException(status_code=403, detail="No tienes permisos para acceder a esta obra.")
    return obra


@enrutador.get("/resumen-inicio")
def obtener_resumen_inicio(
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Datos dinámicos desde PostgreSQL para el panel de inicio del artista.
    """
    obras_usuario = bd.query(Obra).filter(Obra.autor_id == usuario_actual.id).order_by(Obra.fecha_registro.desc()).all()
    ids_obras = [o.id for o in obras_usuario]

    total_protegidas = len(obras_usuario)
    total_monitoreando = sum(1 for o in obras_usuario if o.estado in ("Monitoreando", "Protegida", "Coincidencia encontrada"))
    total_certificados = bd.query(RegistroBlockchain).filter(
        RegistroBlockchain.obra_id.in_(ids_obras)
    ).count() if ids_obras else 0

    coincidencias = bd.query(Coincidencia).filter(
        Coincidencia.obra_original_id.in_(ids_obras)
    ).order_by(Coincidencia.fecha_deteccion.desc()).all() if ids_obras else []

    notificaciones = bd.query(Notificacion).filter(
        Notificacion.usuario_destino_id == usuario_actual.id
    ).order_by(Notificacion.fecha_creacion.desc()).limit(10).all()

    actividad_dinamica = []
    if coincidencias:
        actividad_dinamica.append({
            "etiqueta": f"Coincidencia detectada ({coincidencias[0].porcentaje_similitud}%)",
            "tiempo": coincidencias[0].fecha_deteccion.strftime("%d/%m %H:%M"),
            "tipo": "alerta"
        })
    if obras_usuario:
        actividad_dinamica.append({
            "etiqueta": f"Certificado disponible ({obras_usuario[0].titulo})",
            "tiempo": obras_usuario[0].fecha_registro.strftime("%d/%m %H:%M"),
            "tipo": "exito"
        })
        actividad_dinamica.append({
            "etiqueta": f"Monitoreo activo ({total_monitoreando} obras)",
            "tiempo": "Actualizado",
            "tipo": "info"
        })
    else:
        actividad_dinamica.append({
            "etiqueta": "Cuenta creada sin obras registradas aún",
            "tiempo": "Hoy",
            "tipo": "info"
        })

    return {
        "nombre_saludo": usuario_actual.nombre_apellido.split()[0],
        "metricas": {
            "obras_protegidas": total_protegidas,
            "coincidencias": len(coincidencias),
            "monitoreando": total_monitoreando,
            "certificados": total_certificados
        },
        "vigilancia_semanas": [
            max(0, len(coincidencias) - 2),
            max(0, len(coincidencias) - 1),
            len(coincidencias),
            total_protegidas,
            total_certificados,
            len(coincidencias) + total_protegidas
        ],
        "actividad_reciente": actividad_dinamica,
        "notificaciones_no_leidas": sum(1 for n in notificaciones if not n.leida),
        "notificaciones": [
            {
                "id": n.id,
                "titulo": n.titulo,
                "mensaje": n.mensaje,
                "tipo": n.tipo,
                "leida": bool(n.leida),
                "referencia_codigo": n.referencia_codigo,
                "fecha": n.fecha_creacion.strftime("%d/%m %H:%M") if n.fecha_creacion else ""
            }
            for n in notificaciones
        ]
    }


@enrutador.get("/catalogo-inspiracion")
def listar_catalogo_para_inspiracion(
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Devuelve la lista de obras registradas en la plataforma para declarar inspiración previa.
    """
    obras = bd.query(Obra).filter(Obra.estado != "Rechazada").order_by(Obra.id.asc()).all()
    return [
        {
            "id": o.id,
            "codigo_obra": o.codigo_obra,
            "titulo": o.titulo,
            "autor": o.autor.nombre_apellido if o.autor else "Artista AegisArt",
            "es_propia": o.autor_id == usuario_actual.id,
        }
        for o in obras
    ]


@enrutador.get("/explorar-catalogo")
def explorar_catalogo_terceros(
    buscar: Optional[str] = None,
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Permite a un artista explorar obras subidas por otros usuarios en AegisArt
    para detectar si alguien subió primero su obra sin autorización y reclamar su autoría.
    """
    consulta = bd.query(Obra).filter(
        Obra.autor_id != usuario_actual.id,
        Obra.estado != "Rechazada"
    )
    if buscar and buscar.strip():
        termino = f"%{buscar.strip()}%"
        consulta = consulta.filter(
            (Obra.titulo.ilike(termino)) | (Obra.codigo_obra.ilike(termino))
        )

    obras = consulta.order_by(Obra.id.desc()).all()
    reportes_propios = {
        r.obra_reportada_id: r
        for r in bd.query(ReportePlagio).filter(ReportePlagio.reportante_id == usuario_actual.id).all()
    }

    return [
        {
            "id": o.id,
            "codigo_obra": o.codigo_obra,
            "titulo": o.titulo,
            "descripcion": o.descripcion or "",
            "autor": o.autor.nombre_apellido if o.autor else "Artista AegisArt",
            "estado": o.estado,
            "fecha_registro": formatear_fecha_es(o.fecha_registro, "corto_coma"),
            "url_imagen": _url_archivo_protegido(o),
            "hash_corto": o.huella.hash_sha256[:18] if o.huella else "",
            "estado_mi_reporte": reportes_propios[o.id].estado if o.id in reportes_propios else None,
        }
        for o in obras
    ]


@enrutador.post("/buscar-similares-catalogo")
async def buscar_similares_en_catalogo(
    archivo: UploadFile = File(...),
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Compara una imagen propia del artista contra obras subidas por otros usuarios en AegisArt
    para identificar si alguien registró su obra sin autorización.
    """
    contenido = await archivo.read()
    es_valido, msg_val, formato_norm, _ = validar_archivo_imagen(archivo.filename or "", len(contenido))
    if not es_valido:
        raise HTTPException(status_code=400, detail=msg_val)

    os.makedirs("archivos_subidos/analizadas_url", exist_ok=True)
    ruta_temp = os.path.join("archivos_subidos", "analizadas_url", f"busqueda_{usuario_actual.id}_{int(datetime.utcnow().timestamp())}.{formato_norm.lower()}")
    with open(ruta_temp, "wb") as f:
        f.write(contenido)

    try:
        hashes_mv = calcular_hashes_multivista(ruta_temp)
        vec_clip = obtener_embedding_clip(ruta_temp)
        marca_det, firma_det = extraer_y_verificar_marca_dct_dwt(ruta_temp)
    except Exception as err:
        if os.path.exists(ruta_temp):
            os.remove(ruta_temp)
        raise HTTPException(status_code=400, detail=f"No se pudo procesar la imagen enviada: {err}")

    try:
        obras_otros = bd.query(Obra).filter(
            Obra.autor_id != usuario_actual.id,
            Obra.estado != "Rechazada"
        ).all()

        coincidencias = []
        for o in obras_otros:
            if not o.huella:
                continue
            comp = comparar_similitud_obras(
                phash_original=o.huella.hash_phash,
                embedding_original_json=o.huella.embedding_clip_json,
                ruta_imagen_candidata=ruta_temp,
                phash_candidata=hashes_mv["orig"],
                embedding_candidata=vec_clip,
                marca_detectada_candidata=marca_det,
                firma_detectada_candidata=firma_det,
                codigo_obra_original=o.codigo_obra,
                phash_candidata_multivista=hashes_mv,
            )
            if comp["porcentaje_similitud"] >= 60.0:
                coincidencias.append({
                    "obra_id": o.id,
                    "codigo_obra": o.codigo_obra,
                    "titulo": o.titulo,
                    "autor": o.autor.nombre_apellido if o.autor else "Artista AegisArt",
                    "fecha_registro": formatear_fecha_es(o.fecha_registro, "corto_coma"),
                    "url_imagen": _url_archivo_protegido(o),
                    "porcentaje_similitud": comp["porcentaje_similitud"],
                    "similitud_visual_phash": comp["similitud_visual_phash"],
                    "similitud_semantica_clip": comp["similitud_semantica_clip"],
                    "diferencias_detectadas": comp["diferencias_detectadas"],
                })

        coincidencias.sort(key=lambda x: x["porcentaje_similitud"], reverse=True)
        return {
            "total_encontradas": len(coincidencias),
            "coincidencias": coincidencias,
        }
    finally:
        if os.path.exists(ruta_temp):
            try:
                os.remove(ruta_temp)
            except OSError:
                pass


@enrutador.get("/mis-reportes-plagio")
def listar_mis_reportes_plagio(
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    reportes = bd.query(ReportePlagio).filter(
        ReportePlagio.reportante_id == usuario_actual.id
    ).order_by(ReportePlagio.id.desc()).all()

    return [
        {
            "id": r.id,
            "codigo_reporte": r.codigo_reporte,
            "obra_reportada_id": r.obra_reportada_id,
            "codigo_obra": r.obra_reportada.codigo_obra if r.obra_reportada else "",
            "titulo_obra": r.obra_reportada.titulo if r.obra_reportada else "",
            "autor_reportado": r.obra_reportada.autor.nombre_apellido if (r.obra_reportada and r.obra_reportada.autor) else "",
            "url_imagen_reportada": _url_archivo_protegido(r.obra_reportada) if r.obra_reportada else "",
            "motivo": r.motivo,
            "descripcion_evidencia": r.descripcion_evidencia,
            "url_evidencia_externa": r.url_evidencia_externa,
            "similitud_prueba_porcentaje": r.similitud_prueba_porcentaje,
            "estado": r.estado,
            "clasificacion_caso": r.clasificacion_caso,
            "comentarios_moderador": r.comentarios_moderador,
            "fecha_creacion": formatear_fecha_es(r.fecha_creacion, "corto_coma"),
            "fecha_resolucion": formatear_fecha_es(r.fecha_resolucion, "corto_coma") if r.fecha_resolucion else None,
        }
        for r in reportes
    ]


@enrutador.post("/{obra_id}/reportar-plagio")
async def reportar_plagio_autor_previo(
    obra_id: int,
    motivo: str = Form(...),
    descripcion_evidencia: str = Form(...),
    url_evidencia_externa: Optional[str] = Form(""),
    archivo_prueba: Optional[UploadFile] = File(None),
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Permite a un artista reportar que otra persona subió primero su obra sin autorización
    en AegisArt para reclamar su autoría.
    """
    obra = bd.query(Obra).filter(Obra.id == obra_id).first()
    if not obra:
        raise HTTPException(status_code=404, detail="La obra que intentas reportar no existe.")
    if obra.autor_id == usuario_actual.id:
        raise HTTPException(status_code=400, detail="No puedes reportar una obra registrada bajo tu propia cuenta.")

    motivo_limpio = motivo.strip()
    desc_limpia = descripcion_evidencia.strip()
    if len(motivo_limpio) < 3:
        raise HTTPException(status_code=400, detail="Selecciona o indica un motivo válido para el reporte.")
    if len(desc_limpia) < 15:
        raise HTTPException(status_code=400, detail="Describe tu evidencia con al menos 15 caracteres.")
    if len(desc_limpia) > 1000:
        raise HTTPException(status_code=400, detail="La descripción de evidencia no debe superar los 1000 caracteres.")

    existe_pendiente = bd.query(ReportePlagio).filter(
        ReportePlagio.obra_reportada_id == obra.id,
        ReportePlagio.reportante_id == usuario_actual.id,
        ReportePlagio.estado == "Pendiente"
    ).first()
    if existe_pendiente:
        raise HTTPException(
            status_code=400,
            detail=f"Ya tienes un reclamo pendiente ({existe_pendiente.codigo_reporte}) sobre esta obra."
        )

    ruta_prueba = None
    hash_prueba = None
    similitud_prueba = None

    if archivo_prueba and archivo_prueba.filename:
        bytes_prueba = await archivo_prueba.read()
        es_valido, msg_val, fmt_norm, _ = validar_archivo_imagen(archivo_prueba.filename, len(bytes_prueba))
        if not es_valido:
            raise HTTPException(status_code=400, detail=f"Archivo de prueba inválido: {msg_val}")

        os.makedirs("archivos_subidos/evidencias_plagio", exist_ok=True)
        nombre_prueba = f"rep_{obra.codigo_obra.lower()}_{usuario_actual.id}_{int(datetime.utcnow().timestamp())}.{fmt_norm.lower()}"
        ruta_prueba = os.path.join("archivos_subidos", "evidencias_plagio", nombre_prueba)
        with open(ruta_prueba, "wb") as f:
            f.write(bytes_prueba)
        hash_prueba = "0x" + hashlib.sha256(bytes_prueba).hexdigest()

        if obra.huella:
            try:
                hashes_mv = calcular_hashes_multivista(ruta_prueba)
                vec_clip = obtener_embedding_clip(ruta_prueba)
                comp = comparar_similitud_obras(
                    phash_original=obra.huella.hash_phash,
                    embedding_original_json=obra.huella.embedding_clip_json,
                    ruta_imagen_candidata=ruta_prueba,
                    phash_candidata=hashes_mv["orig"],
                    embedding_candidata=vec_clip,
                    marca_detectada_candidata=False,
                    codigo_obra_original=obra.codigo_obra,
                    phash_candidata_multivista=hashes_mv,
                )
                similitud_prueba = float(comp["porcentaje_similitud"])
            except Exception as err:
                if os.path.exists(ruta_prueba):
                    os.remove(ruta_prueba)
                raise HTTPException(status_code=400, detail=f"La imagen de prueba está dañada o no se pudo leer: {err}")

    siguiente = (bd.query(func.max(ReportePlagio.id)).scalar() or 0) + 1
    codigo_reporte = f"REP-2026-{siguiente:03d}"
    while bd.query(ReportePlagio).filter(ReportePlagio.codigo_reporte == codigo_reporte).first():
        siguiente += 1
        codigo_reporte = f"REP-2026-{siguiente:03d}"

    nuevo_reporte = ReportePlagio(
        codigo_reporte=codigo_reporte,
        obra_reportada_id=obra.id,
        reportante_id=usuario_actual.id,
        motivo=motivo_limpio,
        descripcion_evidencia=desc_limpia,
        url_evidencia_externa=(url_evidencia_externa or "").strip()[:500] or None,
        ruta_archivo_prueba=ruta_prueba,
        hash_prueba_sha256=hash_prueba,
        similitud_prueba_porcentaje=similitud_prueba,
        estado="Pendiente",
    )
    bd.add(nuevo_reporte)

    moderadores = bd.query(Usuario).filter(
        Usuario.rol.in_(["moderador", "dueno"]),
        Usuario.activo == True
    ).all()
    for mod in moderadores:
        if mod.rol == "dueno" or obtener_permisos_moderador(mod).get("puede_gestionar_reportes", True):
            bd.add(Notificacion(
                usuario_destino_id=mod.id,
                rol_destino="moderador",
                titulo=f"Reclamo de autoría recibido: {codigo_reporte}",
                mensaje=f"{usuario_actual.nombre_apellido} reportó la obra '{obra.titulo}' ({obra.codigo_obra}) por {motivo_limpio}.",
                tipo="reporte_plagio",
                referencia_codigo=codigo_reporte,
            ))

    bd.commit()
    bd.refresh(nuevo_reporte)

    return {
        "mensaje": f"Tu reclamo {codigo_reporte} fue registrado y enviado al equipo de moderación.",
        "reporte": {
            "id": nuevo_reporte.id,
            "codigo_reporte": nuevo_reporte.codigo_reporte,
            "estado": nuevo_reporte.estado,
            "similitud_prueba_porcentaje": nuevo_reporte.similitud_prueba_porcentaje,
        }
    }


@enrutador.get("")
def listar_mis_obras(
    buscar: Optional[str] = None,
    filtro_estado: Optional[str] = "Todas",
    solo_usuario: bool = True,
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Lista las obras registradas del artista con búsqueda y filtros de estado.
    """
    consulta = bd.query(Obra)
    if solo_usuario:
        consulta = consulta.filter(Obra.autor_id == usuario_actual.id)

    if buscar and buscar.strip():
        consulta = consulta.filter(Obra.titulo.ilike(f"%{buscar.strip()}%"))

    if filtro_estado and filtro_estado not in ("Todas", "Todos"):
        mapeo_estados = {
            "Protegidas": "Protegida",
            "Protegida": "Protegida",
            "Monitoreando": "Monitoreando",
            "Coincidencia encontrada": "Coincidencia encontrada",
            "En revisión": "En revisión",
            "Rechazadas": "Rechazada",
            "Rechazada": "Rechazada",
        }
        estado_bd = mapeo_estados.get(filtro_estado, filtro_estado)
        consulta = consulta.filter(Obra.estado == estado_bd)

    obras = consulta.order_by(Obra.id.desc()).all()

    return [
        {
            "id": o.id,
            "codigo_obra": o.codigo_obra,
            "titulo": o.titulo,
            "descripcion": o.descripcion,
            "formato": o.formato,
            "tamano_mb": o.tamano_mb,
            "estado": o.estado,
            "nivel_proteccion": o.nivel_proteccion,
            "proteccion_ia_activa": o.proteccion_ia_activa,
            "marca_invisible_activa": o.marca_invisible_activa,
            "fecha_registro": formatear_fecha_es(o.fecha_registro, "corto_coma"),
            "url_imagen": _url_archivo_protegido(o),
            "hash_sha256": o.huella.hash_sha256 if o.huella else "",
            "codigo_certificado": o.registro_blockchain.codigo_certificado if o.registro_blockchain else "",
            "obra_inspirada_id": o.obra_inspirada_id,
            "obra_inspirada_titulo": o.obra_inspirada_en.titulo if o.obra_inspirada_en else None,
            "es_sospechosa": o.es_sospechosa,
            "motivo_sospecha": o.motivo_sospecha,
            "estado_moderacion": o.estado_moderacion
        }
        for o in obras
    ]


@enrutador.post("/proteger-y-registrar")
async def proteger_y_registrar_nueva_obra(
    titulo: str = Form(...),
    descripcion: Optional[str] = Form(""),
    nivel_proteccion: str = Form("Equilibrada"),
    obra_inspirada_id: Optional[int] = Form(None),
    archivo: UploadFile = File(...),
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Ejecuta el flujo completo de protección, registro blockchain, clasificación ML,
    alertas de similitud interna, notificación de moderadores y aviso por correo de inspiración.
    """
    titulo_limpio = titulo.strip()
    if not titulo_limpio:
        raise HTTPException(status_code=400, detail="El título de la obra es obligatorio.")
    if len(titulo_limpio) > 120:
        raise HTTPException(status_code=400, detail="El título no puede superar los 120 caracteres.")

    obra_ref: Obra | None = None
    if obra_inspirada_id is not None and obra_inspirada_id > 0:
        obra_ref = bd.query(Obra).filter(Obra.id == obra_inspirada_id).first()
        if not obra_ref:
            raise HTTPException(status_code=404, detail="La obra de referencia seleccionada no existe.")

    contenido_bytes = await archivo.read()
    es_valido, mensaje_val, formato_norm, tamano_mb = validar_archivo_imagen(
        archivo.filename or "", len(contenido_bytes)
    )
    if not es_valido:
        raise HTTPException(status_code=400, detail=mensaje_val)

    hash_sha256_previo = "0x" + hashlib.sha256(contenido_bytes).hexdigest()
    if bd.query(HuellaObra).filter(HuellaObra.hash_sha256 == hash_sha256_previo).first():
        raise HTTPException(
            status_code=400,
            detail="Esta obra exacta (misma huella SHA-256) ya se encuentra registrada en AegisArt."
        )

    max_id = bd.query(func.max(Obra.id)).scalar() or 0
    siguiente_num = max_id + 1
    codigo_obra = f"OBRA-{siguiente_num:03d}"
    codigo_certificado = f"AEG-2026-{siguiente_num + 23:04d}"

    nombre_archivo_limpio = os.path.basename(archivo.filename or f"obra.{formato_norm.lower()}")
    nombre_seguro = f"{codigo_obra.lower()}_{nombre_archivo_limpio}"
    ruta_original = os.path.join("archivos_subidos", "originales", nombre_seguro)
    ruta_protegida = os.path.join("archivos_subidos", "protegidas", nombre_seguro)

    os.makedirs(os.path.dirname(ruta_original), exist_ok=True)
    with open(ruta_original, "wb") as f:
        f.write(contenido_bytes)

    try:
        datos_blindaje = procesar_y_blindar_obra(
            ruta_original=ruta_original,
            ruta_protegida=ruta_protegida,
            codigo_obra=codigo_obra,
            nivel_proteccion=nivel_proteccion
        )
    except ValueError as err:
        if os.path.exists(ruta_original):
            os.remove(ruta_original)
        raise HTTPException(status_code=400, detail=f"Archivo de imagen corrupto o ilegible: {err}")

    info_r2 = subir_obra_a_cloudflare_r2(ruta_protegida, nombre_seguro)

    hashes_mv = calcular_hashes_multivista(ruta_original)
    phash = hashes_mv["orig"]
    dhash = hashes_mv["dhash"]
    vector_clip = obtener_embedding_clip(ruta_original)
    marca_ajena_detectada, firma_ajena_extraida = extraer_y_verificar_marca_dct_dwt(ruta_original)
    hash_copia_corto = datos_blindaje["hash_sha256"][:18]

    mayor_similitud_catalogo = 0.0
    mejor_similitud_phash = 0.0
    mejor_similitud_clip = 0.0
    mejor_criterio = (-1.0, -1.0)
    coincidencias_internas_otros: list[tuple[Obra, dict]] = []

    for h_existente in bd.query(HuellaObra).all():
        obra_cat = h_existente.obra
        comp = comparar_similitud_obras(
            phash_original=h_existente.hash_phash,
            embedding_original_json=h_existente.embedding_clip_json,
            ruta_imagen_candidata=ruta_original,
            phash_candidata=phash,
            embedding_candidata=vector_clip,
            marca_detectada_candidata=marca_ajena_detectada,
            hash_copia_candidata=hash_copia_corto,
            firma_detectada_candidata=firma_ajena_extraida,
            codigo_obra_original=obra_cat.codigo_obra if obra_cat else None,
            phash_candidata_multivista=hashes_mv,
        )
        criterio = (
            comp["porcentaje_similitud"],
            round(comp["similitud_visual_phash"] * 0.55 + comp["similitud_semantica_clip"] * 0.45, 2),
        )
        if criterio > mejor_criterio:
            mejor_criterio = criterio
            mayor_similitud_catalogo = comp["porcentaje_similitud"]
            mejor_similitud_phash = comp["similitud_visual_phash"]
            mejor_similitud_clip = comp["similitud_semantica_clip"]

        if (
            obra_cat
            and obra_cat.autor_id != usuario_actual.id
            and obra_cat.estado != "Rechazada"
            and comp["porcentaje_similitud"] >= UMBRAL_SIMILITUD_INTERNA
        ):
            es_inspiracion_declarada_de_esta = obra_ref is not None and obra_ref.id == obra_cat.id
            if not es_inspiracion_declarada_de_esta or comp["marca_invisible_identificada"]:
                coincidencias_internas_otros.append((obra_cat, comp))

    resultado_ml = predecir_obra_sospechosa_ml(
        ruta_imagen=ruta_original,
        titulo=titulo_limpio,
        similitud_maxima=mayor_similitud_catalogo,
        declarada_inspirada=obra_ref is not None,
        similitud_phash=mejor_similitud_phash,
        similitud_clip=mejor_similitud_clip,
        marca_ajena_detectada=marca_ajena_detectada,
    )
    es_sospechosa = resultado_ml["es_sospechosa"]
    motivo_sospecha = resultado_ml["motivo_sospecha"]

    nueva_obra = Obra(
        codigo_obra=codigo_obra,
        titulo=titulo_limpio,
        descripcion=descripcion or "",
        nombre_archivo=nombre_archivo_limpio,
        formato=formato_norm,
        tamano_mb=tamano_mb,
        ruta_original=ruta_original,
        ruta_protegida=ruta_protegida,
        nivel_proteccion=nivel_proteccion,
        proteccion_ia_activa=datos_blindaje["proteccion_ia_activa"],
        marca_invisible_activa=datos_blindaje["marca_invisible_activa"],
        estado="En revisión" if es_sospechosa else "Protegida",
        obra_inspirada_id=obra_ref.id if obra_ref else None,
        es_sospechosa=es_sospechosa,
        motivo_sospecha=motivo_sospecha if es_sospechosa else None,
        estado_moderacion="Pendiente" if es_sospechosa else "Aprobada",
        autor_id=usuario_actual.id
    )
    bd.add(nueva_obra)
    bd.flush()

    nueva_huella = HuellaObra(
        obra_id=nueva_obra.id,
        hash_sha256=datos_blindaje["hash_sha256"],
        hash_phash=phash,
        hash_dhash=dhash,
        firma_dct_dwt=datos_blindaje["firma_dct_dwt"],
        embedding_clip_json=json.dumps(vector_clip)
    )
    bd.add(nueva_huella)

    datos_bc = registrar_obra_en_blockchain(
        codigo_obra=codigo_obra,
        hash_sha256=datos_blindaje["hash_sha256"],
        nombre_autor=usuario_actual.nombre_apellido
    )

    registro_bc = RegistroBlockchain(
        codigo_certificado=codigo_certificado,
        obra_id=nueva_obra.id,
        hash_sha256_registrado=datos_blindaje["hash_sha256"],
        hash_transaccion=datos_bc["hash_transaccion"],
        direccion_contrato=datos_bc["direccion_contrato"],
        numero_bloque=datos_bc["numero_bloque"],
        red_blockchain=datos_bc["red_blockchain"]
    )
    bd.add(registro_bc)

    # Notificación a moderadores si la IA clasifica como sospechosa
    if es_sospechosa:
        moderadores = bd.query(Usuario).filter(
            Usuario.rol.in_(["moderador", "dueno"]),
            Usuario.activo == True
        ).all()
        for mod in moderadores:
            if mod.rol == "dueno" or obtener_permisos_moderador(mod).get("puede_revisar_sospechosas", True):
                bd.add(Notificacion(
                    usuario_destino_id=mod.id,
                    rol_destino="moderador",
                    titulo=f"Obra sospechosa detectada: {codigo_obra}",
                    mensaje=motivo_sospecha,
                    tipo="sospechosa",
                    referencia_codigo=codigo_obra
                ))

    # Alertar a los autores originales cuyas obras coinciden en alta similitud dentro de AegisArt
    alertas_internas_creadas = 0
    siguiente_coinc = (bd.query(func.max(Coincidencia.id)).scalar() or 0) + 3
    for obra_orig, comp in coincidencias_internas_otros:
        codigo_caso = f"AEG-2026-{siguiente_coinc:03d}"
        while bd.query(Coincidencia).filter(Coincidencia.codigo_caso == codigo_caso).first():
            siguiente_coinc += 1
            codigo_caso = f"AEG-2026-{siguiente_coinc:03d}"
        siguiente_coinc += 1

        nueva_coinc = Coincidencia(
            codigo_caso=codigo_caso,
            obra_original_id=obra_orig.id,
            plataforma="AegisArt (Catálogo interno)",
            url_detectada=f"aegisart://obra/{codigo_obra}",
            ruta_imagen_copia=ruta_protegida,
            porcentaje_similitud=float(comp["porcentaje_similitud"]),
            similitud_visual_phash=float(comp["similitud_visual_phash"]),
            similitud_semantica_clip=float(comp["similitud_semantica_clip"]),
            diferencias_detectadas=comp["diferencias_detectadas"],
            marca_invisible_identificada=bool(comp["marca_invisible_identificada"]),
            hash_copia_detectada=comp["hash_copia_detectada"],
            estado_artista="Pendiente",
            enviado_a_moderacion=False,
        )
        bd.add(nueva_coinc)
        if obra_orig.estado == "Protegida" or obra_orig.estado == "Monitoreando":
            obra_orig.estado = "Coincidencia encontrada"

        bd.add(Notificacion(
            usuario_destino_id=obra_orig.autor_id,
            rol_destino="artista",
            titulo=f"Alta similitud en AegisArt ({comp['porcentaje_similitud']}%): '{obra_orig.titulo}'",
            mensaje=f"La nueva obra '{titulo_limpio}' ({codigo_obra}) presenta {comp['porcentaje_similitud']}% de similitud con tu obra.",
            tipo="similitud_interna",
            referencia_codigo=codigo_caso,
        ))
        alertas_internas_creadas += 1

    # Notificación por correo al autor original cuando otro artista declara inspiración en su obra
    correo_inspiracion_enviado = False
    if obra_ref and obra_ref.autor and obra_ref.autor_id != usuario_actual.id:
        reg_correo = enviar_correo_inspiracion(
            bd=bd,
            destinatario=obra_ref.autor,
            obra_origen=obra_ref,
            obra_derivada=nueva_obra,
            autor_derivada=usuario_actual,
        )
        correo_inspiracion_enviado = reg_correo is not None

    bd.commit()
    bd.refresh(nueva_obra)

    return {
        "mensaje": "Obra protegida y registrada exitosamente en la blockchain.",
        "pasos_completados": [
            "Archivo verificado",
            "Huella digital generada",
            "Marca invisible integrada",
            "Registro de autoría",
            "Monitoreo preparado"
        ],
        "evaluacion_ia": resultado_ml,
        "almacenamiento_nube": info_r2,
        "alertas_similitud_interna_generadas": alertas_internas_creadas,
        "correo_inspiracion_enviado": correo_inspiracion_enviado,
        "obra": {
            "id": nueva_obra.id,
            "codigo_obra": nueva_obra.codigo_obra,
            "titulo": nueva_obra.titulo,
            "estado": nueva_obra.estado,
            "fecha_registro": formatear_fecha_es(nueva_obra.fecha_registro, "largo"),
            "proteccion_ia": "Activada" if nueva_obra.proteccion_ia_activa else "No aplicada",
            "marca_invisible": "Integrada",
            "hash_corto": datos_blindaje["hash_sha256"][:18],
            "hash_sha256": datos_blindaje["hash_sha256"],
            "codigo_certificado": codigo_certificado,
            "tx_blockchain": datos_bc["hash_transaccion"],
            "obra_inspirada_en": nueva_obra.obra_inspirada_en.titulo if nueva_obra.obra_inspirada_en else None,
            "es_sospechosa": nueva_obra.es_sospechosa,
            "motivo_sospecha": nueva_obra.motivo_sospecha,
            "evaluacion_ia": resultado_ml,
            "url_imagen": _url_archivo_protegido(nueva_obra)
        }
    }


@enrutador.get("/{obra_id}")
def obtener_detalle_obra(
    obra_id: int,
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    """
    Devuelve el detalle técnico completo de una obra protegida, su certificado Blockchain
    y sus coincidencias detectadas asociadas.
    """
    obra = _obtener_obra_autorizada(obra_id, usuario_actual, bd)

    verificacion_onchain = consultar_obra_en_blockchain(obra.codigo_obra)

    return {
        "id": obra.id,
        "codigo_obra": obra.codigo_obra,
        "titulo": obra.titulo,
        "descripcion": obra.descripcion,
        "autor": obra.autor.nombre_apellido if obra.autor else "Artista AegisArt",
        "estado": obra.estado,
        "es_sospechosa": obra.es_sospechosa,
        "motivo_sospecha": obra.motivo_sospecha,
        "estado_moderacion": obra.estado_moderacion,
        "fecha_registro": formatear_fecha_es(obra.fecha_registro, "largo"),
        "proteccion_contra_ia": "Activada" if obra.proteccion_ia_activa else "Ligera",
        "marca_invisible": "Integrada" if obra.marca_invisible_activa else "No",
        "hash_sha256": obra.huella.hash_sha256 if obra.huella else "",
        "hash_corto": obra.huella.hash_sha256[:18] if obra.huella else "",
        "firma_dct_dwt": obra.huella.firma_dct_dwt if obra.huella else "",
        "obra_inspirada_titulo": obra.obra_inspirada_en.titulo if obra.obra_inspirada_en else None,
        "url_imagen": _url_archivo_protegido(obra),
        "coincidencias_asociadas": [
            {
                "id": c.id,
                "codigo_caso": c.codigo_caso,
                "plataforma": c.plataforma,
                "porcentaje_similitud": c.porcentaje_similitud,
                "estado_artista": c.estado_artista,
                "fecha_deteccion": formatear_fecha_es(c.fecha_deteccion, "corto_coma"),
            }
            for c in sorted(obra.coincidencias, key=lambda x: x.porcentaje_similitud, reverse=True)
        ],
        "certificado": {
            "codigo_certificado": obra.registro_blockchain.codigo_certificado if obra.registro_blockchain else "",
            "hash_transaccion": obra.registro_blockchain.hash_transaccion if obra.registro_blockchain else "",
            "direccion_contrato": obra.registro_blockchain.direccion_contrato if obra.registro_blockchain else "",
            "numero_bloque": obra.registro_blockchain.numero_bloque if obra.registro_blockchain else 1,
            "verificado_en_nodo_hardhat": verificacion_onchain is not None
        }
    }


@enrutador.get("/{obra_id}/descargar-protegida")
def descargar_imagen_protegida(
    obra_id: int,
    usuario_actual: Usuario = Depends(obtener_usuario_token_flexible),
    bd: Session = Depends(obtener_bd)
):
    """
    Descarga el archivo de imagen blindado (perturbación adversarial anti-IA + marca invisible DCT/DWT).
    """
    obra = _obtener_obra_autorizada(obra_id, usuario_actual, bd)
    ruta_archivo = obra.ruta_protegida or obra.ruta_original
    if not ruta_archivo or not os.path.exists(ruta_archivo):
        raise HTTPException(status_code=404, detail="El archivo protegido de la obra no se encuentra en almacenamiento.")

    ext = os.path.splitext(ruta_archivo)[1].lower() or ".png"
    media_type = TIPOS_MIME_IMAGEN.get(ext, "application/octet-stream")
    nombre_descarga = f"{obra.codigo_obra}_blindada{ext}"
    return FileResponse(path=ruta_archivo, media_type=media_type, filename=nombre_descarga)


@enrutador.get("/{obra_id}/descargar-reporte-autoria-pdf")
def descargar_reporte_autoria_obra_pdf(
    obra_id: int,
    usuario_actual: Usuario = Depends(obtener_usuario_token_flexible),
    bd: Session = Depends(obtener_bd)
):
    """
    Genera y descarga el Certificado y Reporte de Autoría en PDF de la obra seleccionada.
    """
    obra = _obtener_obra_autorizada(obra_id, usuario_actual, bd)
    coincidencias_ordenadas = sorted(
        obra.coincidencias,
        key=lambda x: x.porcentaje_similitud,
        reverse=True,
    )
    datos_pdf = {
        "codigo_obra": obra.codigo_obra,
        "titulo": obra.titulo,
        "descripcion": obra.descripcion or "",
        "autor": obra.autor.nombre_apellido if obra.autor else "Artista AegisArt",
        "fecha_registro": formatear_fecha_es(obra.fecha_registro, "largo"),
        "estado": obra.estado,
        "obra_inspirada_titulo": obra.obra_inspirada_en.titulo if obra.obra_inspirada_en else None,
        "nivel_proteccion": obra.nivel_proteccion,
        "proteccion_ia_activa": bool(obra.proteccion_ia_activa),
        "marca_invisible_activa": bool(obra.marca_invisible_activa),
        "firma_dct_dwt": obra.huella.firma_dct_dwt if obra.huella else "N/D",
        "formato": obra.formato,
        "tamano_mb": obra.tamano_mb,
        "hash_sha256": obra.huella.hash_sha256 if obra.huella else "",
        "codigo_certificado": obra.registro_blockchain.codigo_certificado if obra.registro_blockchain else "Pendiente",
        "tx_blockchain": obra.registro_blockchain.hash_transaccion if obra.registro_blockchain else "",
        "direccion_contrato": obra.registro_blockchain.direccion_contrato if obra.registro_blockchain else configuracion.DIRECCION_CONTRATO,
        "numero_bloque": obra.registro_blockchain.numero_bloque if obra.registro_blockchain else 1,
        "red_blockchain": obra.registro_blockchain.red_blockchain if obra.registro_blockchain else "Hardhat Local EVM",
        "coincidencias": [
            {
                "codigo_caso": c.codigo_caso,
                "plataforma": c.plataforma,
                "porcentaje_similitud": c.porcentaje_similitud,
                "estado_artista": c.estado_artista,
            }
            for c in coincidencias_ordenadas
        ],
    }
    pdf_bytes = generar_pdf_autoria_obra(datos_pdf)
    nombre_descarga = f"Reporte_Autoria_{obra.codigo_obra}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nombre_descarga}"'},
    )
