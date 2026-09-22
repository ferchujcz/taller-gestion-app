from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from backend.database import get_db
from backend.models import Cliente, MovimientoCaja
from backend.dependencies import obtener_taller_actual
from backend import schemas

router = APIRouter(prefix="/clientes", tags=["Clientes"])

class FiadoRequest(BaseModel):
    monto: float

class PagoDeudaRequest(BaseModel):
    monto: float
    metodo_pago: str = "Efectivo"

@router.get("/")
@router.get("")
def obtener_clientes(db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    return db.query(Cliente).filter(Cliente.taller_id == taller_actual).all()

@router.post("/")
@router.post("")
def crear_cliente(datos: dict, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    nuevo_cliente = Cliente(
        taller_id=taller_actual,
        nombre=datos.get("nombre"),
        telefono=datos.get("telefono"),
        saldo_deuda=0.0,
        saldo_deudor=0.0
    )
    db.add(nuevo_cliente)
    db.commit()
    db.refresh(nuevo_cliente)
    return nuevo_cliente

@router.post("/{cliente_id}/fiado")
def registrar_fiado(cliente_id: int, req: FiadoRequest, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    cliente = db.query(Cliente).filter(Cliente.id == cliente_id, Cliente.taller_id == taller_actual).first()
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    
    if cliente.saldo_deuda is None:
        cliente.saldo_deuda = 0.0
    cliente.saldo_deuda += req.monto
    cliente.saldo_deudor = cliente.saldo_deuda
    db.commit()
    return {"mensaje": f"Deuda registrada. El cliente ahora debe ${cliente.saldo_deuda}", "saldo_deuda": cliente.saldo_deuda}

@router.post("/{cliente_id}/pagar_deuda")
def pagar_deuda_cliente(cliente_id: int, req: PagoDeudaRequest, db: Session = Depends(get_db), taller_actual: int = Depends(obtener_taller_actual)):
    cliente = db.query(Cliente).filter(Cliente.id == cliente_id, Cliente.taller_id == taller_actual).first()
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    
    if cliente.saldo_deuda is None or cliente.saldo_deuda <= 0:
        raise HTTPException(status_code=400, detail="Este cliente no tiene deudas registradas.")
        
    cliente.saldo_deuda -= req.monto
    if cliente.saldo_deuda < 0:
        cliente.saldo_deuda = 0.0
    cliente.saldo_deudor = cliente.saldo_deuda
        
    nuevo_ingreso = MovimientoCaja(
        taller_id=taller_actual,
        tipo="INGRESO",
        monto=req.monto,
        metodo_pago=req.metodo_pago,
        motivo=f"Cobro de Deuda - Cliente: {cliente.nombre}"
    )
    db.add(nuevo_ingreso)
    db.commit()
    
    return {"mensaje": f"Pago registrado en Caja. Deuda restante: ${cliente.saldo_deuda}", "saldo_deuda": cliente.saldo_deuda}