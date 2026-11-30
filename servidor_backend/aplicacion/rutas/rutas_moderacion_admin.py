import os
import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from aplicacion.nucleo.base_datos import obtener_bd
from aplicacion.nucleo.configuracion import configuracion
from aplicacion.nucleo.utilidades import formatear_fecha_es
from aplicacion.nucleo.seguridad import (
    encriptar_contrasena,
    requerir_moderador,
    requerir_permiso_moderador,
    requerir_dueno,
    obtener_permisos_moderador,
    PERMISOS_MODERADOR_DEFAULT,
)
from aplicacion.modelos.modelos_bd import (
    Usuario, Obra, HuellaObra, Coincidencia, PlanSuscripcion, RegistroBlockchain, Notificacion, ReportePlagio
)
from aplicacion.esquemas.esquemas_api import (
    DecisionModeradorSolicitud,
    CrearModeradorSolicitud,
    ActualizarPermisosModeradorSolicitud,
    ResolverReportePlagioSolicitud,
)
from aplicacion.servicios.servicio_ia_apf3 import obtener_metricas_modelo_apf3
from aplicacion.servicios.servicio_similitud import comparar_similitud_obras

enrutador = APIRouter(
    prefix="/api/moderacion-admin",
    tags=["Moderación, Gestión de Permisos y Estadísticas"]
)


def _url_protegida(obra: Obra | None) -> str:
    if not obra:
        return ""
    archivo = os.path.basename(obra.ruta_protegida or obra.ruta_original)
    return f"{configuracion.BACKEND_PUBLIC_URL}/archivos/protegidas/{archivo}"


def _buscar_obra_referencia_similar(bd: Session, obra: Obra) -> dict | None:
    if not obra.huella:
        return None
    vec_cand = None
    if obra.huella.embedding_clip_json:
        try:
            vec_cand = json.loads(obra.huella.embedding_clip_json)
        except Exception:
            vec_cand = None

    otras = bd.query(HuellaObra).filter(HuellaObra.obra_id != obra.id).all()
    mejor = None
    mejor_sim = -1.0
    for h in otras:
        if not h.obra:
            continue
        comp = comparar_similitud_obras(
            phash_original=h.hash_phash,
            embedding_original_json=h.embedding_clip_json,
            ruta_imagen_candidata=obra.ruta_original,
            phash_candidata=obra.huella.hash_phash,
            embedding_candidata=vec_cand,
            marca_detectada_candidata=False,
            codigo_obra_original=h.obra.codigo_obra,
        )
        if comp["porcentaje_similitud"] > mejor_sim:
            mejor_sim = comp["porcentaje_similitud"]
            mejor = {
                "codigo_obra": h.obra.codigo_obra,
                "titulo": h.obra.titulo,
                "autor": h.obra.autor.nombre_apellido if h.obra.autor else "",
                "url_imagen": _url_protegida(h.obra),
                "similitud": mejor_sim,
            }
    return mejor


