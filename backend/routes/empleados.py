from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import SessionLocal
from backend import models, schemas
from datetime import datetime, timedelta
from backend.dependencies import obtener_taller_actual, obtener_taller_opcional

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/empleados/")
def crear_empleado(empleado: schemas.EmpleadoCreate, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    nuevo_empleado = models.Empleado(
        taller_id=taller_actual,
        nombre=empleado.nombre, 
        documento=empleado.documento, 
        puesto=empleado.puesto
    )
    db.add(nuevo_empleado)
    db.commit()
    db.refresh(nuevo_empleado)
    return nuevo_empleado

@router.get("/empleados/")
def obtener_empleados(db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    return db.query(models.Empleado).filter(
        models.Empleado.taller_id == taller_actual,
        (models.Empleado.activo == True) | (models.Empleado.activo.is_(None))
    ).all()

@router.put("/empleados/{empleado_id}")
@router.put("/{empleado_id}")
def editar_empleado(empleado_id: int, empleado: schemas.EmpleadoCreate, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    emp = db.query(models.Empleado).filter(models.Empleado.id == empleado_id, models.Empleado.taller_id == taller_actual).first()
    if emp:
        emp.nombre = empleado.nombre
        emp.documento = empleado.documento
        emp.puesto = empleado.puesto
        db.commit()
        db.refresh(emp)
    return emp

@router.delete("/empleados/{empleado_id}")
@router.delete("/{empleado_id}")
def eliminar_empleado(empleado_id: int, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    emp = db.query(models.Empleado).filter(models.Empleado.id == empleado_id, models.Empleado.taller_id == taller_actual).first()
    if not emp:
        return {"status": "ok", "mensaje": "Empleado no encontrado o ya eliminado"}
    
    try:
        # Desvincular de tareas, pedidos y evidencias sin romper esas órdenes
        db.query(models.Tarea).filter(models.Tarea.empleado_id == empleado_id).update({models.Tarea.empleado_id: None})
        db.query(models.EvidenciaOrden).filter(models.EvidenciaOrden.empleado_id == empleado_id).update({models.EvidenciaOrden.empleado_id: None})
        db.query(models.PedidoRepuesto).filter(models.PedidoRepuesto.empleado_id == empleado_id).update({models.PedidoRepuesto.empleado_id: None})
        # Eliminar registros de asistencia del empleado
        db.query(models.RegistroAsistencia).filter(models.RegistroAsistencia.empleado_id == empleado_id).delete()
        # Eliminar empleado
        db.delete(emp)
        db.commit()
        return {"status": "ok", "mensaje": "Empleado eliminado con éxito"}
    except Exception as e:
        db.rollback()
        # Si la base de datos (Postgres/SQLite) aún bloquea el borrado por FK histórica, realizamos baja lógica
        emp.activo = False
        db.commit()
        return {"status": "ok", "mensaje": "Empleado dado de baja exitosamente"}

@router.post("/asistencia/fichar")
def registrar_fichada(fichada: schemas.RegistroAsistenciaCreate, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_opcional)):
    # Si viene con token de taller, buscamos en ese taller; si viene del QR del celular, buscamos al empleado por DNI
    if taller_actual and isinstance(taller_actual, int):
        empleado = db.query(models.Empleado).filter(
            models.Empleado.documento == fichada.documento,
            models.Empleado.taller_id == taller_actual,
            (models.Empleado.activo == True) | (models.Empleado.activo.is_(None))
        ).first()
    else:
        empleado = db.query(models.Empleado).filter(
            models.Empleado.documento == fichada.documento,
            (models.Empleado.activo == True) | (models.Empleado.activo.is_(None))
        ).first()
        
    if not empleado:
        raise HTTPException(status_code=404, detail="Empleado no encontrado con ese DNI o dado de baja")
        
    taller_id_empleado = empleado.taller_id
    ahora = datetime.utcnow()
    fecha_hoy = ahora.date()
    
    # BUSCAMOS CUALQUIER FICHADA ABIERTA (hora_salida == None), sin importar la fecha (por si fichó ayer o de madrugada)
    fichada_abierta = db.query(models.RegistroAsistencia).filter(
        models.RegistroAsistencia.empleado_id == empleado.id,
        models.RegistroAsistencia.taller_id == taller_id_empleado,
        models.RegistroAsistencia.hora_salida == None
    ).order_by(models.RegistroAsistencia.hora_entrada.desc()).first()
    
    if fichada_abierta:
        fichada_abierta.hora_salida = ahora
        diferencia = ahora - fichada_abierta.hora_entrada
        segundos = max(0, int(diferencia.total_seconds()))
        fichada_abierta.segundos_trabajados = segundos
        
        # Cerrar también si quedaron otras fichadas huérfanas viejas abiertas de este mismo empleado
        db.query(models.RegistroAsistencia).filter(
            models.RegistroAsistencia.empleado_id == empleado.id,
            models.RegistroAsistencia.taller_id == taller_id_empleado,
            models.RegistroAsistencia.id != fichada_abierta.id,
            models.RegistroAsistencia.hora_salida == None
        ).update({
            models.RegistroAsistencia.hora_salida: ahora,
            models.RegistroAsistencia.segundos_trabajados: 28800
        })
        
        db.commit()
        horas_trabajadas = round(segundos / 3600, 2)
        return {
            "status": "success", 
            "mensaje": f"Salida registrada para {empleado.nombre}. Horas trabajadas: {horas_trabajadas} hs",
            "empleado_id": empleado.id,
            "empleado_nombre": empleado.nombre,
            "tipo_accion": "SALIDA"
        }
    else:
        nueva_entrada = models.RegistroAsistencia(
            taller_id=taller_id_empleado,
            empleado_id=empleado.id,
            fecha=fecha_hoy,
            hora_entrada=ahora
        )
        db.add(nueva_entrada)
        db.commit()
        return {
            "status": "success", 
            "mensaje": f"Entrada registrada para {empleado.nombre}",
            "empleado_id": empleado.id,
            "empleado_nombre": empleado.nombre,
            "tipo_accion": "ENTRADA"
        }

@router.get("/asistencia/presentes")
def obtener_empleados_presentes(db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    ahora = datetime.utcnow()
    limite_24h = ahora - timedelta(hours=24)
    
    # Auto-cerrar fichadas abandonadas de más de 24 horas para no dejar empleados clavados en 'presentes'
    db.query(models.RegistroAsistencia).filter(
        models.RegistroAsistencia.taller_id == taller_actual,
        models.RegistroAsistencia.hora_salida == None,
        models.RegistroAsistencia.hora_entrada < limite_24h
    ).update({
        models.RegistroAsistencia.hora_salida: ahora,
        models.RegistroAsistencia.segundos_trabajados: 28800
    })
    db.commit()

    registros_abiertos = db.query(models.RegistroAsistencia).filter(
        models.RegistroAsistencia.taller_id == taller_actual,
        models.RegistroAsistencia.hora_salida == None
    ).all()
    
    presentes = []
    for reg in registros_abiertos:
        if reg.empleado and (reg.empleado.activo is None or reg.empleado.activo):
            presentes.append({
                "nombre": reg.empleado.nombre,
                "hora_entrada": reg.hora_entrada.isoformat() if reg.hora_entrada else None
            })
    return presentes

@router.get("/asistencia/")
def obtener_historial_asistencia(db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    ahora = datetime.utcnow()
    limite_24h = ahora - timedelta(hours=24)
    db.query(models.RegistroAsistencia).filter(
        models.RegistroAsistencia.taller_id == taller_actual,
        models.RegistroAsistencia.hora_salida == None,
        models.RegistroAsistencia.hora_entrada < limite_24h
    ).update({
        models.RegistroAsistencia.hora_salida: ahora,
        models.RegistroAsistencia.segundos_trabajados: 28800
    })
    db.commit()

    asistencias = db.query(models.RegistroAsistencia).filter(models.RegistroAsistencia.taller_id == taller_actual).all()
    resultado = []
    for a in asistencias:
        resultado.append({
            "id": a.id,
            "empleado_id": a.empleado_id,
            "nombre": a.empleado.nombre if a.empleado else "Desconocido",
            "documento": a.empleado.documento if a.empleado else "Sin DNI",
            "hora_entrada": a.hora_entrada.isoformat() if a.hora_entrada else None,
            "hora_salida": a.hora_salida.isoformat() if a.hora_salida else None
        })
    return resultado