from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base
from sqlalchemy import Float
from sqlalchemy import Date, Boolean# Importa Date también

class Taller(Base):
    __tablename__ = "talleres"

    id = Column(Integer, primary_key=True, index=True)
    nombre_fantasia = Column(String, index=True)
    email_contacto = Column(String, unique=True, index=True)
    telefono = Column(String)
    codigo_afiliado = Column(String, nullable=True) # ¡Acá rastreamos las ventas del influencer!
    activo = Column(Boolean, default=True)

    # Relación: Un taller tiene muchos usuarios
    usuarios = relationship("Usuario", back_populates="taller")
class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    rol = Column(String, default="admin") # Puede ser admin o mecanico
    
    taller_id = Column(Integer, ForeignKey("talleres.id"))
    taller = relationship("Taller", back_populates="usuarios")
class Turno(Base):
    __tablename__ = "turnos"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    fecha_hora = Column(DateTime)
    cliente_nombre = Column(String)
    vehiculo = Column(String)
    motivo = Column(String)
    estado = Column(String, default="Pendiente") # Pendiente, Confirmado, Cancelado

class Cliente(Base):
    __tablename__ = "clientes"

    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1) # <--- Faltaba esta línea
    nombre = Column(String, index=True)
    telefono = Column(String)
    saldo_deuda = Column(Float, default=0.0) # Acá guardamos lo que debe
    saldo_deudor = Column(Float, default=0.0)
    
    vehiculos = relationship("Vehiculo", back_populates="dueño")

class Vehiculo(Base):
    __tablename__ = "vehiculos"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    patente = Column(String, index=True)
    marca = Column(String)
    modelo = Column(String)
    anio = Column(Integer, nullable=True) # <--- NUEVO CAMPO AÑO
    cliente_id = Column(Integer, ForeignKey("clientes.id"))
    
    # Relaciones
    dueño = relationship("Cliente", back_populates="vehiculos")
    ordenes = relationship("OrdenTrabajo", back_populates="vehiculo")

class OrdenTrabajo(Base):
    __tablename__ = "ordenes_trabajo"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    vehiculo_id = Column(Integer, ForeignKey("vehiculos.id"))
    
    estado = Column(String, default="Turno Asignado") 
    ubicacion = Column(String, nullable=True)         
    descripcion_falla = Column(String)
    fecha_ingreso = Column(DateTime, default=datetime.utcnow)
    fecha_terminado = Column(DateTime, nullable=True)

    # ESTOS 3 CAMPOS AHORA ESTÁN PERFECTOS
    nivel_combustible = Column(String, nullable=True) 
    detalles_ingreso = Column(String, nullable=True)  
    fotos_inspeccion = Column(Text, nullable=True)    
    
    vehiculo = relationship("Vehiculo", back_populates="ordenes")
    detalles = relationship("DetalleOrden", back_populates="orden", cascade="all, delete-orphan")
# NUEVA TABLA: Los ítems del presupuesto (Repuestos y Mano de Obra)
class DetalleOrden(Base):

    __tablename__ = "detalles_orden"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    orden_id = Column(Integer, ForeignKey("ordenes_trabajo.id"))
    descripcion = Column(String) # Ej: "Filtro de Aceite"
    cantidad = Column(Integer, default=1)
    precio_unitario = Column(Float)
    
    orden = relationship("OrdenTrabajo", back_populates="detalles")

# NUEVA TABLA: Gestión de Caja (Ingresos y Egresos)
class MovimientoCaja(Base):
    __tablename__ = "caja"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    tipo = Column(String)          # "INGRESO" o "EGRESO"
    metodo_pago = Column(String)   # "Efectivo", "Transferencia", "MercadoPago"
    monto = Column(Float)
    motivo = Column(String)        # Ej: "Pago Orden #12", "Compra yerba y facturas"
    fecha = Column(DateTime, default=datetime.utcnow)
    orden_id = Column(Integer, ForeignKey("ordenes_trabajo.id"), nullable=True)

class TallerConfig(Base):
    __tablename__ = "configuracion"

    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    nombre_taller = Column(String, default="Mi Taller Automotriz")
    direccion = Column(String, default="")
    telefono = Column(String, default="")
    email = Column(String, default="") # <--- ESTA ES LA LÍNEA QUE FALTABA
    logo_b64 = Column(Text, nullable=True)
# NUEVA TABLA: Empleados
class Empleado(Base):
    __tablename__ = "empleados"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    nombre = Column(String)
    documento = Column(String, index=True) # Este número se usará para generar el QR
    puesto = Column(String, nullable=True) # Ej: "Mecánico Senior", "Administrativo"
    activo = Column(Boolean, default=True) # Para dar de baja sin borrar

    asistencias = relationship("RegistroAsistencia", back_populates="empleado")