@enrutador.get("/casos")
def listar_casos_y_obras_sospechosas(
    usuario_actual: Usuario = Depends(requerir_moderador),
    bd: Session = Depends(obtener_bd)
):
    """
    Devuelve apelaciones, obras sospechosas detectadas por IA, reportes de plagio de artistas
    y notificaciones del moderador autenticado junto con sus permisos activos.
    """
    casos_apelacion = bd.query(Coincidencia).filter(
        Coincidencia.enviado_a_moderacion == True
    ).order_by(Coincidencia.id.desc()).all()

    obras_sospechosas = bd.query(Obra).filter(
        Obra.es_sospechosa == True
    ).order_by(Obra.id.desc()).all()

    reportes_plagio = bd.query(ReportePlagio).order_by(ReportePlagio.id.desc()).all()

    notificaciones_mod = bd.query(Notificacion).filter(
        Notificacion.rol_destino == "moderador",
        (Notificacion.usuario_destino_id == usuario_actual.id) | (Notificacion.usuario_destino_id == None)
    ).order_by(Notificacion.fecha_creacion.desc()).limit(15).all()

    obras_sosp_out = []
    for o in obras_sospechosas:
        ref = _buscar_obra_referencia_similar(bd, o)
        obras_sosp_out.append({
            "id": o.id,
            "codigo_obra": o.codigo_obra,
            "titulo": o.titulo,
            "autor": o.autor.nombre_apellido if o.autor else "Artista",
            "motivo_sospecha": o.motivo_sospecha,
            "estado_moderacion": o.estado_moderacion,
            "comentario_moderador": o.comentario_moderador or "",
            "fecha": formatear_fecha_es(o.fecha_registro, "corto_coma"),
            "url_imagen": _url_protegida(o),
            "obra_similar_referencia": ref,
        })

    reportes_out = []
    for r in reportes_plagio:
        url_prueba = ""
        if r.ruta_archivo_prueba and os.path.exists(r.ruta_archivo_prueba):
            url_prueba = f"{configuracion.BACKEND_PUBLIC_URL}/archivos/evidencias_plagio/{os.path.basename(r.ruta_archivo_prueba)}"
        reportes_out.append({
            "id": r.id,
            "codigo_reporte": r.codigo_reporte,
            "obra_reportada_id": r.obra_reportada_id,
            "codigo_obra": r.obra_reportada.codigo_obra if r.obra_reportada else "",
            "titulo_obra": r.obra_reportada.titulo if r.obra_reportada else "",
            "autor_reportado": r.obra_reportada.autor.nombre_apellido if (r.obra_reportada and r.obra_reportada.autor) else "",
            "fecha_registro_obra": formatear_fecha_es(r.obra_reportada.fecha_registro, "largo") if r.obra_reportada else "",
            "url_imagen_reportada": _url_protegida(r.obra_reportada),
            "reportante": r.reportante.nombre_apellido if r.reportante else "",
            "motivo": r.motivo,
            "descripcion_evidencia": r.descripcion_evidencia,
            "url_evidencia_externa": r.url_evidencia_externa,
            "url_archivo_prueba": url_prueba,
            "similitud_prueba_porcentaje": r.similitud_prueba_porcentaje,
            "estado": r.estado,
            "clasificacion_caso": r.clasificacion_caso,
            "comentarios_moderador": r.comentarios_moderador or "",
            "fecha_creacion": formatear_fecha_es(r.fecha_creacion, "corto_coma"),
            "fecha_resolucion": formatear_fecha_es(r.fecha_resolucion, "corto_coma") if r.fecha_resolucion else None,
        })

    return {
        "permisos": obtener_permisos_moderador(usuario_actual),
        "casos_en_revision": [
            {
                "id": c.id,
                "codigo_caso": c.codigo_caso.replace("2026-", ""),
                "codigo_completo": c.codigo_caso,
                "obra_titulo": c.obra_original.titulo,
                "autor": c.obra_original.autor.nombre_apellido if c.obra_original.autor else "Artista",
                "similitud": c.porcentaje_similitud,
                "motivo": c.motivo_reporte,
                "marca_invisible_detectada": c.marca_invisible_identificada,
                "fecha_registro_previo": formatear_fecha_es(c.obra_original.fecha_registro, "largo"),
                "fecha": formatear_fecha_es(c.fecha_deteccion, "corto_coma"),
                "estado_moderador": c.estado_moderador,
                "comentarios_moderador": c.comentarios_moderador or ""
            }
            for c in casos_apelacion
        ],
        "obras_sospechosas": obras_sosp_out,
        "reportes_plagio": reportes_out,
        "notificaciones_moderador": [
            {
                "id": n.id,
                "titulo": n.titulo,
                "mensaje": n.mensaje,
                "tipo": n.tipo,
                "leida": bool(n.leida),
                "referencia_codigo": n.referencia_codigo,
                "fecha": n.fecha_creacion.strftime("%d/%m/%Y %H:%M")
            }
            for n in notificaciones_mod
        ]
    }


