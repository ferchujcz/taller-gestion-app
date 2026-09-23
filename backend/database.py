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
    """Migración automática segura para bases SQLite existentes sin romper datos."""
    if "sqlite" not in SQLALCHEMY_DATABASE_URL:
        return
    import sqlite3
    db_path = SQLALCHEMY_DATABASE_URL.replace("sqlite:///", "")
    if not os.path.exists(db_path):
        return
    try:
        con = sqlite3.connect(db_path)
        cur = con.cursor()
        
        # Verificar columnas en clientes
        cur.execute("PRAGMA table_info(clientes)")
        cols_clientes = [col[1] for col in cur.fetchall()]
        if "saldo_deuda" not in cols_clientes:
            cur.execute("ALTER TABLE clientes ADD COLUMN saldo_deuda FLOAT DEFAULT 0.0")
            if "saldo_deudor" in cols_clientes:
                cur.execute("UPDATE clientes SET saldo_deuda = saldo_deudor WHERE saldo_deudor IS NOT NULL")
        
        # Verificar anio en vehiculos
        cur.execute("PRAGMA table_info(vehiculos)")
        cols_vehiculos = [col[1] for col in cur.fetchall()]
        if "anio" not in cols_vehiculos:
            cur.execute("ALTER TABLE vehiculos ADD COLUMN anio INTEGER")
            
        # Verificar columnas de tiempo y bloqueo en tareas
        cur.execute("PRAGMA table_info(tareas)")
        cols_tareas = [col[1] for col in cur.fetchall()]
        if "fecha_inicio" not in cols_tareas:
            cur.execute("ALTER TABLE tareas ADD COLUMN fecha_inicio TIMESTAMP")
        if "fecha_fin" not in cols_tareas:
            cur.execute("ALTER TABLE tareas ADD COLUMN fecha_fin TIMESTAMP")
        if "segundos_trabajados" not in cols_tareas:
            cur.execute("ALTER TABLE tareas ADD COLUMN segundos_trabajados INTEGER DEFAULT 0")
        if "segundos_bloqueados" not in cols_tareas:
            cur.execute("ALTER TABLE tareas ADD COLUMN segundos_bloqueados INTEGER DEFAULT 0")
        if "motivo_bloqueo" not in cols_tareas:
            cur.execute("ALTER TABLE tareas ADD COLUMN motivo_bloqueo VARCHAR")
        if "ultimo_cambio_estado" not in cols_tareas:
            cur.execute("ALTER TABLE tareas ADD COLUMN ultimo_cambio_estado TIMESTAMP")
            
        con.commit()
        con.close()
    except Exception as e:
        print(f"[AutoMigrate] Aviso durante la migración: {e}")