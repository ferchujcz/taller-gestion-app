import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Busca la URL en las variables de entorno (la nube). Si no existe, usa un archivo local.
# Usamos un get() seguro para evitar strings vacíos
url_env = os.getenv("DATABASE_URL")
if not url_env or url_env.strip() == "":
    SQLALCHEMY_DATABASE_URL = "sqlite:///./taller.db"
else:
    SQLALCHEMY_DATABASE_URL = url_env

# Ajuste necesario porque Render/Neon usan Postgres
if SQLALCHEMY_DATABASE_URL.startswith("postgres://"):
    SQLALCHEMY_DATABASE_URL = SQLALCHEMY_DATABASE_URL.replace("postgres://", "postgresql://", 1)

# Si es SQLite local, necesita check_same_thread. Si es Postgres, no.
if "sqlite" in SQLALCHEMY_DATABASE_URL:
    engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(SQLALCHEMY_DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def auto_migrate():
    """Migración automática segura para bases SQLite y PostgreSQL (Render/Neon) sin romper datos."""
    try:
        from sqlalchemy import inspect, text
        inspector = inspect(engine)
        existing_tables = inspector.get_table_names()
        
        with engine.begin() as conn:
            # 1. Columnas en tareas
            if "tareas" in existing_tables:
                cols_tareas = [c["name"].lower() for c in inspector.get_columns("tareas")]
                if "fecha_inicio" not in cols_tareas:
                    conn.execute(text("ALTER TABLE tareas ADD COLUMN fecha_inicio TIMESTAMP"))
                if "fecha_fin" not in cols_tareas:
                    conn.execute(text("ALTER TABLE tareas ADD COLUMN fecha_fin TIMESTAMP"))
                if "segundos_trabajados" not in cols_tareas:
                    conn.execute(text("ALTER TABLE tareas ADD COLUMN segundos_trabajados INTEGER DEFAULT 0"))
                if "segundos_bloqueados" not in cols_tareas:
                    conn.execute(text("ALTER TABLE tareas ADD COLUMN segundos_bloqueados INTEGER DEFAULT 0"))
                if "motivo_bloqueo" not in cols_tareas:
                    conn.execute(text("ALTER TABLE tareas ADD COLUMN motivo_bloqueo VARCHAR(255)"))
                if "ultimo_cambio_estado" not in cols_tareas:
                    conn.execute(text("ALTER TABLE tareas ADD COLUMN ultimo_cambio_estado TIMESTAMP"))

            # 2. Columnas en clientes
            if "clientes" in existing_tables:
                cols_clientes = [c["name"].lower() for c in inspector.get_columns("clientes")]
                if "saldo_deuda" not in cols_clientes:
                    conn.execute(text("ALTER TABLE clientes ADD COLUMN saldo_deuda FLOAT DEFAULT 0.0"))
                if "saldo_deudor" in cols_clientes and "saldo_deuda" in cols_clientes:
                    try:
                        conn.execute(text("UPDATE clientes SET saldo_deuda = saldo_deudor WHERE saldo_deudor IS NOT NULL"))
                    except Exception:
                        pass

            # 3. Columnas en vehiculos
            if "vehiculos" in existing_tables:
                cols_vehiculos = [c["name"].lower() for c in inspector.get_columns("vehiculos")]
                if "anio" not in cols_vehiculos:
                    conn.execute(text("ALTER TABLE vehiculos ADD COLUMN anio INTEGER"))

            # 4. Columnas en empleados
            if "empleados" in existing_tables:
                cols_empleados = [c["name"].lower() for c in inspector.get_columns("empleados")]
                if "activo" not in cols_empleados:
                    conn.execute(text("ALTER TABLE empleados ADD COLUMN activo BOOLEAN DEFAULT TRUE"))

        print("[AutoMigrate] Migración de columnas ejecutada con éxito.")
    except Exception as e:
        print(f"[AutoMigrate] Aviso durante la migración: {e}")