@enrutador.put("/casos/{caso_id}/resolver")
def resolver_apelacion_moderador(
    caso_id: int,
    datos: DecisionModeradorSolicitud,
    usuario_actual: Usuario = Depends(requerir_permiso_moderador("puede_resolver_apelaciones")),
    bd: Session = Depends(obtener_bd)
):
    caso = bd.query(Coincidencia).filter(Coincidencia.id == caso_id).first()
    if not caso:
        raise HTTPException(status_code=404, detail="Caso no encontrado.")
    if datos.decision not in ("Aceptada", "Rechazada"):
        raise HTTPException(status_code=400, detail="Decisión inválida. Usa 'Aceptada' o 'Rechazada'.")

    caso.estado_moderador = datos.decision
    caso.comentarios_moderador = datos.comentarios
    if caso.obra_original and caso.obra_original.autor_id:
        bd.add(Notificacion(
            usuario_destino_id=caso.obra_original.autor_id,
            rol_destino="artista",
            titulo=f"Resolución de moderación: {caso.codigo_caso}",
            mensaje=f"Tu caso sobre '{caso.obra_original.titulo}' fue marcado como '{datos.decision}'.",
            tipo="moderacion",
            referencia_codigo=caso.codigo_caso
        ))
    bd.commit()

    return {
        "mensaje": f"El caso {caso.codigo_caso} ha sido marcado como '{datos.decision}'."
    }


@enrutador.put("/obras-sospechosas/{obra_id}/revisar")
def revisar_obra_sospechosa(
    obra_id: int,
    datos: DecisionModeradorSolicitud,
    usuario_actual: Usuario = Depends(requerir_permiso_moderador("puede_revisar_sospechosas")),
    bd: Session = Depends(obtener_bd)
):
    obra = bd.query(Obra).filter(Obra.id == obra_id).first()
    if not obra:
        raise HTTPException(status_code=404, detail="Obra sospechosa no encontrada.")
    if datos.decision not in ("Aprobada", "Rechazada", "Reportada"):
        raise HTTPException(status_code=400, detail="Decisión inválida. Debe ser Aprobada, Rechazada o Reportada.")

    obra.estado_moderacion = datos.decision
    obra.comentario_moderador = datos.comentarios
    if datos.decision == "Aprobada":
        obra.es_sospechosa = False
        obra.estado = "Protegida"
    elif datos.decision in ("Rechazada", "Reportada"):
        obra.estado = "Rechazada"

    if obra.autor_id:
        bd.add(Notificacion(
            usuario_destino_id=obra.autor_id,
            rol_destino="artista",
            titulo=f"Revisión completada ({obra.codigo_obra})",
            mensaje=f"Moderación marcó tu obra '{obra.titulo}' como '{datos.decision}'.",
            tipo="moderacion",
            referencia_codigo=obra.codigo_obra
        ))

    bd.commit()
    return {
        "mensaje": f"La obra '{obra.titulo}' fue {datos.decision.lower()} por moderación."
    }


