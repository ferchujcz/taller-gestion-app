from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import SessionLocal
from backend import models, schemas
import datetime
from backend.models import OrdenTrabajo, DetalleOrden, Vehiculo, Tarea, Empleado, EvidenciaOrden, PedidoRepuesto, ChecklistOrdenItem
from backend.schemas import (
    TareaCreate, TareaUpdateEstado, EvidenciaCreate,
    PedidoRepuestoCreate, PedidoRepuestoUpdateEstado,
    ChecklistItemCreate, ChecklistItemToggle
)
from backend.dependencies import obtener_taller_actual, obtener_taller_opcional

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# 1. Crear un nuevo turno/orden de trabajo
@router.post("/ordenes/")
def crear_orden(orden: schemas.OrdenTrabajoCreate, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    nueva_orden = models.OrdenTrabajo(
        taller_id=taller_actual,
        vehiculo_id=orden.vehiculo_id,
        descripcion_falla=orden.descripcion_falla,
        nivel_combustible=orden.nivel_combustible,
        detalles_ingreso=orden.detalles_ingreso
    )
    db.add(nueva_orden)
    db.commit()
    db.refresh(nueva_orden)
    return nueva_orden

# 2. Actualizar estado, mover de Box o Marcar como Terminado (TODO UNIFICADO)
@router.put("/ordenes/{orden_id}")
def actualizar_orden(orden_id: int, datos: dict, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(models.OrdenTrabajo).filter(models.OrdenTrabajo.id == orden_id)
    if taller_actual and isinstance(taller_actual, int):
        query = query.filter(models.OrdenTrabajo.taller_id == taller_actual)
    orden = query.first()
    if not orden:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    
    if 'estado' in datos:
        orden.estado = datos['estado']
    if orden.estado == 'Terminado' and not orden.fecha_terminado:
        orden.fecha_terminado = datetime.datetime.utcnow()
    if 'ubicacion' in datos:
        orden.ubicacion = datos['ubicacion']
        
    db.commit()
    db.refresh(orden)
    return orden

# 3. EL ENDPOINT DEL CÓDIGO QR (Lo usa el celular del mecánico)
@router.get("/ordenes/qr-espera")
def leer_qr_espera(db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(models.OrdenTrabajo).filter(
        models.OrdenTrabajo.estado.in_(["Turno Asignado", "En Espera"])
    )
    if taller_actual and isinstance(taller_actual, int):
        query = query.filter(models.OrdenTrabajo.taller_id == taller_actual)
    ordenes = query.order_by(models.OrdenTrabajo.id.desc()).all()
    resultado = []
    for o in ordenes:
        patente = o.vehiculo.patente if o.vehiculo else "S/D"
        desc = f"{o.vehiculo.marca} {o.vehiculo.modelo}" if o.vehiculo else "Vehículo"
        resultado.append({
            "id": o.id,
            "estado": o.estado,
            "patente": patente,
            "vehiculo_desc": desc,
            "falla": o.descripcion_falla or "-"
        })
    return resultado

@router.get("/ordenes/qr/{nombre_box}")
def leer_qr_box(nombre_box: str, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    from sqlalchemy import func
    query = db.query(models.OrdenTrabajo).filter(
        func.lower(models.OrdenTrabajo.ubicacion) == nombre_box.strip().lower(),
        models.OrdenTrabajo.estado == "En Box"
    )
    if taller_actual and isinstance(taller_actual, int):
        query = query.filter(models.OrdenTrabajo.taller_id == taller_actual)
    orden = query.order_by(models.OrdenTrabajo.id.desc()).first()

    if not orden:
        raise HTTPException(status_code=404, detail=f"El {nombre_box} está vacío o el vehículo no está en estado 'En Box'")
    
    patente = orden.vehiculo.patente if orden.vehiculo else "S/D"
    marca_modelo = f"{orden.vehiculo.marca} {orden.vehiculo.modelo}" if orden.vehiculo else "Vehículo en Box"
    dueño = orden.vehiculo.dueño.nombre if orden.vehiculo and orden.vehiculo.dueño else "Cliente General"

    return {
        "id_orden": orden.id,
        "falla": orden.descripcion_falla,
        "vehiculo": marca_modelo,
        "patente": patente,
        "dueño": dueño
    }

# 4. Obtener TODAS las órdenes para el tablero visual y cálculos de métricas
@router.get("/ordenes/")
def obtener_ordenes(db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    ordenes = db.query(models.OrdenTrabajo).filter(models.OrdenTrabajo.taller_id == taller_actual).all()
    
    resultado = []
    for orden in ordenes:
        patente = orden.vehiculo.patente if orden.vehiculo else "S/D"
        desc = f"{orden.vehiculo.marca} {orden.vehiculo.modelo}" if orden.vehiculo else "S/D"
        dueño = orden.vehiculo.dueño.nombre if orden.vehiculo and orden.vehiculo.dueño else "S/D"
        resultado.append({
            "id": orden.id,
            "estado": orden.estado,
            "ubicacion": orden.ubicacion or "Sin asignar",
            "falla": orden.descripcion_falla,
            "patente": patente,
            "vehiculo_id": orden.vehiculo_id, 
            "vehiculo_desc": desc,
            "dueño": dueño,
            "fecha_ingreso": orden.fecha_ingreso,
            "fecha_terminado": orden.fecha_terminado
        })
    return resultado


# =====================================================================
# RUTAS DE LOS REPUESTOS Y MANO DE OBRA (Presupuesto)
# =====================================================================

@router.post("/ordenes/{orden_id}/detalles")
def agregar_detalle(orden_id: int, datos: dict, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    orden = db.query(models.OrdenTrabajo).filter(models.OrdenTrabajo.id == orden_id).first()
    if not orden:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    taller_id_final = taller_actual if isinstance(taller_actual, int) else orden.taller_id
    nuevo_detalle = models.DetalleOrden(
        taller_id=taller_id_final,
        orden_id=orden_id,
        descripcion=datos['descripcion'],
        cantidad=datos['cantidad'],
        precio_unitario=datos.get('precio_unitario', 0)
    )
    db.add(nuevo_detalle)
    db.commit()
    db.refresh(nuevo_detalle)
    return nuevo_detalle

@router.get("/ordenes/{orden_id}/detalles")
def obtener_detalles(orden_id: int, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(models.DetalleOrden).filter(models.DetalleOrden.orden_id == orden_id)
    if taller_actual and isinstance(taller_actual, int):
        query = query.filter(models.DetalleOrden.taller_id == taller_actual)
    return query.all()

@router.put("/ordenes/detalles/{detalle_id}")
def actualizar_precio_detalle(detalle_id: int, datos: dict, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    detalle = db.query(models.DetalleOrden).filter(models.DetalleOrden.id == detalle_id, models.DetalleOrden.taller_id == taller_actual).first()
    if detalle:
        if 'precio_unitario' in datos:
            detalle.precio_unitario = datos['precio_unitario']
        db.commit()
    return detalle

@router.delete("/ordenes/detalles/{detalle_id}")
def borrar_detalle(detalle_id: int, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    detalle = db.query(models.DetalleOrden).filter(models.DetalleOrden.id == detalle_id, models.DetalleOrden.taller_id == taller_actual).first()
    if detalle:
        db.delete(detalle)
        db.commit()
    return {"mensaje": "Detalle eliminado correctamente"}

# ==========================================
# CAJA Y CUENTAS CORRIENTES (COBRO SEGURO)
# ==========================================
@router.post("/ordenes/{orden_id}/cobrar")
def cobrar_orden_seguro(orden_id: int, datos: dict, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    orden = db.query(models.OrdenTrabajo).filter(models.OrdenTrabajo.id == orden_id, models.OrdenTrabajo.taller_id == taller_actual).first()
    if not orden:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    
    monto = float(datos.get('monto', 0))
    metodo = datos.get('metodo_pago', 'Efectivo')

    orden.estado = 'Entregado'
    orden.ubicacion = 'Entregado'

    if metodo == 'Fiado':
        if orden.vehiculo and orden.vehiculo.dueño:
            orden.vehiculo.dueño.saldo_deuda = (orden.vehiculo.dueño.saldo_deuda or 0.0) + monto
            orden.vehiculo.dueño.saldo_deudor = orden.vehiculo.dueño.saldo_deuda
    else:
        patente = orden.vehiculo.patente if orden.vehiculo else ""
        nuevo_mov = models.MovimientoCaja(
            taller_id=taller_actual,
            tipo='INGRESO',
            metodo_pago=metodo,
            monto=monto,
            motivo=f"Cobro Orden #{orden.id} - {patente}".strip(" -"),
            orden_id=orden.id
        )
        db.add(nuevo_mov)
    
    db.commit()
    return {"mensaje": "Cobro exitoso y registrado."}

# ==========================================
# TABLERO DE TAREAS
# ==========================================
@router.post("/tareas/", tags=["Tablero Tareas"])
def crear_tarea(datos: TareaCreate, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    nueva_tarea = Tarea(
        taller_id=taller_actual,
        orden_id=datos.orden_id,
        empleado_id=datos.empleado_id,
        descripcion=datos.descripcion
    )
    db.add(nueva_tarea)
    db.commit()
    return {"mensaje": "Tarea asignada con éxito"}

@router.get("/tareas/", tags=["Tablero Tareas"])
def obtener_todas_las_tareas(empleado_id: int = None, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(Tarea)
    if taller_actual and isinstance(taller_actual, int):
        query = query.filter(Tarea.taller_id == taller_actual)
    if empleado_id:
        query = query.filter(Tarea.empleado_id == empleado_id)
    tareas = query.all()
    resultado = []
    for t in tareas:
        patente = t.orden.vehiculo.patente if t.orden and t.orden.vehiculo else ""
        marca = t.orden.vehiculo.marca if t.orden and t.orden.vehiculo else ""
        modelo = t.orden.vehiculo.modelo if t.orden and t.orden.vehiculo else ""
        marca_modelo = f"{marca} {modelo}".strip() or "Desconocido"
        vehiculo_full = f"{patente} - {marca_modelo}".strip(" -") if patente else marca_modelo
        cliente = t.orden.vehiculo.dueño.nombre if t.orden and t.orden.vehiculo and t.orden.vehiculo.dueño else "Cliente General"
        falla = t.orden.descripcion_falla if t.orden else ""
        resultado.append({
            "id": t.id,
            "orden_id": t.orden_id,
            "empleado_id": t.empleado_id,
            "descripcion": t.descripcion,
            "estado": t.estado,
            "mecanico": t.empleado.nombre if t.empleado else "Sin Asignar",
            "vehiculo": vehiculo_full,
            "vehiculo_marca_modelo": marca_modelo,
            "patente": patente,
            "cliente": cliente,
            "falla": falla,
            "box": t.orden.ubicacion if t.orden else "General",
            "fecha_inicio": t.fecha_inicio.isoformat() if t.fecha_inicio else None,
            "fecha_fin": t.fecha_fin.isoformat() if t.fecha_fin else None,
            "segundos_trabajados": t.segundos_trabajados or 0,
            "segundos_bloqueados": t.segundos_bloqueados or 0,
            "motivo_bloqueo": t.motivo_bloqueo,
            "ultimo_cambio_estado": t.ultimo_cambio_estado.isoformat() if t.ultimo_cambio_estado else None
        })
    return resultado

@router.put("/tareas/{tarea_id}", tags=["Tablero Tareas"])
def actualizar_estado_tarea(tarea_id: int, datos: TareaUpdateEstado, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(Tarea).filter(Tarea.id == tarea_id)
    if taller_actual and isinstance(taller_actual, int):
        query = query.filter(Tarea.taller_id == taller_actual)
    tarea = query.first()
    if not tarea:
        raise HTTPException(status_code=404, detail="Tarea no encontrada")

    ahora = datetime.datetime.utcnow()
    estado_anterior = tarea.estado
    nuevo_estado = datos.estado

    # Acumular segundos según estado previo
    if tarea.ultimo_cambio_estado:
        delta = int((ahora - tarea.ultimo_cambio_estado).total_seconds())
        if delta > 0:
            if estado_anterior == 'En Proceso':
                tarea.segundos_trabajados = (tarea.segundos_trabajados or 0) + delta
            elif estado_anterior == 'Bloqueada':
                tarea.segundos_bloqueados = (tarea.segundos_bloqueados or 0) + delta

    if nuevo_estado == 'En Proceso':
        if not tarea.fecha_inicio:
            tarea.fecha_inicio = ahora
        tarea.motivo_bloqueo = None
    elif nuevo_estado == 'Bloqueada':
        tarea.motivo_bloqueo = datos.motivo_bloqueo or "Trabajo bloqueado"
    elif nuevo_estado == 'Terminada':
        tarea.fecha_fin = ahora
        tarea.motivo_bloqueo = None
    elif nuevo_estado == 'Pendiente':
        tarea.motivo_bloqueo = None

    tarea.estado = nuevo_estado
    tarea.ultimo_cambio_estado = ahora
    db.commit()

    if nuevo_estado == 'Terminada' and tarea.orden_id:
        tareas_orden = db.query(Tarea).filter(Tarea.orden_id == tarea.orden_id).all()
        if tareas_orden and all(t.estado == 'Terminada' for t in tareas_orden):
            orden = db.query(models.OrdenTrabajo).filter(models.OrdenTrabajo.id == tarea.orden_id).first()
            if orden and orden.estado not in ('Terminado', 'Entregado'):
                orden.estado = 'Terminado'
                orden.ubicacion = 'Playa'
                if not orden.fecha_terminado:
                    orden.fecha_terminado = ahora
                db.commit()
    db.refresh(tarea)
    return {
        "mensaje": f"Tarea marcada como {datos.estado}",
        "estado": tarea.estado,
        "segundos_trabajados": tarea.segundos_trabajados or 0,
        "segundos_bloqueados": tarea.segundos_bloqueados or 0,
        "motivo_bloqueo": tarea.motivo_bloqueo
    }


# ==========================================
# EVIDENCIAS MULTIMEDIA (FOTOS, AUDIOS, NOTAS)
# ==========================================
@router.post("/ordenes/{orden_id}/evidencias", tags=["Evidencias"])
def crear_evidencia(orden_id: int, datos: EvidenciaCreate, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    orden = db.query(OrdenTrabajo).filter(OrdenTrabajo.id == orden_id)
    if taller_actual and isinstance(taller_actual, int):
        orden = orden.filter(OrdenTrabajo.taller_id == taller_actual)
    orden_obj = orden.first()
    if not orden_obj:
        raise HTTPException(status_code=404, detail="Orden no encontrada")

    nueva_evidencia = EvidenciaOrden(
        taller_id=orden_obj.taller_id,
        orden_id=orden_id,
        tarea_id=datos.tarea_id,
        empleado_id=datos.empleado_id,
        tipo=datos.tipo,
        categoria=datos.categoria or "DURANTE",
        contenido=datos.contenido,
        observacion=datos.observacion,
        sugerir_presupuesto=datos.sugerir_presupuesto or False
    )
    db.add(nueva_evidencia)
    db.commit()
    db.refresh(nueva_evidencia)
    return {"mensaje": "Evidencia guardada exitosamente", "id": nueva_evidencia.id}

@router.get("/ordenes/{orden_id}/evidencias", tags=["Evidencias"])
def obtener_evidencias_orden(orden_id: int, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(EvidenciaOrden).filter(EvidenciaOrden.orden_id == orden_id)
    if taller_actual and isinstance(taller_actual, int):
        query = query.filter(EvidenciaOrden.taller_id == taller_actual)
    evidencias = query.order_by(EvidenciaOrden.fecha.desc()).all()
    res = []
    for e in evidencias:
        res.append({
            "id": e.id,
            "tipo": e.tipo,
            "categoria": e.categoria,
            "contenido": e.contenido,
            "observacion": e.observacion,
            "sugerir_presupuesto": e.sugerir_presupuesto,
            "empleado": e.empleado.nombre if e.empleado else "Mecánico",
            "tarea": e.tarea.descripcion if e.tarea else None,
            "fecha": e.fecha.isoformat() if e.fecha else None
        })
    return res


# ==========================================
# PEDIDOS DE REPUESTOS
# ==========================================
@router.post("/ordenes/{orden_id}/pedidos-repuestos", tags=["Repuestos"])
def crear_pedido_repuesto(orden_id: int, datos: PedidoRepuestoCreate, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    orden = db.query(OrdenTrabajo).filter(OrdenTrabajo.id == orden_id)
    if taller_actual and isinstance(taller_actual, int):
        orden = orden.filter(OrdenTrabajo.taller_id == taller_actual)
    orden_obj = orden.first()
    if not orden_obj:
        raise HTTPException(status_code=404, detail="Orden no encontrada")

    nuevo_pedido = PedidoRepuesto(
        taller_id=orden_obj.taller_id,
        orden_id=orden_id,
        tarea_id=datos.tarea_id,
        empleado_id=datos.empleado_id,
        repuesto_nombre=datos.repuesto_nombre,
        cantidad=datos.cantidad or 1,
        notas=datos.notas,
        estado="Pendiente"
    )
    db.add(nuevo_pedido)
    db.commit()
    db.refresh(nuevo_pedido)
    return {"mensaje": "Pedido de repuesto enviado con éxito", "id": nuevo_pedido.id}

@router.get("/pedidos-repuestos/", tags=["Repuestos"])
def obtener_pedidos_repuestos(db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(PedidoRepuesto)
    if taller_actual and isinstance(taller_actual, int):
        query = query.filter(PedidoRepuesto.taller_id == taller_actual)
    pedidos = query.order_by(PedidoRepuesto.fecha.desc()).all()
    res = []
    for p in pedidos:
        patente = p.orden.vehiculo.patente if p.orden and p.orden.vehiculo else ""
        box = p.orden.ubicacion if p.orden else "General"
        res.append({
            "id": p.id,
            "orden_id": p.orden_id,
            "repuesto_nombre": p.repuesto_nombre,
            "cantidad": p.cantidad,
            "estado": p.estado,
            "notas": p.notas,
            "patente": patente,
            "box": box,
            "mecanico": p.empleado.nombre if p.empleado else "Mecánico",
            "tarea": p.tarea.descripcion if p.tarea else "",
            "fecha": p.fecha.isoformat() if p.fecha else None
        })
    return res

@router.put("/pedidos-repuestos/{pedido_id}/estado", tags=["Repuestos"])
def actualizar_estado_pedido_repuesto(pedido_id: int, datos: PedidoRepuestoUpdateEstado, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(PedidoRepuesto).filter(PedidoRepuesto.id == pedido_id)
    if taller_actual and isinstance(taller_actual, int):
        query = query.filter(PedidoRepuesto.taller_id == taller_actual)
    pedido = query.first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    pedido.estado = datos.estado
    db.commit()
    return {"mensaje": f"Pedido actualizado a: {datos.estado}"}


# ==========================================
# CHECKLISTS DE TRABAJO
# ==========================================
@router.get("/ordenes/{orden_id}/checklists", tags=["Checklists"])
def obtener_checklists_orden(orden_id: int, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(ChecklistOrdenItem).filter(ChecklistOrdenItem.orden_id == orden_id)
    if taller_actual and isinstance(taller_actual, int):
        query = query.filter(ChecklistOrdenItem.taller_id == taller_actual)
    items = query.all()
    return [{
        "id": i.id,
        "descripcion": i.descripcion,
        "completado": i.completado,
        "tarea_id": i.tarea_id
    } for i in items]

@router.post("/ordenes/{orden_id}/checklists", tags=["Checklists"])
def agregar_item_checklist(orden_id: int, datos: ChecklistItemCreate, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    orden = db.query(OrdenTrabajo).filter(OrdenTrabajo.id == orden_id)
    if taller_actual and isinstance(taller_actual, int):
        orden = orden.filter(OrdenTrabajo.taller_id == taller_actual)
    orden_obj = orden.first()
    if not orden_obj:
        raise HTTPException(status_code=404, detail="Orden no encontrada")

    nuevo_item = ChecklistOrdenItem(
        taller_id=orden_obj.taller_id,
        orden_id=orden_id,
        tarea_id=datos.tarea_id,
        descripcion=datos.descripcion,
        completado=False
    )
    db.add(nuevo_item)
    db.commit()
    db.refresh(nuevo_item)
    return {"mensaje": "Ítem agregado al checklist", "id": nuevo_item.id}

@router.put("/checklists/{item_id}/toggle", tags=["Checklists"])
def toggle_item_checklist(item_id: int, datos: ChecklistItemToggle, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    item = db.query(ChecklistOrdenItem).filter(ChecklistOrdenItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Ítem no encontrado")
    item.completado = datos.completado
    item.fecha_completado = datetime.datetime.utcnow() if datos.completado else None
    db.commit()
    return {"mensaje": "Estado de checklist actualizado", "completado": item.completado}


# ==========================================
# RESUMEN DE ALERTAS EN TIEMPO REAL PARA EL TALLER
# ==========================================
@router.get("/alertas-taller", tags=["Alertas"])
def obtener_alertas_taller(db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    q_tareas = db.query(Tarea).filter(Tarea.estado == "Bloqueada")
    q_repuestos = db.query(PedidoRepuesto).filter(PedidoRepuesto.estado == "Pendiente")
    q_problemas = db.query(EvidenciaOrden).filter(EvidenciaOrden.tipo == "PROBLEMA")
    if taller_actual and isinstance(taller_actual, int):
        q_tareas = q_tareas.filter(Tarea.taller_id == taller_actual)
        q_repuestos = q_repuestos.filter(PedidoRepuesto.taller_id == taller_actual)
        q_problemas = q_problemas.filter(EvidenciaOrden.taller_id == taller_actual)

    tareas_bloqueadas = q_tareas.all()
    repuestos_pendientes = q_repuestos.all()
    problemas_recientes = q_problemas.order_by(EvidenciaOrden.fecha.desc()).limit(10).all()

    return {
        "conteo_bloqueadas": len(tareas_bloqueadas),
        "conteo_repuestos_pendientes": len(repuestos_pendientes),
        "conteo_problemas": len(problemas_recientes),
        "tareas_bloqueadas": [{
            "id": t.id,
            "descripcion": t.descripcion,
            "motivo": t.motivo_bloqueo,
            "mecanico": t.empleado.nombre if t.empleado else "Mecánico",
            "box": t.orden.ubicacion if t.orden else "General",
            "patente": t.orden.vehiculo.patente if t.orden and t.orden.vehiculo else ""
        } for t in tareas_bloqueadas],
        "repuestos_pendientes": [{
            "id": r.id,
            "repuesto": r.repuesto_nombre,
            "cantidad": r.cantidad,
            "box": r.orden.ubicacion if r.orden else "General",
            "mecanico": r.empleado.nombre if r.empleado else "Mecánico"
        } for r in repuestos_pendientes],
        "problemas_recientes": [{
            "id": p.id,
            "contenido": p.contenido,
            "observacion": p.observacion,
            "box": p.orden.ubicacion if p.orden else "General",
            "patente": p.orden.vehiculo.patente if p.orden and p.orden.vehiculo else ""
        } for p in problemas_recientes]
    }