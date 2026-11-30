from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from aplicacion.nucleo.base_datos import obtener_bd
from aplicacion.nucleo.seguridad import obtener_usuario_actual, requerir_dueno
from aplicacion.nucleo.utilidades import formatear_fecha_es
from aplicacion.modelos.modelos_bd import PlanSuscripcion, Usuario, PagoHistorial
from aplicacion.esquemas.esquemas_api import PlanSuscripcionSolicitud, CambiarPlanArtistaSolicitud

enrutador = APIRouter(prefix="/api/planes", tags=["Planes de Suscripción y Pagos"])


@enrutador.get("")
def listar_planes(
    buscar: Optional[str] = None,
    estado: Optional[str] = None,
    periodicidad: Optional[str] = None,
    bd: Session = Depends(obtener_bd)
):
    consulta = bd.query(PlanSuscripcion)
    if buscar and buscar.strip():
        termino = f"%{buscar.strip()}%"
        consulta = consulta.filter(
            (PlanSuscripcion.nombre.ilike(termino)) | (PlanSuscripcion.descripcion.ilike(termino))
        )
    if estado and estado not in ("Todos los estados", "Todos"):
        consulta = consulta.filter(PlanSuscripcion.estado == estado)
    if periodicidad and periodicidad not in ("Todas las periodicidades", "Todas"):
        consulta = consulta.filter(PlanSuscripcion.periodicidad == periodicidad)

    planes = consulta.order_by(PlanSuscripcion.precio.asc()).all()
    return [
        {
            "id": p.id,
            "nombre": p.nombre,
            "descripcion": p.descripcion,
            "precio": p.precio,
            "precio_formateado": "Gratuito" if p.precio == 0 else f"S/{p.precio:.2f}",
            "moneda": p.moneda,
            "periodicidad": p.periodicidad,
            "obras_protegidas": p.obras_protegidas,
            "obras_monitoreo": p.obras_monitoreo,
            "frecuencia_monitoreo": p.frecuencia_monitoreo,
            "estado": p.estado
        }
        for p in planes
    ]