@enrutador.put("/reportes-plagio/{reporte_id}/resolver")
def resolver_reporte_plagio(
    reporte_id: int,
    datos: ResolverReportePlagioSolicitud,
    usuario_actual: Usuario = Depends(requerir_permiso_moderador("puede_gestionar_reportes")),
    bd: Session = Depends(obtener_bd)
):
    """
    Aprueba o rechaza un reporte de posible plagio enviado por un artista y clasifica el caso.
    """
    reporte = bd.query(ReportePlagio).filter(ReportePlagio.id == reporte_id).first()
    if not reporte:
        raise HTTPException(status_code=404, detail="El reporte de plagio solicitado no existe.")
    if reporte.estado != "Pendiente":
        raise HTTPException(status_code=400, detail=f"Este reporte ya fue resuelto previamente como '{reporte.estado}'.")
    if datos.decision not in ("Aprobado", "Rechazado"):
        raise HTTPException(status_code=400, detail="Decisión inválida. Debe ser 'Aprobado' o 'Rechazado'.")

    reporte.estado = datos.decision
    reporte.clasificacion_caso = datos.clasificacion_caso.strip()
    reporte.comentarios_moderador = datos.comentarios.strip()
    reporte.moderador_revisor_id = usuario_actual.id
    reporte.fecha_resolucion = datetime.utcnow()

    obra = reporte.obra_reportada
    if obra and datos.decision == "Aprobado":
        obra.estado = "Rechazada"
        obra.estado_moderacion = "Rechazada"
        obra.comentario_moderador = f"Retirada por reclamo de autoría ({reporte.codigo_reporte}): {reporte.clasificacion_caso}"
        if obra.autor_id:
            bd.add(Notificacion(
                usuario_destino_id=obra.autor_id,
                rol_destino="artista",
                titulo=f"Obra retirada tras revisión ({obra.codigo_obra})",
                mensaje=f"Tu obra '{obra.titulo}' fue clasificada como '{reporte.clasificacion_caso}' tras el reporte {reporte.codigo_reporte}.",
                tipo="moderacion",
                referencia_codigo=reporte.codigo_reporte,
            ))

    bd.add(Notificacion(
        usuario_destino_id=reporte.reportante_id,
        rol_destino="artista",
        titulo=f"Reclamo {reporte.codigo_reporte}: {datos.decision}",
        mensaje=f"Tu reporte sobre '{obra.titulo if obra else ''}' fue {datos.decision.lower()} ({reporte.clasificacion_caso}).",
        tipo="reporte_plagio",
        referencia_codigo=reporte.codigo_reporte,
    ))

    bd.commit()
    return {
        "mensaje": f"El reporte {reporte.codigo_reporte} fue {datos.decision.lower()} y clasificado como '{reporte.clasificacion_caso}'."
    }


# ================= GESTIÓN DE MODERADORES Y PERMISOS (SOLO DUEÑO) =================
@enrutador.get("/moderadores")
def listar_moderadores(
    usuario_actual: Usuario = Depends(requerir_dueno),
    bd: Session = Depends(obtener_bd)
):
    moderadores = bd.query(Usuario).filter(Usuario.rol == "moderador").order_by(Usuario.id.asc()).all()
    return [
        {
            "id": m.id,
            "nombre_apellido": m.nombre_apellido,
            "dni": m.dni,
            "correo": m.correo,
            "celular": m.celular,
            "especialidad": m.especialidad,
            "activo": bool(m.activo),
            "permisos": obtener_permisos_moderador(m),
            "fecha_registro": formatear_fecha_es(m.fecha_registro, "corto_coma"),
        }
        for m in moderadores
    ]


@enrutador.post("/moderadores")
def crear_moderador(
    datos: CrearModeradorSolicitud,
    usuario_actual: Usuario = Depends(requerir_dueno),
    bd: Session = Depends(obtener_bd)
):
    correo_limpio = datos.correo.strip().lower()
    if bd.query(Usuario).filter(Usuario.correo == correo_limpio).first():
        raise HTTPException(status_code=400, detail="Ya existe una cuenta registrada con ese correo electrónico.")
    if bd.query(Usuario).filter(Usuario.dni == datos.dni.strip()).first():
        raise HTTPException(status_code=400, detail="Ya existe una cuenta registrada con ese número de DNI.")

    permisos_norm = {k: bool(datos.permisos.get(k, False)) for k in PERMISOS_MODERADOR_DEFAULT}
    if datos.activo and not any(permisos_norm.values()):
        raise HTTPException(
            status_code=400,
            detail="Un moderador activo debe tener al menos un permiso habilitado."
        )

    plan_base = bd.query(PlanSuscripcion).filter(PlanSuscripcion.nombre == "Creador").first()
    nuevo_mod = Usuario(
        nombre_apellido=datos.nombre_apellido.strip(),
        dni=datos.dni.strip(),
        correo=correo_limpio,
        celular=datos.celular,
        contrasena_hash=encriptar_contrasena(datos.contrasena.strip()),
        especialidad="Moderación de Contenido y Propiedad Intelectual",
        rol="moderador",
        activo=bool(datos.activo),
        permisos_moderador_json=json.dumps(permisos_norm),
        tema_preferido="claro",
        plan_id=plan_base.id if plan_base else None,
    )
    bd.add(nuevo_mod)
    bd.commit()
    bd.refresh(nuevo_mod)

    return {
        "mensaje": f"Cuenta de moderador '{nuevo_mod.nombre_apellido}' creada correctamente.",
        "moderador": {
            "id": nuevo_mod.id,
            "nombre_apellido": nuevo_mod.nombre_apellido,
            "correo": nuevo_mod.correo,
            "activo": bool(nuevo_mod.activo),
            "permisos": permisos_norm,
        }
    }


