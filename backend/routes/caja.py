from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import MovimientoCaja
from backend.dependencies import obtener_taller_actual

router = APIRouter(prefix="/caja", tags=["Caja"])

@router.get("/")
@router.get("")
def obtener_caja(db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    return db.query(MovimientoCaja).filter(MovimientoCaja.taller_id == taller_actual).all()

@router.post("/")
@router.post("")
def crear_movimiento(datos: dict, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    nuevo_mov = MovimientoCaja(
        taller_id=taller_actual,
        tipo=datos.get("tipo", "INGRESO"),
        metodo_pago=datos.get("metodo_pago", "Efectivo"),
        monto=float(datos.get("monto", 0.0)),
        motivo=datos.get("motivo", "")
    )
    db.add(nuevo_mov)
    db.commit()
    return {"mensaje": "Movimiento registrado"}

@router.delete("/{id}")
def borrar_movimiento(id: int, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    mov = db.query(MovimientoCaja).filter(MovimientoCaja.id == id, MovimientoCaja.taller_id == taller_actual).first()
    if mov:
        db.delete(mov)
        db.commit()
        return {"mensaje": "Movimiento eliminado"}
    raise HTTPException(status_code=404, detail="Movimiento no encontrado")