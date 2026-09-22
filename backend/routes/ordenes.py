from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import SessionLocal
from backend import models, schemas
import datetime
from backend.models import OrdenTrabajo, DetalleOrden, Vehiculo, Tarea, Empleado
from backend.schemas import TareaCreate, TareaUpdateEstado 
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
def actualizar_orden(orden_id: int, datos: dict, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    orden = db.query(models.OrdenTrabajo).filter(models.OrdenTrabajo.id == orden_id, models.OrdenTrabajo.taller_id == taller_actual).first()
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
@router.get("/ordenes/qr/{nombre_box}")
def leer_qr_box(nombre_box: str, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(models.OrdenTrabajo).filter(
        models.OrdenTrabajo.ubicacion == nombre_box,
        models.OrdenTrabajo.estado == "En Box"
    )
    if taller_actual:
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
def agregar_detalle(orden_id: int, datos: dict, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    nuevo_detalle = models.DetalleOrden(
        taller_id=taller_actual,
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
def obtener_detalles(orden_id: int, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    return db.query(models.DetalleOrden).filter(models.DetalleOrden.orden_id == orden_id, models.DetalleOrden.taller_id == taller_actual).all()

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
    if taller_actual:
        query = query.filter(Tarea.taller_id == taller_actual)
    elif empleado_id:
        query = query.filter(Tarea.empleado_id == empleado_id)
    tareas = query.all()
    resultado = []
    for t in tareas:
        patente = t.orden.vehiculo.patente if t.orden and t.orden.vehiculo else ""
        marca_modelo = f"{t.orden.vehiculo.marca} {t.orden.vehiculo.modelo}" if t.orden and t.orden.vehiculo else "Desconocido"
        vehiculo_full = f"{patente} - {marca_modelo}".strip(" -") if patente else marca_modelo
        resultado.append({
            "id": t.id,
            "orden_id": t.orden_id,
            "empleado_id": t.empleado_id,
            "descripcion": t.descripcion,
            "estado": t.estado,
            "mecanico": t.empleado.nombre if t.empleado else "Sin Asignar",
            "vehiculo": vehiculo_full,
            "patente": patente,
            "box": t.orden.ubicacion if t.orden else "General"
        })
    return resultado

@router.put("/tareas/{tarea_id}", tags=["Tablero Tareas"])
def actualizar_estado_tarea(tarea_id: int, datos: TareaUpdateEstado, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    query = db.query(Tarea).filter(Tarea.id == tarea_id)
    if taller_actual:
        query = query.filter(Tarea.taller_id == taller_actual)
    tarea = query.first()
    if not tarea:
        raise HTTPException(status_code=404, detail="Tarea no encontrada")

    tarea.estado = datos.estado
    db.commit()
    return {"mensaje": f"Tarea marcada como {datos.estado}"}