# NUEVA TABLA: Registro de Asistencia (Fichadas)
class RegistroAsistencia(Base):
    __tablename__ = "asistencias"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    empleado_id = Column(Integer, ForeignKey("empleados.id"))
    fecha = Column(Date, default=lambda: datetime.utcnow().date())
    hora_entrada = Column(DateTime, default=datetime.utcnow)
    hora_salida = Column(DateTime, nullable=True)
    segundos_trabajados = Column(Integer, default=0) # Para cálculos rápidos de horas

    empleado = relationship("Empleado", back_populates="asistencias")

class ServicioCatalogo(Base):
    __tablename__ = "catalogo"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    categoria = Column(String)
    nombre = Column(String)
    precio = Column(Float)

class BoxTaller(Base):
    __tablename__ = "boxes"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    nombre = Column(String)

class Tarea(Base):
    __tablename__ = "tareas"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    orden_id = Column(Integer, ForeignKey("ordenes_trabajo.id"))
    empleado_id = Column(Integer, ForeignKey("empleados.id"), nullable=True) # Puede estar sin asignar al principio
    
    descripcion = Column(String)
    estado = Column(String, default="Pendiente") # Pendiente, En Proceso, Pausada, Bloqueada, Terminada
    
    # Control de tiempos y bloqueo (Modo Trabajo)
    fecha_inicio = Column(DateTime, nullable=True)
    fecha_fin = Column(DateTime, nullable=True)
    segundos_trabajados = Column(Integer, default=0)
    segundos_bloqueados = Column(Integer, default=0)
    motivo_bloqueo = Column(String, nullable=True)
    ultimo_cambio_estado = Column(DateTime, default=datetime.utcnow)
    
    # Relaciones para que SQLAlchemy traiga los datos fácil
    orden = relationship("OrdenTrabajo")
    empleado = relationship("Empleado")

class Inventario(Base):
    __tablename__ = "inventario"
    
    id = Column(Integer, primary_key=True, index=True)
    codigo = Column(String, index=True, nullable=True) # Para leer con código de barras a futuro
    nombre = Column(String, index=True)
    categoria = Column(String, default="Repuesto")
    stock_actual = Column(Integer, default=0)
    stock_minimo = Column(Integer, default=5)
    precio_costo = Column(Float, default=0.0)
    precio_venta = Column(Float, default=0.0)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)

class EvidenciaOrden(Base):
    __tablename__ = "evidencias_orden"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    orden_id = Column(Integer, ForeignKey("ordenes_trabajo.id"))
    tarea_id = Column(Integer, ForeignKey("tareas.id"), nullable=True)
    empleado_id = Column(Integer, ForeignKey("empleados.id"), nullable=True)
    tipo = Column(String) # "FOTO", "AUDIO", "NOTA", "PROBLEMA"
    categoria = Column(String, nullable=True) # "ANTES", "DURANTE", "DESPUES", "DIAGNOSTICO", "PROBLEMA"
    contenido = Column(Text) # Base64 Data URL or text note
    observacion = Column(String, nullable=True)
    sugerir_presupuesto = Column(Boolean, default=False)
    fecha = Column(DateTime, default=datetime.utcnow)

    orden = relationship("OrdenTrabajo")
    empleado = relationship("Empleado")
    tarea = relationship("Tarea")

class PedidoRepuesto(Base):
    __tablename__ = "pedidos_repuestos"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    orden_id = Column(Integer, ForeignKey("ordenes_trabajo.id"))
    tarea_id = Column(Integer, ForeignKey("tareas.id"), nullable=True)
    empleado_id = Column(Integer, ForeignKey("empleados.id"), nullable=True)
    repuesto_nombre = Column(String)
    cantidad = Column(Integer, default=1)
    estado = Column(String, default="Pendiente") # "Pendiente", "En Preparación", "Entregado", "Cancelado"
    notas = Column(String, nullable=True)
    fecha = Column(DateTime, default=datetime.utcnow)

    orden = relationship("OrdenTrabajo")
    empleado = relationship("Empleado")
    tarea = relationship("Tarea")

class ChecklistOrdenItem(Base):
    __tablename__ = "checklists_orden"
    id = Column(Integer, primary_key=True, index=True)
    taller_id = Column(Integer, ForeignKey("talleres.id"), default=1)
    orden_id = Column(Integer, ForeignKey("ordenes_trabajo.id"))
    tarea_id = Column(Integer, ForeignKey("tareas.id"), nullable=True)
    descripcion = Column(String)
    completado = Column(Boolean, default=False)
    fecha_completado = Column(DateTime, nullable=True)

    orden = relationship("OrdenTrabajo")