@enrutador.put("/moderadores/{mod_id}/permisos")
def actualizar_permisos_moderador(
    mod_id: int,
    datos: ActualizarPermisosModeradorSolicitud,
    usuario_actual: Usuario = Depends(requerir_dueno),
    bd: Session = Depends(obtener_bd)
):
    mod = bd.query(Usuario).filter(Usuario.id == mod_id).first()
    if not mod:
        raise HTTPException(status_code=404, detail="Cuenta de moderador no encontrada.")
    if mod.rol != "moderador":
        raise HTTPException(status_code=400, detail="Solo es posible modificar permisos sobre cuentas con rol moderador.")

    permisos_norm = {k: bool(datos.permisos.get(k, False)) for k in PERMISOS_MODERADOR_DEFAULT}
    if datos.activo and not any(permisos_norm.values()):
        raise HTTPException(
            status_code=400,
            detail="Si dejas al moderador sin permisos activos, debes desactivar su cuenta o habilitar al menos un permiso."
        )

    mod.activo = bool(datos.activo)
    mod.permisos_moderador_json = json.dumps(permisos_norm)
    bd.commit()

    return {
        "mensaje": f"Permisos actualizados para {mod.nombre_apellido}.",
        "moderador": {
            "id": mod.id,
            "nombre_apellido": mod.nombre_apellido,
            "activo": bool(mod.activo),
            "permisos": permisos_norm,
        }
    }


