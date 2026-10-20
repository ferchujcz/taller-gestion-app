# SGT PRO - Sistema de Gestion de Talleres Automotrices

## Descripcion General

SGT PRO (Sistema de Gestion de Talleres) es una plataforma integral desarrollada bajo arquitectura SaaS (Software as a Service) multi-inquilino (Multi-Tenant), orientada a la gestion operativa, administrativa y financiera de talleres mecanicos, lubricentros y talleres de chapa y pintura.

El sistema digitaliza el ciclo de vida completo de la reparacion vehicular: agendamiento de turnos, recepcion con checklist e inspeccion fotografica, asignacion de boxes de trabajo mediante tablero Kanban, seguimiento de tareas con cronometrado en tiempo real para operarios, pedidos de repuestos a pañol, facturacion interna con presupuestos detallados, gestion de cobros y cuentas corrientes, control de caja chica y registro de asistencia laboral mediante codigos QR.

---

## Caracteristicas Principales

### 1. Gestion de Clientes y Vehiculos
- Registro centralizado de clientes con control de saldo deudor y cuentas corrientes.
- Ficha tecnica vehicular (patente, marca, modelo, año) e historial perpetuo de reparaciones.

### 2. Recepcion e Inspeccion Inicial
- Agendamiento y confirmacion de turnos.
- Checklist de ingreso vehicular con registro de nivel de combustible, kilometraje y estado exterior.
- Captura y almacenamiento de evidencias fotograficas previas a la intervencion.

### 3. Operatoria de Taller y Modo Mecanico
- Tablero Kanban interactivo organizado por boxes fisicos de trabajo.
- Interfaz movil optimizada para mecanicos accesible mediante codigo QR en cada box.
- Inicio, pausa, reporte de bloqueo y finalizacion de tareas con medicion precisa de tiempos trabajados.
- Carga de evidencias multimedia (fotografias y notas tecnicas) asociadas a la orden.

### 4. Administracion de Repuestos e Inventario
- Control de existencias con alertas de stock minimo.
- Solicitud de repuestos desde el box de trabajo directamente al pañol.
- Descuento automatico de piezas e insumos al aplicarse a las ordenes.

### 5. Presupuestos y Facturacion Interna
- Elaboracion de presupuestos combinando repuestos del inventario y mano de obra segun catalogo de servicios.
- Generacion de comprobantes detallados con calculo automatico de subtotales y totales.
- Registro de cobros mediante multiples metodos de pago (efectivo, transferencia bancaria, pasarela digital y cuenta corriente).

### 6. Control Financiero y Caja Chica
- Registro de movimientos de caja (ingresos y egresos).
- Graficos analiticos de rendimiento economico diario y mensual.

### 7. Gestion de Personal y Asistencia
- Administracion del plantel de operarios y asignacion de puestos de trabajo.
- Control de ingreso y egreso del personal mediante lectura de codigo QR.
- Computo automatico de horas de trabajo efectivas.

---

## Arquitectura y Tecnologias Utilizadas

### Backend
- **Lenguaje:** Python 3.10+
- **Framework Web:** FastAPI (construido sobre Starlette y Pydantic)
- **Servidor ASGI:** Uvicorn
- **ORM:** SQLAlchemy 2.0
- **Seguridad:** Autenticacion mediante JSON Web Tokens (PyJWT) y cifrado de claves con Passlib (Bcrypt)
- **Base de Datos:** SQLite para despliegues locales y compatibilidad nativa con PostgreSQL para entornos en la nube (Render / Neon)

### Frontend
- **Estructura y Estilos:** HTML5 semantico y CSS3 nativo con diseño responsivo oscuro (Dark Theme industrial)
- **Logica de Cliente:** JavaScript moderno (ES6+) nativo bajo modelo Single Page Application (SPA)
- **Visualizacion de Datos:** Chart.js
- **Iconografia:** Phosphor Icons

---

## Estructura del Repositorio

```text
taller_app/
|-- backend/
|   |-- database.py           # Configuracion del motor de base de datos y migraciones
|   |-- dependencies.py       # Inyeccion de dependencias y resolucion de tenant
|   |-- models.py             # Modelos de datos relacionales (SQLAlchemy)
|   |-- schemas.py            # Esquemas de validacion y serializacion (Pydantic)
|   |-- routes/
|       |-- caja.py           # Endpoints de movimientos de caja
|       |-- clientes.py       # Endpoints de clientes y gestion de cuentas
|       |-- configuracion.py  # Endpoints de personalizacion del taller
|       |-- empleados.py      # Endpoints de personal y fichadas QR
|       |-- gestion.py        # Endpoints de boxes y catalogo
|       |-- ordenes.py        # Endpoints de ordenes de trabajo, tareas y evidencias
|       |-- turnos.py         # Endpoints de agendamiento de turnos
|       |-- vehiculos.py      # Endpoints de vehiculos
|-- frontend/
|   |-- css/
|   |   |-- styles.css        # Hoja de estilos principal
|   |-- js/
|   |   |-- main.js           # Logica de interfaz, peticiones y estado
|   |-- alta.html             # Pantalla de registro administrativo
|   |-- box.html              # Pantalla especifica para operarios en boxes
|   |-- index.html            # Panel principal de recepcion y taller
|   |-- login.html            # Pantalla de autenticacion de usuarios
|-- .gitignore                # Reglas de exclusion para el control de versiones
|-- Apagar_Sistema.bat        # Script para finalizacion de procesos en Windows
|-- iniciar_sistema.bat       # Script de arranque rapido para entorno Windows
|-- main.py                   # Punto de entrada de la aplicacion FastAPI
|-- README.md                 # Documentacion tecnica del proyecto
|-- requirements.txt          # Dependencias de paquetes Python
```

---

## Requisitos Previos

- Python 3.10 o superior instalado en el sistema operativo.
- Gestor de paquetes `pip` actualizado.
- Navegador web compatible (Google Chrome, Mozilla Firefox, Microsoft Edge).

---

## Instalacion y Puesta en Marcha

### 1. Clonar el repositorio
```bash
git clone https://github.com/ferchujcz/taller-gestion-app.git
cd taller-gestion-app
```

### 2. Crear y activar el entorno virtual
En Windows:
```bash
python -m venv venv
venv\Scripts\activate
```

En Linux / macOS:
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Instalar las dependencias requeridas
```bash
pip install -r requirements.txt
```

### 4. Iniciar la aplicacion
Para ejecutar el servidor de desarrollo:
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Tambien es posible ejecutar el script automatizado en Windows:
```bash
iniciar_sistema.bat
```

Una vez en ejecucion, acceda desde su navegador web a:
```text
http://localhost:8000
```

---

## Variables de Entorno (Opcional)

Para despliegues productivos o conexion con PostgreSQL en la nube, configure las siguientes variables de entorno:

| Variable | Descripcion | Valor por Defecto |
|---|---|---|
| `DATABASE_URL` | Cadena de conexion a la base de datos relacional | `sqlite:///./taller.db` |
| `LLAVE_MAESTRA` | Token administrativo para la provision de nuevos talleres | `talleressaasfm` |

---

## Informacion Academica

- **Institucion:** Instituto Privado de Estudios Superiores (IPET 1308) - Obera, Misiones
- **Carrera:** Analista de Sistemas de Computacion
- **Espacio Curricular:** Practica Profesional (2do Año)
- **Ciclo Lectivo:** 2026
- **Estudiante:** Czaban Fernando Javier
- **Docente:** Ing. Alan Nicolas Fucks