@enrutador.get("/mis-pagos")
def listar_mis_pagos(
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    pagos = bd.query(PagoHistorial).filter(
        PagoHistorial.usuario_id == usuario_actual.id
    ).order_by(PagoHistorial.id.desc()).all()

    return [
        {
            "id": pg.id,
            "codigo_comprobante": pg.codigo_comprobante,
            "concepto": pg.concepto,
            "monto": pg.monto,
            "moneda": pg.moneda,
            "metodo_pago": pg.metodo_pago,
            "estado": pg.estado,
            "fecha_pago": formatear_fecha_es(pg.fecha_pago, "corto_coma"),
        }
        for pg in pagos
    ]


@enrutador.put("/mi-suscripcion")
def cambiar_plan_artista(
    datos: CambiarPlanArtistaSolicitud,
    usuario_actual: Usuario = Depends(obtener_usuario_actual),
    bd: Session = Depends(obtener_bd)
):
    plan = bd.query(PlanSuscripcion).filter(PlanSuscripcion.id == datos.plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="El plan seleccionado no existe.")
    if plan.estado != "Activo":
        raise HTTPException(status_code=400, detail="El plan seleccionado no está disponible actualmente.")

    usuario_actual.plan_id = plan.id
    codigo_comp = f"COMP-{usuario_actual.id}-{int(datetime.utcnow().timestamp())}"
    bd.add(PagoHistorial(
        usuario_id=usuario_actual.id,
        codigo_comprobante=codigo_comp,
        concepto=f"Suscripción Plan {plan.nombre} ({plan.periodicidad})",
        monto=float(plan.precio),
        moneda=plan.moneda,
        metodo_pago=usuario_actual.metodo_pago_resumen or "Visa terminada en 4821",
        estado="Pagado" if plan.precio > 0 else "Activado",
    ))
    bd.commit()
    return {
        "mensaje": f"Tu suscripción se actualizó al plan '{plan.nombre}'.",
        "nombre_plan": plan.nombre,
        "codigo_comprobante": codigo_comp,
    }


@enrutador.get("/{plan_id}")
def obtener_plan(plan_id: int, bd: Session = Depends(obtener_bd)):
    plan = bd.query(PlanSuscripcion).filter(PlanSuscripcion.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan no encontrado.")
    return {
        "id": plan.id,
        "nombre": plan.nombre,
        "descripcion": plan.descripcion,
        "precio": plan.precio,
        "moneda": plan.moneda,
        "periodicidad": plan.periodicidad,
        "obras_protegidas": plan.obras_protegidas,
        "obras_monitoreo": plan.obras_monitoreo,
        "frecuencia_monitoreo": plan.frecuencia_monitoreo,
        "estado": plan.estado
    }


@enrutador.post("")
def crear_nuevo_plan(
    datos: PlanSuscripcionSolicitud,
    usuario_actual: Usuario = Depends(requerir_dueno),
    bd: Session = Depends(obtener_bd)
):
    if bd.query(PlanSuscripcion).filter(PlanSuscripcion.nombre.ilike(datos.nombre.strip())).first():
        raise HTTPException(status_code=400, detail="Ya existe un plan con ese nombre.")

    nuevo = PlanSuscripcion(
        nombre=datos.nombre.strip(),
        descripcion=datos.descripcion.strip(),
        precio=round(datos.precio, 2),
        moneda=datos.moneda,
        periodicidad=datos.periodicidad,
        obras_protegidas=datos.obras_protegidas,
        obras_monitoreo=datos.obras_monitoreo,
        frecuencia_monitoreo=datos.frecuencia_monitoreo,
        estado=datos.estado
    )
    bd.add(nuevo)
    bd.commit()
    bd.refresh(nuevo)

    return {
        "mensaje": f"El plan {nuevo.nombre} se ha creado correctamente.",
        "plan": {
            "id": nuevo.id,
            "nombre": nuevo.nombre,
            "descripcion": nuevo.descripcion,
            "precio": nuevo.precio,
            "moneda": nuevo.moneda,
            "periodicidad": nuevo.periodicidad,
            "obras_protegidas": nuevo.obras_protegidas,
            "obras_monitoreo": nuevo.obras_monitoreo,
            "frecuencia_monitoreo": nuevo.frecuencia_monitoreo,
            "estado": nuevo.estado
        }
    }


@enrutador.put("/{plan_id}")
def actualizar_plan_existente(
    plan_id: int,
    datos: PlanSuscripcionSolicitud,
    usuario_actual: Usuario = Depends(requerir_dueno),
    bd: Session = Depends(obtener_bd)
):
    plan = bd.query(PlanSuscripcion).filter(PlanSuscripcion.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="El plan que intentas actualizar no existe.")

    colision = bd.query(PlanSuscripcion).filter(
        PlanSuscripcion.nombre.ilike(datos.nombre.strip()),
        PlanSuscripcion.id != plan_id
    ).first()
    if colision:
        raise HTTPException(status_code=400, detail="Ya existe otro plan con ese mismo nombre.")

    plan.nombre = datos.nombre.strip()
    plan.descripcion = datos.descripcion.strip()
    plan.precio = round(datos.precio, 2)
    plan.moneda = datos.moneda
    plan.periodicidad = datos.periodicidad
    plan.obras_protegidas = datos.obras_protegidas
    plan.obras_monitoreo = datos.obras_monitoreo
    plan.frecuencia_monitoreo = datos.frecuencia_monitoreo
    plan.estado = datos.estado

    bd.commit()
    bd.refresh(plan)

    return {
        "mensaje": f"El plan {plan.nombre} se ha actualizado correctamente.",
        "plan": {
            "id": plan.id,
            "nombre": plan.nombre,
            "descripcion": plan.descripcion,
            "precio": plan.precio,
            "moneda": plan.moneda,
            "periodicidad": plan.periodicidad,
            "obras_protegidas": plan.obras_protegidas,
            "obras_monitoreo": plan.obras_monitoreo,
            "frecuencia_monitoreo": plan.frecuencia_monitoreo,
            "estado": plan.estado
        }
    }
