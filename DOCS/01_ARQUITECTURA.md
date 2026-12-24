# Arquitectura

## 1. Vista general

```
Navegador ──HTTPS──> Proveedor o servidor intermedio ──HTTP──> Uvicorn (1 proceso)
                                                               │
                        src/api ─> src/services ─> src/strategies
                                        │
                                        └─> src/repositories ─> PostgreSQL
```

La misma aplicación entrega la interfaz web y la API. No existen servicios adicionales, colas ni procesos programados.

## 2. Carpetas

| Ruta | Responsabilidad |
|---|---|
| `src/api/main.py` | Todas las rutas HTTP |
| `src/api/middleware.py` | Sesión, cabeceras de seguridad, verificación de origen y tamaño de las peticiones |
| `src/api/dependencies.py` | Control de acceso por rol, curso, estudiante y sesión de clase |
| `src/api/schemas.py` | Modelos de entrada y salida |
| `src/api/static/` | Interfaz: `index.html`, `app.js`, `styles.css`, `live-quiz.js`, `quick-activities.js`, `institutions.js`, `qr-scanner.js` |
| `src/services/` | Casos de uso. `bootstrap.py` construye y conecta todos los componentes |
| `src/strategies/` | Métodos de selección: `roulette`, `weighted_softmax` y `bayesian_fairness` |
| `src/repositories/` | `interfaces.py` define los contratos; `sqlalchemy/` es la implementación real e `in_memory/`, la de pruebas y simulación |
| `src/domain/` | Entidades y objetos de valor, sin dependencias externas |
| `src/metrics/`, `src/simulation/`, `src/visualization/` | Métricas de equidad y modo de investigación. La interfaz no usa la simulación |
| `src/settings.py` | Lectura de las variables de entorno |
| `config/default.yaml` | Parámetros de los métodos y de la simulación |
| `scripts/` | Arranque, administración, copias y verificación |
| `tests/` | Pruebas automatizadas |
| `pruebas_estres/` | Pruebas de carga |

Los archivos `src/app.js`, `src/index.html` y `src/styles.css` proceden de una versión anterior y no se utilizan. La interfaz vigente está en `src/api/static/`.

## 3. Regla de dependencias

`api` → `services` → `strategies` y `repositories` → `domain`. El dominio no importa las capas superiores, y los métodos de selección no conocen FastAPI ni SQLAlchemy.

## 4. Arranque

1. `settings.validate_startup()` exige `PUBLIC_BASE_URL` con `https://` en producción.
2. `build_app_context()` lee `config/default.yaml` y `DATABASE_URL`, y abre el grupo de conexiones.
3. Se crean las tablas ausentes y se añaden las columnas nuevas a las tablas existentes.
4. Se registran los roles y, si no existe un administrador, se crea con `ADMIN_USERNAME` y `ADMIN_PASSWORD`.

## 5. Flujos principales

**Autenticación.** `POST /auth/login` valida la contraseña con Argon2id y entrega la cookie `aula_session` (HttpOnly, SameSite=Strict y Secure en producción). La base guarda solo la huella del identificador. Las peticiones siguientes usan una memoria de 30 segundos para evitar consultas repetidas.

**Selección de estudiantes.** `SelectionService` lee los candidatos con `SELECT … FOR UPDATE`, aplica el método y guarda la decisión, los eventos y el estado en una sola transacción. La operación es idempotente.

**Cuestionario en vivo.** El navegador consulta el estado cada pocos segundos; no se usan WebSockets. El estado compartido se conserva en memoria y se invalida con cada cambio. Las respuestas se guardan en la base antes de confirmarse.

**Calificaciones.** Cada modificación queda en `grade_audit`, dentro de la misma transacción.

## 6. Consecuencias de la memoria por proceso

La memoria de sesiones y la del cuestionario pertenecen a cada proceso. Con dos procesos, una sesión revocada podría seguir vigente hasta 30 segundos y los participantes podrían observar estados distintos. Para escalar a varios procesos sería necesario trasladar esa memoria a un servicio compartido, como Redis. Ese cambio no es necesario para 50 usuarios.

## 7. Dónde realizar cambios frecuentes

| Cambio | Archivos |
|---|---|
| Ruta nueva | `src/api/main.py`, `src/api/schemas.py`, `tests/test_autorizacion_matriz.py` |
| Método de selección nuevo | Clase en `src/strategies/`, registro en `registry.py` y parámetros en `config/default.yaml` |
| Tabla nueva | `src/repositories/sqlalchemy/models.py`; se crea en el arranque |
| Columna nueva en una tabla existente | `models.py` y la lista `_ADDED_COLUMNS` de `src/services/bootstrap.py` |
| Interfaz | `src/api/static/`. La política de contenido no admite scripts de otros dominios |
| Variable de entorno nueva | `src/settings.py`, `.env.example` y `DOCS/03_VARIABLES_DE_ENTORNO.md` |
| Dependencia nueva | `requirements.in`; después se regenera `requirements.txt` (documento 02, sección 6) |
