# Lobo Feroz: contexto del proyecto

Este directorio contiene la información necesaria para comprender, instalar, probar y desplegar el sistema sin conocimiento previo. Está dirigido a personas desarrolladoras y a asistentes de programación.

## 1. Qué es el sistema

Lobo Feroz es una aplicación web educativa para la gestión de clases universitarias. Sus funciones son:

- Administración de universidades, facultades, especialidades, ciclos, cursos, docentes y estudiantes.
- Sesiones de clase con registro de asistencia.
- Selección de estudiantes para participar («Cacería»), mediante tres métodos: azar, ponderación por historial y equidad bayesiana.
- Registro de notas, exposiciones grupales, evaluaciones y solicitudes de revisión.
- Cuestionarios en vivo, a los que el estudiante ingresa con un código o un QR, con ranking por curso.
- Material académico en `.pptx`, `.docx`, `.xlsx` y `.pdf`.

El uso previsto es de **50 usuarios simultáneos como máximo**.

## 2. Datos técnicos

| Aspecto | Valor |
|---|---|
| Lenguaje | Python 3.13 |
| Servidor | FastAPI sobre Uvicorn, **un solo proceso** |
| Base de datos | PostgreSQL 17 en producción; SQLite en desarrollo y pruebas |
| Interfaz | HTML, CSS y JavaScript sin compilación, en `src/api/static/`. No requiere Node.js |
| Punto de entrada | `src.api.main:app` |
| Configuración | Variables de entorno (`src/settings.py`). **El archivo `.env` no se carga de forma automática** |
| Comprobación de estado | `GET /health` (proceso) y `GET /ready` (proceso y base) |
| Recursos recomendados | 0,5 CPU y 512 MB de memoria |

## 3. Inicio rápido en un equipo local

Linux o macOS:

```bash
python3.13 -m venv .venv
.venv/bin/pip install --require-hashes -r requirements.txt
export DATABASE_URL=sqlite:///./local.db
export ADMIN_USERNAME=admin ADMIN_PASSWORD='una-clave-de-8-o-mas'
.venv/bin/python scripts/run_api.py
```

Windows (PowerShell):

```powershell
py -3.13 -m venv .venv
.venv\Scripts\pip install --require-hashes -r requirements.txt
$env:DATABASE_URL = "sqlite:///./local.db"
$env:ADMIN_USERNAME = "admin"; $env:ADMIN_PASSWORD = "una-clave-de-8-o-mas"
.venv\Scripts\python scripts\run_api.py
```

La aplicación queda disponible en <http://127.0.0.1:8000/>. Las tablas y la cuenta del administrador se crean en el primer arranque.

## 4. Orden de lectura

| Archivo | Contenido | Cuándo leerlo |
|---|---|---|
| [01_ARQUITECTURA.md](01_ARQUITECTURA.md) | Capas, carpetas, flujos y decisiones de diseño | Antes de modificar el código |
| [02_INSTALACION.md](02_INSTALACION.md) | Requisitos, instalación y primer uso | Para ejecutar el sistema |
| [03_VARIABLES_DE_ENTORNO.md](03_VARIABLES_DE_ENTORNO.md) | Todas las variables y sus valores | Para configurar |
| [04_DESPLIEGUE.md](04_DESPLIEGUE.md) | Publicación paso a paso | Para publicar |
| [05_BASE_DE_DATOS.md](05_BASE_DE_DATOS.md) | Tablas, cambios de esquema, copias y restauración | Para operar los datos |
| [06_API_Y_ROLES.md](06_API_Y_ROLES.md) | Roles, cuentas y rutas de la API | Para integrar o ampliar |
| [07_PRUEBAS.md](07_PRUEBAS.md) | Ejecución de las pruebas | Después de cada cambio |
| [08_SEGURIDAD_Y_LIMITES.md](08_SEGURIDAD_Y_LIMITES.md) | Controles y capacidad medida | Antes de publicar o modificar controles |
| [09_PROBLEMAS_CONOCIDOS.md](09_PROBLEMAS_CONOCIDOS.md) | Condiciones pendientes y resolución de fallas | Ante un comportamiento inesperado |
| [10_DESPLIEGUE_WINDOWS_Y_MACOS.md](10_DESPLIEGUE_WINDOWS_Y_MACOS.md) | Publicación en Windows y macOS | Si el servidor no utiliza Linux |

## 5. Reglas que deben respetarse

1. **Iniciar un solo proceso.** Las sesiones y el cuestionario en vivo usan memoria propia del proceso. No se debe usar `--workers` con un valor mayor que 1 ni varias instancias.
2. **No escribir credenciales en el código ni en el repositorio.** Se declaran en el gestor de secretos del alojamiento.
3. **No usar SQLite en producción.** El disco de muchos alojamientos se borra en cada reinicio y SQLite no bloquea por fila.
4. **No definir `APP_ENV=development` en un servidor público.** Ese valor desactiva la cookie segura y publica la documentación de la API.
5. **No reducir los parámetros de Argon2id** para acelerar el ingreso. La alternativa es aumentar la CPU.
6. **Conservar `--no-proxy-headers`** en el arranque. La dirección del cliente se obtiene con `TRUSTED_PROXY_HOPS`.
7. **No omitir `--require-hashes`** si un paquete es rechazado. Se debe revisar el origen del paquete.
8. **Ejecutar `pytest` después de cada cambio.** Una ruta nueva exige definir su acceso en `tests/test_autorizacion_matriz.py`.
9. **Realizar una copia de seguridad antes de actualizar** una base con datos.

## 6. Información que debe entregar el equipo del proyecto

Un asistente no puede deducir ni debe inventar los datos siguientes:

- Alojamiento elegido y dirección pública `https://`.
- Cadena de conexión de la base PostgreSQL.
- Usuario y contraseña del primer administrador.
- Cuenta de correo remitente, solo si se activa el envío de resultados.