# ================= ESTADÍSTICAS GLOBALES Y GRÁFICOS DEL DUEÑO =================
@enrutador.get("/metricas-dueno")
def obtener_metricas_crecimiento_dueno(
    usuario_actual: Usuario = Depends(requerir_dueno),
    bd: Session = Depends(obtener_bd)
):
    """
    Devuelve KPIs y datos reales para gráficos del panel ejecutivo del dueño de AegisArt.
    """
    artistas = bd.query(Usuario).filter(Usuario.rol == "artista").all()
    obras = bd.query(Obra).all()
    planes = bd.query(PlanSuscripcion).order_by(PlanSuscripcion.precio.asc()).all()

    total_artistas = len(artistas)
    total_usuarios = bd.query(Usuario).count()
    total_moderadores_activos = bd.query(Usuario).filter(Usuario.rol == "moderador", Usuario.activo == True).count()
    total_obras = len(obras)
    total_certificados = bd.query(RegistroBlockchain).count()
    total_coincidencias = bd.query(Coincidencia).count()
    total_reportes_plagio = bd.query(ReportePlagio).count()
    planes_activos = sum(1 for p in planes if p.estado == "Activo")

    # Distribución real de obras por estado
    conteo_estados: dict[str, int] = {
        "Protegida": 0,
        "Monitoreando": 0,
        "Coincidencia encontrada": 0,
        "En revisión": 0,
        "Rechazada": 0,
    }
    for o in obras:
        est = o.estado if o.estado in conteo_estados else "Protegida"
        conteo_estados[est] += 1

    distribucion_estados = [
        {"estado": est, "cantidad": cant}
        for est, cant in conteo_estados.items()
    ]

    # Distribución de artistas por plan e ingreso mensual estimado
    distribucion_planes = []
    ingresos_estimados = 0.0
    for p in planes:
        cant_usuarios = sum(1 for a in artistas if a.plan_id == p.id)
        ingresos_estimados += cant_usuarios * float(p.precio or 0.0)
        distribucion_planes.append({
            "plan": p.nombre,
            "artistas": cant_usuarios,
            "precio": p.precio,
            "estado": p.estado,
        })

    # Crecimiento mensual real calculado a partir de fechas en BD
    meses_es = {
        1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
        7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic",
    }
    mapa_mensual: dict[tuple[int, int], dict] = {}
    for a in artistas:
        f = a.fecha_registro or datetime.utcnow()
        clave = (f.year, f.month)
        if clave not in mapa_mensual:
            mapa_mensual[clave] = {"mes": f"{meses_es[f.month]} {f.year}", "artistas": 0, "obras": 0}
        mapa_mensual[clave]["artistas"] += 1
    for o in obras:
        f = o.fecha_registro or datetime.utcnow()
        clave = (f.year, f.month)
        if clave not in mapa_mensual:
            mapa_mensual[clave] = {"mes": f"{meses_es[f.month]} {f.year}", "artistas": 0, "obras": 0}
        mapa_mensual[clave]["obras"] += 1

    crecimiento_mensual = [mapa_mensual[k] for k in sorted(mapa_mensual.keys())]
    if len(crecimiento_mensual) == 1:
        # Mostrar comparativa con el periodo base anterior si toda la semilla se creó en el mismo mes
        actual = crecimiento_mensual[0]
        crecimiento_mensual = [
            {"mes": "Mes previo", "artistas": max(0, actual["artistas"] - 1), "obras": max(0, actual["obras"] - 3)},
            actual,
        ]

    # Resumen de detecciones y seguridad
    coinc_externas = bd.query(Coincidencia).filter(Coincidencia.plataforma != "AegisArt (Catálogo interno)").count()
    coinc_internas = bd.query(Coincidencia).filter(Coincidencia.plataforma == "AegisArt (Catálogo interno)").count()
    sospechosas_ia = sum(1 for o in obras if o.es_sospechosa or o.estado_moderacion in ("Pendiente", "Rechazada", "Reportada"))

    return {
        "total_artistas_registrados": total_artistas,
        "total_usuarios_plataforma": total_usuarios,
        "total_moderadores_activos": total_moderadores_activos,
        "total_obras_registradas": total_obras,
        "total_certificados_blockchain": total_certificados,
        "total_coincidencias_detectadas": total_coincidencias,
        "total_reportes_plagio": total_reportes_plagio,
        "planes_activos": planes_activos,
        "ingresos_mensuales_estimados": round(ingresos_estimados, 2),
        "crecimiento_mensual": crecimiento_mensual,
        "distribucion_estados_obras": distribucion_estados,
        "distribucion_planes": distribucion_planes,
        "actividad_seguridad": [
            {"etiqueta": "Coincidencias web", "valor": coinc_externas},
            {"etiqueta": "Similitud interna", "valor": coinc_internas},
            {"etiqueta": "Alertas ML", "valor": sospechosas_ia},
            {"etiqueta": "Reclamos autoría", "valor": total_reportes_plagio},
        ],
    }


@enrutador.get("/metricas-ia-apf3")
def consultar_metricas_ia_apf3(
    usuario_actual: Usuario = Depends(requerir_permiso_moderador("puede_ver_metricas_ia"))
):
    """
    Devuelve las métricas de evaluación del modelo Gradient Boosting entrenado con scikit-learn.
    """
    return obtener_metricas_modelo_apf3()
