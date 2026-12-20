# Project X - El Lobo Feroz

## 1\. Cómo leer este proyecto (orden recomendado)

\---

1. **Este README**, completo — te da el mapa mental antes de tocar código.
2. **`src/domain/value\_objects.py`** — el "idioma común" entre capas
(`Candidate`, `PosteriorUpdate`). Todo el resto del proyecto gira
alrededor de estos dos tipos.
3. **`src/strategies/base.py`** y luego **`src/strategies/bayesian\_fairness.py`**
— el algoritmo central, ahora desacoplado de la persistencia.
4. **`src/repositories/interfaces.py`** — los contratos de persistencia
(Repository + Unit of Work), sin implementación todavía.
5. **`src/services/selection\_service.py`** — el caso de uso central:
aquí se ve el flujo completo (cargar -> elegir -> guardar) armado con
las piezas anteriores. **Lee su docstring completo**: ahí se explica
un bug real que tenía tu proyecto original y cómo se corrigió.
6. **`src/repositories/sqlalchemy/repository\_impl.py`** — cómo se
implementa, en SQL real, la actualización atómica bajo concurrencia.
7. **`src/api/main.py`** — cómo se expone todo lo anterior como una API
HTTP real.
8. **`src/simulation/engine.py`** — cómo el modo simulación reutiliza
exactamente el mismo `SelectionService` y las mismas estrategias.
9. **`tests/`** — en particular `test\_selection\_service.py` y
`test\_concurrency.py`: son la demostración ejecutable de que todo lo
anterior funciona como se describe.

Cada archivo tiene un docstring de módulo largo explicando **por qué**
existe y qué decisión de diseño representa, no solo qué hace. Está
pensado para leerse como documentación, no solo como comentarios sueltos.

\---

## 2\. Arquitectura en capas

```
┌─────────────────────────────────────────────────────────────────┐
│  src/api/            Capa HTTP (FastAPI)                        │
│  - main.py, schemas.py, dependencies.py                         │
│  - Único punto de entrada para clientes externos                │
└───────────────────────────┬───────────────────────────────────--┘
                             │ llama a
┌───────────────────────────▼───────────────────────────────────┐
│  src/services/       Casos de uso (orquestación)                │
│  - SelectionService: el caso de uso central                     │
│  - FairnessMetricsService: lectura de métricas                  │
│  - bootstrap.py: composition root (wiring de todo)               │
└──────────────┬────────────────────────────────┬─────────────────┘
               │ usa                            │ usa
┌──────────────▼─────────────────┐  ┌───────────▼─────────────────┐
│  src/strategies/                │  │  src/repositories/            │
│  - BaseSelector (Strategy)      │  │  - interfaces.py (contratos)  │
│  - Roulette / WeightedSoftmax / │  │  - sqlalchemy/ (producción)   │
│    BayesianFairnessBandit       │  │  - in\_memory/ (sim. y tests)  │
│  - SelectorRegistry (Factory)   │  │  - patrón Unit of Work        │
└──────────────┬───────────────────┘  └────────────────────────────┘
               │ opera sobre
┌──────────────▼──────────────────────────────────────────────────┐
│  src/domain/          Value objects y entidades (sin dependencias)│
│  - Candidate, PosteriorUpdate, DecisionResult, EventBus           │
└────────────────────────────────────────────────────────────────--┘

┌────────────────────────────────────────────────────────────────┐
│  src/simulation/      Modo investigación (Monte Carlo)           │
│  - engine.py: corre sobre SelectionService + repos in-memory      │
│  - experiment\_runner.py: agrega resultados en pandas             │
│  src/metrics/         Gini, CV, std, cobertura (compartido)       │
│  src/visualization/   Gráficos comparativos (solo simulación)     │
└────────────────────────────────────────────────────────────────--┘
```

**Regla de dependencia (de arriba hacia abajo, nunca al revés):**
`api` → `services` → `strategies` + `repositories` → `domain`. El
`domain` no importa nada de las capas de arriba; `strategies` no importa
SQLAlchemy ni FastAPI; ninguna capa de negocio sabe si está corriendo en
un servidor HTTP o dentro de una simulación en memoria.

### Esquema de base de datos (producción)

```
roles (1) ──< users (1) ──< auth\_sessions
users (1) ──< teacher\_courses >── courses
universities (1) ──< faculties (1) ──< specialties (1) ──< academic\_cycles
academic\_cycles (1) ──< courses (1) ──< students (1) ── (1) student\_state
courses (1) ──< class\_sessions (1) ──< decision\_runs (1) ──< selection\_events >── students
decision\_runs (1) ──< student\_participations >── students
courses (1) ──< syllabus\_entries
class\_sessions (1) ──< session\_attendance >── students
courses (1) ──< group\_expositions (1) ──< group\_exposition\_member\_scores >── students
courses (1) ──< quick\_activities (1) ──< quick\_activity\_questions
quick\_activities (1) ──< quick\_activity\_responses (1) ──< quick\_activity\_answers
quick\_activity\_responses >── students, users
```

* **`universities` / `faculties` / `specialties`** (HU-A5 a HU-A7): estructura
institucional que administra el Administrador. Cada nivel tiene estado
habilitado/deshabilitado y nombre único dentro de su padre; solo se elimina si
no tiene hijos (la especialidad, si no tiene ciclos).
* **`schema\_migrations`**: migraciones de datos que corren una sola vez (ver
"Migración del MVP 1").

* **`academic\_cycles`**: periodo académico que agrupa cursos. Desde HU-C2
guarda la especialidad (`specialty\_id`) elegida en la selección encadenada.
* **`courses`**: contenedor de estudiantes (permite correr varios cursos
en paralelo sobre la misma base de datos); puede asociarse a un ciclo.
La importación inicial de estudiantes se permite una sola vez por curso
asociado al ciclo; la matrícula y edición individual siguen disponibles.
* **`students`**: identidad del estudiante (casi no cambia).
  La matrícula conserva los campos del Excel (NRO, código, alumno, ESP,
  condición, correo UNI y veces repetidas) y se vincula a una cuenta global.
* **Cuentas de estudiante**: cada cuenta usa como nombre de usuario el código
  alfanumérico del alumno (`CODIGO` del Excel o el código solicitado en el
  registro manual). Las cuentas nuevas se crean con el código como contraseña
  inicial; en la base de datos se almacena únicamente su hash PBKDF2, nunca el
  texto de la contraseña. El estudiante debe elegir una contraseña personal
  (mínimo 12 caracteres) al primer ingreso. La importación reutiliza una cuenta
  por correo o por código cuando existe, sin cambiar su contraseña; también
  crea y asocia cuentas para matrículas históricas que aún no tengan una al
  iniciar la aplicación. La vista de administrador permite registrar cuentas
  y restablecer accesos.
* **Portal de estudiante**: solo aparece para el rol estudiante y muestra
  navegación a **Mis cursos**, **Historial de Cacería** y **Unirse a actividad**;
  también puede consultar sus puntos y puestos de Apertura, Clausura y Total en
  el **Ranking acumulado**, sin ver las filas de sus compañeros.
  Mis cursos incluye matrículas activas aunque el curso todavía no tenga ciclo
  académico; cuando existe ciclo, las sesiones se ordenan en 16 semanas
  consecutivas de siete días desde su fecha inicial. Las sesiones sin fecha o
  fuera del periodo aparecen aparte. **Historial de Cacería** muestra cada quiz
  en vivo finalizado de sus cursos en orden cronológico ascendente, con fecha,
  hora, puntos y puesto individual; si no participó, muestra 0 puntos y el
  puesto calculado entre las matrículas activas. No se exponen nombres ni
  puntuaciones de compañeros. El historial anterior
  de participaciones/evaluaciones se conserva temporalmente comentado mientras
  se define su nueva presentación.
* **`student\_state`**: el estado bayesiano mutable — `alpha`, `beta`,
`n\_present`, `n\_selected`. Es la tabla que sufre escrituras
concurrentes; por eso está separada de `students`.
* **`class\_sessions`**: una ocurrencia real de "clase"/"evento de
selección" (antes era implícito, un `for` en la simulación).
* **`decision\_runs`**: una invocación del servicio de selección — la
unidad transaccional.
* **`syllabus\_entries`**: tema previsto por (curso, fecha); alimenta la propuesta de HU-S1.
* **`session\_attendance`**: marca presente/ausente de cada estudiante en cada sesión (HU-S2).
* **`selection\_events`**: log de auditoría, un registro por estudiante
considerado en cada `decision\_run`, con alpha/beta antes y después.
* **`student\_participations`**: calificación (0 a 5), asistencia, dificultad
(1–5) y comentario por estudiante seleccionado en una decisión, con su
fecha/hora de registro. La nota conserva su valor real y empieza oculta
(`grade_visible = false`); el docente puede publicarla o volver a ocultarla
por participación. El historial privado del estudiante no devuelve el valor
de una nota hasta que esté publicada.
* **`group\_expositions`**: una exposición calificada de un grupo elegido por
ruleta o bolillero: nota grupal (0 a 5), comentario y duración cronometrada.
Guarda una copia del nombre del grupo y de la propuesta (`group\_name`,
`plan\_name`), porque las propuestas de `course\_group\_plans` se pueden editar
o eliminar después; puede vincularse a la sesión de clase activa.
* **`group\_exposition\_member\_scores`**: nota individual (0 a 5) y asistencia
de cada integrante en esa exposición, con su lugar en el orden sorteado
(`exposition\_order`). La nota queda vacía solo para integrantes ausentes.

\---

## 3\. Instalación y uso

### 3.1. Instalar dependencias

```bash
python3 -m venv .venv (o python -m venv .venv )
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
# Git Bash: source .venv/Scripts/activate
pip install -r requirements.txt
```

### 3.2. Correr los tests (recomendado como primer paso)

```bash
pytest -v
```

Deberías ver todos los tests en verde: estrategias, métricas, el servicio de
selección (con y sin concurrencia), la importación del Excel de estudiantes,
las sesiones con asistencia (Sprint 1) y la API HTTP completa contra bases de
datos SQLite temporales.

### 3.3. Levantar la API de producción

```bash
export DATABASE_URL='postgresql+psycopg://seleccion_app:CAMBIAR_PASSWORD@localhost:5432/seleccion_bayesiana'
python scripts/init_db.py      # crea las tablas dentro de la base PostgreSQL
python scripts/run_api.py --reload
```

Para crear la base PostgreSQL local por primera vez, instala/inicia
PostgreSQL y ejecuta como administrador (cambia la contraseña de ejemplo):

```sql
CREATE ROLE seleccion_app WITH LOGIN PASSWORD 'CAMBIAR_PASSWORD';
CREATE DATABASE seleccion_bayesiana OWNER seleccion_app;
```

Guarda la URL con tus credenciales en tu entorno local o expórtala antes de
iniciar la API. No subas contraseñas al repositorio. `.env.example` es una
plantilla: el proyecto no carga `.env` automáticamente. Si ya tienes una base
y un usuario de PostgreSQL, omite la creación y configura `DATABASE_URL` con
los datos que te proporcionó el administrador.

La aplicación crea las tablas `roles`, `users`, `auth_sessions` y
`teacher_courses`, y registra los roles `administrador` y `docente` al
arrancar. No hay registro público.

Para crear el primer Administrador, configura `ADMIN_USERNAME` y
`ADMIN_PASSWORD` en el entorno del despliegue (idealmente mediante su gestor
de secretos) antes de ejecutar `init_db.py` o iniciar la API:

```bash
export ADMIN_USERNAME=admin
read -s ADMIN_PASSWORD
export ADMIN_PASSWORD
python scripts/init_db.py
```

Ingresa una contraseña de al menos 12 caracteres cuando `read` la solicite.
La aplicación guarda un hash y nunca registra la contraseña. Si ya existe
cualquier cuenta Administrador, las variables se ignoran y los reinicios no
cambian ni restablecen sus credenciales. Ambas variables deben configurarse
juntas. Si no hay Administrador y falta alguna variable, no se crea ninguna
cuenta; si el usuario configurado ya existe con otro rol, el arranque falla
con un error explícito. Cada compañero debe configurar sus propios secretos
en el entorno donde despliega la aplicación.

Con la cuenta inicial creada, inicia la API y abre `http://127.0.0.1:8000/`.
El acceso al panel requiere iniciar sesión con `ADMIN_USERNAME` y la contraseña
ingresada durante el aprovisionamiento. El Administrador registra docentes
desde **Gestión de docentes** con DNI, apellidos, nombres, teléfono, correo y,
de forma opcional, cursos asignados (HU-A8). El usuario del docente es su DNI
y su contraseña inicial es igual al usuario (HU-A4); se guarda solo su hash y
el docente debe cambiarla al primer ingreso. El campo **Usuario** solo se
llena para conservar un usuario distinto en cuentas anteriores. Desde el
directorio puede modificar sus datos, restablecer su contraseña o
deshabilitar/habilitar su cuenta. Deshabilitar revoca su sesión y bloquea
nuevos accesos, pero conserva sus datos, cursos asignados e historial.

Las secciones **Sesión y asistencia** y **Análisis de notas** aparecen en la
vista Docente. La vista Administrador se concentra en ciclos, cursos,
matrícula, cuentas y gestión de docentes.

Al restablecer la contraseña de un docente, la contraseña temporal (aleatoria)
se muestra una sola vez al Administrador en la pantalla para copiarla y
compartirla por un canal privado. No se guarda en texto claro ni se registra
en logs. Si se cierra la ventana, debe generarse otra contraseña temporal. El
docente debe cambiarla al iniciar sesión; hasta hacerlo, el servidor bloquea
el resto de sus endpoints.

Al desplegar detrás de HTTPS, configura `AUTH_COOKIE_SECURE=true`. La sesión
se entrega en una cookie HTTP-only, SameSite Strict, con vencimiento de 12
horas; en la base solo se guarda el hash del token de sesión.
El administrador tiene acceso completo; el docente solo puede consultar y
gestionar los cursos asignados. El administrador administra esas asignaciones
en **Ciclos académicos → Cursos asignados**. El selector inferior permite
previsualizar la interfaz de Docente, pero no cambia la identidad ni sustituye
la autorización del servidor.

En el panel, **Ciclos académicos** es la sección para crear y consultar los
ciclos. Desde el Sprint 6 (HU-C3) el **docente** gestiona sus propios ciclos:
los registra (nombre, fecha de inicio y fecha de fin opcional), los modifica,
los deshabilita/habilita y los elimina. La eliminación definitiva solo
procede si el ciclo no tiene cursos asociados; si los tiene, debe
deshabilitarse, lo que conserva su histórico pero impide crear cursos nuevos
en él. Cada docente solo ve y modifica sus ciclos (y los de los cursos que
tiene asignados); el nombre es único por docente, así que dos docentes pueden
tener cada uno su "2026-II". El Administrador conserva el acceso completo.
API: `POST /cycles`, `PATCH /cycles/{id}`, `DELETE /cycles/{id}`, `GET /cycles`.
HU-C2: al crear o editar un ciclo, el docente elige universidad → facultad →
especialidad (solo se ofrecen las habilitadas) y cada ciclo muestra ese
contexto. HU-C4: en **Gestión de cursos** el docente registra sus cursos
(código, nombre, estado) dentro de sus ciclos y quedan asignados a él; el
código es único dentro del ciclo. Deshabilitar un curso conserva su histórico
pero no admite sesiones ni actividades nuevas; eliminarlo solo procede si no
tiene matrícula, sesiones, materiales, evaluaciones, grupos ni actividades.
En **Sesiones y asistencia** y **Matrícula de estudiantes** se puede
seleccionar el ciclo y el curso de trabajo; la selección se sincroniza con
**Curso activo** en la barra lateral. **Matrícula de estudiantes** está
separada de la configuración de ciclos: allí se puede crear el curso y luego
cargar la lista inicial (una
sola vez por curso asociado a un ciclo); la matrícula y edición individual
también están disponibles allí. En **Sesiones y asistencia** se muestran
los estudiantes activos para la clase. Después de ejecutar una
selección, el docente captura la nota (el campo oculta visualmente el valor)
y confirma la asistencia de cada seleccionado. La pestaña **Historial de
participación** muestra código del estudiante, nombre, nota, fecha/hora y asistencia.
El botón **Iniciar ronda** marca visualmente a todos los estudiantes como
participantes posibles en los checks de la columna **Presente**, sin cambiar la
asistencia registrada; esos checks determinan quién entra en la selección. El
botón **Reposición** permite incluir o excluir de rondas futuras a los últimos
seleccionados, también sin modificar la asistencia. Los cursos recientes se
recuerdan en el navegador; los datos del sistema quedan en la base PostgreSQL
configurada.
La pestaña **Trabajo en grupos**, junto a asistencia e historial de
participación, permite generar propuestas aleatorias indicando el máximo de
estudiantes por grupo, como un flujo separado de la configuración manual.
Primero se elige un método y solo se muestra su configuración. Las propuestas
se guardan por curso y se muestran en modo de solo lectura; las acciones
separadas permiten editar o eliminar. La edición permite renombrar grupos,
mover estudiantes y agregar grupos. Los estudiantes matriculados después de
guardar aparecen en un carril **Alumnos sin grupo** hasta que se asignen. Para
una distribución manual se elige la
cantidad de grupos; la pantalla muestra en vivo el reparto equilibrado y luego
permite reorganizar estudiantes arrastrándolos o mediante selectores, sin
limitar cuántos estudiantes se asignan a cada grupo. Antes de crear, guardar
cambios o eliminar una propuesta o grupo, el sistema solicita confirmación.
Los estudiantes pueden permanecer sin grupo; el servidor valida que cada
asignación pertenezca al curso y no se repita. El tamaño máximo solo se usa
para la generación aleatoria. Docentes solo acceden a grupos de sus cursos
asignados.
El selector de la esquina inferior izquierda permite previsualizar la interfaz
de Administrador o Docente; no cambia la identidad ni los permisos que valida
el servidor.

También se pueden probar los endpoints directamente:

```bash
# 1. Crear un curso
curl -X POST http://127.0.0.1:8000/courses \
  -H "Content-Type: application/json" \
  -d '{"name": "Cálculo II - Sección 4"}'

# 2. Matricular un estudiante (idempotente por external_ref)
curl -X POST http://127.0.0.1:8000/courses/1/students \
  -H "Content-Type: application/json" \
  -d '{"external_ref": "2024-0001", "display_name": "Ana Torres"}'

# 3. Ejecutar una selección real (present_student_ids son IDs devueltos en el paso 2)
curl -X POST http://127.0.0.1:8000/courses/1/sessions/select \
  -H "Content-Type: application/json" \
  -d '{"present_student_ids": [1,2,3,4,5], "k": 2, "method": "bayesian_fairness"}'

# 4. Ver el estado actual de un estudiante
curl http://127.0.0.1:8000/students/1/state

# 5. Ver su historial de eventos
curl http://127.0.0.1:8000/students/1/history

# 6. Métricas de equidad del curso completo
curl http://127.0.0.1:8000/courses/1/fairness-metrics
```

#### Referencia rápida de endpoints

|Método|Ruta|Qué hace|
|-|-|-|
|GET|`/health`|Chequeo de salud|
|POST|`/auth/login`|Iniciar sesión|
|GET|`/auth/me`|Consultar la cuenta autenticada|
|POST|`/auth/change-password`|Configurar una contraseña nueva, requerida después de un reset|
|POST|`/auth/logout`|Cerrar sesión|
|GET|`/student/courses`|Estudiante: listar solo sus cursos con matrícula activa|
|GET|`/student/courses/{course_id}/weeks`|Estudiante: consultar sesiones solo de un curso propio|
|GET|`/student/live-activity-history`|Estudiante: cacerías finalizadas de sus cursos, con solo sus puntos y puesto|
|GET|`/student/history`|Estudiante: fecha, pregunta, dificultad y solo notas publicadas de sus participaciones no anuladas|
|GET|`/student/evaluations`|Estudiante: consultar evaluaciones y feedback publicado|
|POST|`/student/review-requests`|Estudiante: solicitar revisión de una participación o resultado de evaluación propio publicado|
|GET|`/student/review-requests`|Estudiante: consultar sus solicitudes y estado|
|GET|`/courses/{course_id}/review-requests`|Docente del curso o administrador: listar solicitudes|
|PATCH|`/courses/{course_id}/review-requests/{request_id}`|Docente del curso o administrador: responder y cerrar la revisión, con ajuste opcional de nota (escala 0–5)|
|GET/POST|`/courses/{course_id}/evaluations`|Docente del curso o administrador: listar y crear exámenes u otras evaluaciones|
|GET|`/courses/{course_id}/evaluations/{evaluation_id}/students`|Listar alumnos del curso y sus resultados/feedback guardados|
|PATCH|`/courses/{course_id}/evaluations/{evaluation_id}/students/{student_id}`|Guardar nota opcional, feedback opcional y publicación individual|
|GET|`/methods`|Estrategias de selección disponibles|
|GET|`/admin/teachers`|Administrador: listar docentes y cursos asignados|
|POST|`/admin/teachers`|Administrador: registrar docente (DNI, apellidos, nombres; usuario = DNI y contraseña inicial = usuario) y, opcionalmente, asignar cursos|
|PUT|`/admin/teachers/{id}`|Administrador: modificar los datos de identificación y contacto del docente|
|PATCH|`/admin/teachers/{id}/status`|Administrador: habilitar o deshabilitar la cuenta sin borrar sus datos ni historial|
|PUT|`/admin/teachers/{id}/courses`|Administrador: reemplazar cursos asignados al docente|
|POST|`/admin/teachers/{id}/reset-password`|Administrador: generar una contraseña temporal de un solo vistazo|
|POST|`/cycles`|Crear un ciclo académico (con `specialty_id`, HU-C2)|
|GET|`/cycles`|Listar ciclos académicos|
|POST|`/courses`|Crear un curso con `code`, `name` y `cycle_id`; el docente lo crea en sus ciclos y queda asignado (HU-C4)|
|PATCH|`/courses/{id}`|Modificar código, nombre o estado del curso (HU-C4)|
|DELETE|`/courses/{id}`|Eliminar el curso si no tiene datos asociados (HU-C4)|
|GET|`/institutions`|Árbol universidad → facultades → especialidades (docente: solo habilitados)|
|POST/PATCH/DELETE|`/institutions/universities[/{id}]`|Administrador: gestionar universidades (HU-A5)|
|POST|`/institutions/universities/{id}/faculties`|Administrador: registrar facultad (HU-A6)|
|PATCH/DELETE|`/institutions/faculties/{id}`|Administrador: modificar, deshabilitar o eliminar facultad (HU-A6)|
|POST|`/institutions/faculties/{id}/specialties`|Administrador: registrar especialidad (HU-A7)|
|PATCH/DELETE|`/institutions/specialties/{id}`|Administrador: modificar, deshabilitar o eliminar especialidad (HU-A7)|
|GET/POST|`/courses/{id}/quick-activities`|Listar o preparar actividades rápidas del curso|
|GET|`/courses/{id}/live-ranking`|Rankings de Apertura/Clausura/total; estudiantes reciben solo sus puntos y puestos|
|POST|`/courses/{id}/quick-activities/{aid}/publish`|Publicar con código temporal (o extender su vigencia)|
|POST|`/courses/{id}/quick-activities/{aid}/close`|Cerrar la actividad|
|GET|`/courses/{id}/quick-activities/{aid}/responses`|**HU-Q3**: respuestas registradas por estudiante|
|POST|`/student/quick-activities/join`|**HU-Q5**: unirse con código (vigencia, pertenencia, envío único)|
|POST|`/student/quick-activities/{aid}/responses`|**HU-Q3**: registrar las respuestas del estudiante|
|GET|`/student/quick-activities/responses`|Estudiante: sus envíos|
|GET|`/courses/{id}/quick-activities/{aid}/results`|**HU-Q4**: resultados (participación, % de aciertos por pregunta y por estudiante, nivel de comprensión del grupo)|
|GET|`/courses/{id}/quick-activities/{aid}/qr.svg`|**HU-Q2**: QR del enlace de ingreso|
|GET|`/courses/{id}/quick-activities/{aid}/live`|Quiz en vivo: estado para la pantalla del docente|
|POST|`/courses/{id}/quick-activities/{aid}/live/advance`|Quiz en vivo: sala → pregunta → resultados → … → podio|
|GET|`/student/quick-activities/{aid}/live`|Quiz en vivo: estado para el celular del estudiante|
|POST|`/student/quick-activities/{aid}/live/answers`|Quiz en vivo: responder la pregunta en curso|
|GET|`/courses`|Listar cursos (HU-S1)|
|GET|`/courses/{course_id}/materials`|Listar materiales académicos del curso|
|POST|`/courses/{course_id}/materials`|Cargar PDF, PPTX, DOCX o XLSX y asociarlo al curso, tema y opcionalmente a una sesión|
|GET|`/courses/{course_id}/materials/{material_id}/content`|Descargar el archivo original|
|GET|`/courses/{course_id}/materials/{material_id}/text`|Consultar el texto extraído, disponible como fuente para funciones de IA|
|PUT|`/courses/{course_id}/materials/{material_id}`|Reemplazar el archivo y actualizar el texto extraído|
|DELETE|`/courses/{course_id}/materials/{material_id}`|Eliminar el material y su contenido|
|GET|`/courses/{course_id}/group-plans`|Listar propuestas de grupos guardadas|
|GET|`/courses/{course_id}/weekly-grades?cycle_id={cycle_id}`|Matriz de promedios semanales individuales y grupales para las 15 semanas|
|GET|`/courses/{course_id}/weekly-grades/details`|Detalle de participaciones individuales por estudiante y semana|
|GET|`/courses/{course_id}/weekly-group-grades/details`|Detalle de notas grupales por estudiante y semana|
|POST|`/courses/{course_id}/group-plans`|Generar un borrador aleatorio por tamaño máximo de grupo (no persiste)|
|POST|`/courses/{course_id}/group-plans/manual`|Generar un borrador equilibrado por cantidad de grupos (no persiste)|
|POST|`/courses/{course_id}/group-plans/confirm`|Confirmar y guardar el borrador después de editarlo|
|PUT|`/courses/{course_id}/group-plans/{plan_id}`|Editar y guardar una distribución manual|
|DELETE|`/courses/{course_id}/group-plans/{plan_id}`|Eliminar una propuesta de grupos|
|GET|`/courses/{id}`|Obtener un curso|
|POST|`/courses/{id}/students`|Matricular estudiante y crear cuenta con usuario y contraseña inicial iguales al código (hash; cambio obligatorio al ingresar)|
|POST|`/courses/{id}/students/import`|**HU-C1**: cargar la lista desde un Excel `.xlsx` (una vez por curso asociado a ciclo); crea o reutiliza cuentas con usuario/código inicial iguales y completa cuentas faltantes de matrículas existentes|
|GET|`/courses/{id}/students`|Listar estudiantes activos (`?include_inactive=true` incluye retirados)|
|PATCH|`/students/{id}`|**HU-C1**: editar datos, retirar o reincorporar|
|GET|`/students/{id}/state`|Estado bayesiano actual (alpha, beta, contadores)|
|GET|`/students/{id}/history`|Historial de eventos de selección|
|POST|`/courses/{id}/syllabus`|Registrar el tema previsto para una fecha (insumo de HU-S1)|
|GET|`/courses/{id}/syllabus`|Listar el sílabo del curso|
|GET|`/courses/{id}/class-sessions/proposal`|**HU-S1**: fecha y tema propuestos antes de iniciar|
|POST|`/courses/{id}/class-sessions`|**HU-S1**: iniciar sesión (tema confirmado/corregido) con asistencia inicial|
|GET|`/courses/{id}/class-sessions`|Listar sesiones del curso|
|GET|`/class-sessions/{id}`|Detalle de la sesión con su asistencia|
|PUT|`/class-sessions/{id}/attendance`|**HU-S2**: marcar/desmarcar asistencia|
|POST|`/courses/{id}/sessions/select`|**Ejecutar una selección real**. Sin `present_student_ids`, usa la asistencia de `class_session_id`|
|POST|`/courses/{id}/decision-runs/{run_id}/participations`|Guardar nota (0–5) y asistencia de los estudiantes seleccionados|
|GET|`/courses/{id}/participations`|Consultar el historial de notas y asistencia del curso|
|PATCH|`/courses/{id}/participations/{participation_id}/visibility`|Docente del curso o administrador: publicar/ocultar la nota de una participación|
|PATCH|`/courses/{id}/participations/{participation_id}/void`|Docente del curso o administrador: anular/restaurar una participación|
|GET|`/courses/{id}/fairness-metrics`|Gini / CV / std / cobertura del curso|

Las rutas funcionales requieren sesión autenticada. Para probar la API con
`curl`, conserva la cookie recibida al iniciar sesión:

```bash
curl -c cookies.txt -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"<CONTRASENA>"}'
curl -b cookies.txt http://127.0.0.1:8000/courses
```

### Estructura institucional (HU-A5, HU-A6, HU-A7)

Menú **Estructura institucional** (solo Administrador): registra universidades
y, dentro de cada una, facultades y especialidades. Cada elemento se puede
renombrar, deshabilitar/habilitar o eliminar. Deshabilitar lo da de baja sin
borrarlo: sus datos siguen visibles, pero ya no se ofrece al docente ni admite
elementos nuevos debajo. Eliminar solo procede si no tiene hijos.

### Migración del MVP 1 (tarea técnica del Sprint 6)

Al arrancar, `bootstrap.\_migrate\_mvp1\_institutional\_schema` pasa una sola
vez los datos anteriores al esquema universidad → facultad → especialidad →
ciclo → curso: los ciclos sin especialidad quedan en "Especialidad (migrada
del MVP 1)" y los cursos sin ciclo pasan al ciclo "Histórico MVP 1" (con fecha
de inicio igual a su primera sesión). No toca sesiones, participaciones ni
notas. El Administrador debe renombrar esa universidad, facultad y
especialidad con los datos reales desde **Estructura institucional**.

### Cacería en vivo (Sprint 7: HU-Q3 y HU-Q5)

Pestaña **Cacería en vivo** del curso (docente): prepara quizzes de preguntas
de opción múltiple con respuesta correcta, define los segundos por pregunta,
guárdalos como borrador y publícalos con un código de 6 caracteres válido por
N minutos. Se muestra el código y el enlace `/?actividad=CÓDIGO` (el que
codificará el QR de HU-Q2). **Resultados** lista las respuestas, puntajes y
ranking. La interfaz crea quizzes en vivo; las actividades antiguas de tipo
Test siguen disponibles en el historial.

Portal del estudiante → **Unirse a actividad** (HU-Q5): escribe el código o
abre el enlace; si no tenía sesión, se le pide iniciarla y luego entra directo
a la actividad. El servidor valida que el código exista (404) y esté vigente
(410 si venció o se cerró), que el estudiante tenga matrícula activa en el
curso (403) y que no haya respondido ya, salvo que el docente marque
"Permitir más de un envío" (409). Las respuestas se registran asociadas a la
cuenta y a la matrícula del estudiante (HU-Q3) y la restricción única
(actividad, matrícula, intento) evita duplicados por envíos simultáneos.

La generación con IA (HU-Q1) solo debe enviar sus preguntas a
`POST /courses/{id}/quick-activities` con el mismo formato.

El **Quiz en vivo** (tipo Kahoot/Quizizz) presenta una pregunta a la vez con
cuenta regresiva y "X de Y respondieron". Al publicar se abre la **pantalla en
vivo** para proyectar: sala de espera con el código, el QR y los participantes
→ preguntas → resultados (respuesta correcta, distribución de alternativas y
ranking) → podio final. La pregunta se cierra sola al acabarse el tiempo o
cuando el docente la cierra. En el celular, el estudiante toca una alternativa
y, al cerrarse la pregunta, ve si acertó, sus puntos y su puesto. Un acierto
vale hasta 1000 puntos y baja hasta 500 según el tiempo que tardó; el reloj del
servidor es la referencia. La sincronización es por consultas cortas (pantalla
del docente cada 1 s, celulares cada 1,5 s), sin WebSockets. Conviene probarla
en Render con un curso completo antes de usarla en clase. El podio muestra
hasta tres estudiantes con puntaje positivo; si nadie acertó, lo indica sin
presentar ganadores con 0 puntos. Debajo muestra al resto de participantes en
una lista con desplazamiento, incluyendo aciertos, desaciertos, preguntas sin
responder y puntaje.

**Cacería en Wayground.** Es una modalidad aparte: el docente guarda un enlace
HTTPS de `wayground.com` (o un enlace legado de `quizizz.com`) y la fecha real
de la sesión; el enlace se abre en una pestaña independiente para iniciar la
actividad y mostrar su código/QR. En Wayground, los participantes deben usar
su código universitario como nombre. Al finalizar, se importa el reporte
`.xlsx` o `.csv`; el importador reconoce la hoja **Participant Data** y el
campo **Player Name** del reporte real. Cuando existe **Score**, ese es el valor
que se suma al ranking; **Points** y **Total Points** se conservan aparte como
métrica de respuestas/puntos posibles. También se conservan puesto, nombres,
accuracy, preguntas intentadas, aciertos, errores, preguntas sin calificar,
tiempo, inicio, info y adaptaciones cuando el reporte los incluye. Los reportes
se previsualizan y los códigos que no coinciden exactamente, los duplicados y
las asignaciones deben revisarse manualmente. El docente ve las filas y
puntajes antes de **Cargar resultados**. La carga es atómica y no se puede
duplicar; los puntos confirmados se agregan al ranking acumulado y al periodo
según la fecha seleccionada. No se consulta una API privada de Wayground.

La [documentación oficial de reportes de Wayground](https://help.wayground.com/support/solutions/articles/158000404058-reports-on-wayground)
describe la pestaña **Participants** con accuracy, puntos/score y conteos de
respuestas correctas e incorrectas, y la descarga de reportes. No publica una
especificación estable de nombres de columnas/formatos de exportación; el
importador se contrastó además con un reporte `.xlsx` real y mantiene alias
alternativos, exigiendo revisión cuando no puede asociar estudiantes
automáticamente.

Al finalizar, la presentación animada sincroniza su inicio usando el instante
UTC de cierre devuelto por el servidor. El celular recibe únicamente la
posición y el número de alternativas; sus botones de respuesta son rojo, azul,
amarillo y verde, mientras que el enunciado y las alternativas completas solo
se envían a la pantalla docente. La pantalla final usa un lobo vectorial SVG
articulado (carrera, patas, cola, cabeza y cuerpo animados) frente a un paisaje
nocturno en capas; la secuencia se sincroniza con el cierre del servidor e
incluye luz, partículas, marcas de garras, revelado escalonado del top 3 y un
botón que reproduce una grabación de aullidos de lobo (el navegador requiere
una acción del usuario para audio). El fragmento de siete segundos es una obra
de dominio público del U.S. Fish and Wildlife Service, disponible en
[Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Wolf_howls.ogg).
La animación se implementa con SVG/CSS nativos, sin dependencias adicionales.

El envío de resultados por correo está desactivado por defecto. Para habilitar
el SMTP seguro configura `LIVE_RESULTS_EMAILS_ENABLED=true`, `SMTP_HOST`,
`SMTP_PORT`, `SMTP_USERNAME` y `SMTP_PASSWORD` en el entorno del servidor. El
remitente es **Lobo Feroz <loboferez.notificaciones@gmail.com>**; para Gmail
usa una contraseña de aplicación, no la contraseña normal. Al cerrar un quiz,
reciben correo todas las matrículas activas del curso con email registrado,
incluidas las personas que no respondieron: su puntaje será 0 y el mensaje las
animará a participar en la próxima cacería. Las preguntas sin respuesta se
indican en el detalle. El resultado se reclama una sola vez para evitar
duplicados. Si faltan credenciales, el envío no se habilita. Las pruebas usan
SMTP simulado y bases SQLite temporales; nunca envían mensajes reales.

**Resultados (HU-Q4).** El botón **Resultados** de cada actividad muestra un
resumen para conocer el nivel de comprensión del grupo: participación (quienes
respondieron sobre los matriculados activos), promedio de aciertos del grupo
con su nivel (alto ≥ 75 %, medio 50–74 %, bajo < 50 %, criterio provisional
del equipo), la pregunta con menos aciertos, la distribución de respuestas y
el % de aciertos de cada pregunta, y los aciertos de cada estudiante. Los
porcentajes se calculan sobre quienes participaron; en el quiz en vivo, no
responder a tiempo cuenta como no acertar. Solo se califican las preguntas de
opción múltiple con alternativa correcta. Las abiertas se listan para leerlas,
sin nota, hasta que exista la calificación con IA (HU-E2/HU-E3). Si un test
admitía reenvíos, cuenta el último envío. "Respuestas por estudiante" muestra
el detalle de HU-Q3.

**Rankings de Cacería en vivo – Lobo Feroz.** El panel independiente está
disponible para docentes y estudiantes, con acceso validado por curso. Para
cada quiz, su fecha de finalización determina la semana académica, contada en
bloques de siete días desde el inicio del ciclo (hora local de Lima). El
docente puede consultar tres tablas completas:

* **Apertura:** quizzes finalizados en las semanas 1–7.
* **Clausura:** quizzes finalizados desde la semana 9 hasta la última semana
  del ciclo (15 si no se configuró fecha de fin).
* **Acumulado total:** todos los quizzes en vivo finalizados, incluidos los
  de la semana 8.

La semana 8 es el examen parcial y no se suma a Apertura ni Clausura. El
estudiante recibe solo sus puntos y puestos de Apertura, Clausura y Total;
nunca recibe los nombres ni puntuaciones de sus compañeros. Antes de iniciar
la Clausura, ese periodo aparece como pendiente; durante la semana 8 se muestra
además el aviso del examen parcial. El panel se recalcula al abrirse y cada 10
segundos, sin persistir totales. En cada ranking se suma el último
intento de cada estudiante por quiz, y se incluyen con 0 puntos las matrículas
activas que no participaron. Los empates se resuelven con un orden
pseudoaleatorio estable por curso y periodo, para que las posiciones no cambien
en cada actualización y no dependan del apellido. Sin fecha de
inicio de ciclo, Apertura/Clausura del estudiante aparecen pendientes; su
Acumulado total sigue disponible.

**Código QR (HU-Q2).** Al publicar, la actividad muestra un QR (generado en el
servidor con `segno`, `GET /courses/{id}/quick-activities/{aid}/qr.svg`) con
el enlace `https://<app>/?actividad=CÓDIGO`. Detrás del proxy de Render se usa
`X-Forwarded-Proto` para que el enlace sea `https`; si hiciera falta fijarlo,
configura `PUBLIC_BASE_URL`. El estudiante puede: (1) escanearlo con la cámara
de su celular, que abre el enlace, o (2) usar **Escanear QR con la cámara**
dentro del portal. La segunda opción usa `getUserMedia` (requiere HTTPS o
localhost) y decodifica con `BarcodeDetector` cuando el navegador lo trae, o
con jsQR (Apache-2.0, copia local en `src/api/static/vendor/`) en Safari para
iOS y Firefox. En ambos casos el ingreso pasa por las mismas validaciones de
HU-Q5.

### Material académico (HU-M1)

La sección **Material académico** del curso permite cargar, consultar,
descargar, reemplazar y eliminar documentos `.pptx`, `.docx`, `.xlsx` y
`.pdf` de hasta 10 MB. El material queda asociado al curso y puede llevar
un tema y una sesión opcionales. Al cargar o reemplazar un archivo, el
sistema extrae su texto para dejarlo disponible en el endpoint `/text`;
la generación de preguntas con IA corresponde a HU-M4 y no forma parte de
HU-M1.

Los archivos originales y su texto extraído se guardan en una tabla nueva
de PostgreSQL, no en el disco efímero del servicio web de Render. Esto
mantiene los documentos entre reinicios y redeploys sin agregar otro
proveedor de almacenamiento. Por ello, los documentos cuentan dentro del
espacio disponible de la base de datos. No se admiten documentos cifrados,
archivos dañados ni documentos Office con contenido descomprimido mayor a
50 MB; los PDF están limitados a 500 páginas y el texto extraído a 500 000
caracteres.

#### Sprint 1: lista por Excel, sesiones y asistencia

```bash
# HU-C1: cargar la lista (.xlsx con columnas "codigo" y "nombre")
curl -X POST http://127.0.0.1:8000/courses/1/students/import \
  -F "file=@lista.xlsx;type=application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# HU-S1: ver la propuesta de fecha/tema e iniciar la sesión
curl "http://127.0.0.1:8000/courses/1/class-sessions/proposal"
curl -X POST http://127.0.0.1:8000/courses/1/class-sessions \
  -H "Content-Type: application/json" -d '{"topic": "Límites y continuidad"}'

# HU-S2: marcar ausente a un estudiante y seleccionar solo entre los presentes
curl -X PUT http://127.0.0.1:8000/class-sessions/1/attendance \
  -H "Content-Type: application/json" \
  -d '{"attendance": [{"student_id": 3, "present": false}]}'
curl -X POST http://127.0.0.1:8000/courses/1/sessions/select \
  -H "Content-Type: application/json" \
  -d '{"class_session_id": 1, "k": 2, "method": "bayesian_fairness"}'
```

Reglas del Excel: el sistema busca el encabezado en las filas, sin asumir
un número fijo, y reconoce `codigo`/`matricula` y `nombre`/`alumno`/
`apellidos y nombres` (sin importar mayúsculas ni tildes). Las columnas
`telefono`/`celular` y `correo`/`email` son opcionales; si una importación
de un curso histórico no trae esos campos, conserva el contacto que ya estaba registrado. Antes del
encabezado debe aparecer el código o el nombre del curso, por ejemplo en el
título del archivo; el código/nombre se valida como contexto y el `course_id`
de la ruta HTTP determina a qué curso se asocian los estudiantes. Así se
pueden importar listas de distintos cursos usando el mismo endpoint. Si falta
una columna obligatoria, el contexto del curso o el archivo no es `.xlsx`, se responde
400 y no se guarda nada. Si solo algunas filas son inválidas (sin nombre,
código repetido…), las válidas se guardan y las inválidas se devuelven con
su número de fila original. En cursos históricos sin ciclo, volver a cargar
el archivo sigue siendo idempotente: actualiza nombres y contactos presentes,
reactiva retirados y no duplica. En cursos asociados a un ciclo, una importación
con filas válidas bloquea otra carga Excel para ese curso; el resto de cambios
de matrícula se hace individualmente. La edición
manual permite corregir nombre, código, teléfono y correo; los campos de
contacto pueden dejarse vacíos.

Decisiones del Sprint 1: al iniciar una sesión todos los estudiantes activos
quedan presentes por defecto (el docente desmarca a los ausentes); retirar
a un estudiante lo oculta pero conserva su historial; el sílabo se registra
por fecha con `POST /courses/{id}/syllabus` (la carga masiva queda fuera de
este sprint).

### 3.4. Correr el modo simulación (investigación / benchmark)

```bash
python scripts/run_experiment.py
# o con parámetros distintos a config/default.yaml:
python scripts/run_experiment.py --n-trials 500 --n-classes 30 --n-students 40
```

Genera `outputs/resultados_completos.csv`, `outputs/resumen_metricas_finales.csv`
y gráficos comparativos (`outputs/evolucion_*.png`, `outputs/boxplot_final_*.png`).

\---

## 4\. Concurrencia y elección de base de datos

La API usa **PostgreSQL por defecto** para el trabajo compartido del MVP.
Configura `DATABASE\_URL` (ver `.env.example`) con usuario, contraseña y
host de tu instancia. Para tests y desarrollo aislado, SQLite sigue
disponible configurando, por ejemplo, `DATABASE\_URL=sqlite:///./local.db`;
las pruebas de API ya usan bases SQLite temporales.

```
DATABASE\_URL=postgresql+psycopg://usuario:password@host:5432/basededatos
```

La URL de conexión usa el esquema `postgresql+psycopg`, el host, el puerto
(5432 por defecto) y el nombre de la base de datos. No es necesario modificar
`src/repositories/sqlalchemy/` al cambiar de servidor.

**¿Por qué PostgreSQL para producción real?** `get\_candidates\_for\_update`
usa `SELECT ... FOR UPDATE` para tomar un bloqueo de escritura sobre las
filas de `student\_state` involucradas en una decisión, hasta que la
transacción hace commit o rollback. En PostgreSQL (y MySQL/InnoDB) esto
es un bloqueo **por fila**: dos decisiones sobre estudiantes distintos no
se bloquean entre sí. SQLite no soporta bloqueo por fila — serializa
toda la base de datos a nivel de archivo en cuanto alguien escribe — así
que `with\_for\_update()` ahí es un no-op inofensivo y la seguridad ante
concurrencia se mantiene, pero de forma más burda (todo el archivo, no
solo las filas relevantes). Para un sistema con muchos cursos/decisiones
simultáneas, esa diferencia sí importa.

La combinación de bloqueo de lectura + `UPDATE ... SET x = x + delta`
(en vez de "leer en Python, sumar, escribir") es lo que evita el
**lost update**: sin esto, dos decisiones concurrentes sobre el mismo
estudiante podrían leer el mismo `alpha` "viejo" y una de las dos
escrituras pisaría a la otra silenciosamente. `tests/test\_concurrency.py`
lo demuestra con 8 threads compitiendo por los mismos 10 estudiantes: al
final, la suma de `n\_present` y `n\_selected` de todos los estudiantes
cuadra exactamente con lo esperado — ninguna actualización se perdió.

\---

## 5\. Despliegue (Render)

`render.yaml` está listo. Deploy manual, en cinco pasos:

1. Subí el código a GitHub.
2. En Render: **New → Blueprint**, apuntá al repo. Render lee `render.yaml`
   y crea el web service y el Postgres.
3. esperá el deploy. Cuando termine, abrí `https://<nombre>.onrender.com`.
4. Verificá contra PostgreSQL (ver más abajo).
5. Listo: `/docs` tiene la documentación interactiva de la API.

**Por qué PostgreSQL y no SQLite en el despliegue.** El plan `free` de Render
monta el sistema de archivos como efímero: cada deploy, cada reinicio y cada
cambio de máquina borra el archivo SQLite. Con el curso y las participaciones
dentro, eso es perder todos los datos. El Postgres del plan `free` (100 MB)
alcanza de sobra para una cátedra.

**Verificación tras el deploy.** Los tests del proyecto corren todos sobre
SQLite, y hay diferencias entre motores que solo aparecen al ejecutar. Para
cubrir las que importan:

```bash
# desde Render Shell, o desde tu máquina con la Internal Database URL
python scripts/check_postgres.py
```

Comprueba los tres puntos donde SQLite miente: índices parciales (la sintaxis
`WHERE anulada = false` es de Postgres; la de SQLite es `= 0`), `DateTime` con
timezone (Postgres devuelve datetimes con `tzinfo`, SQLite devuelve naive) y
booleanos. **No lo ejecutes si no hay URL de Postgres: el script sale con
código 2 y lo dice, en vez de dar un "OK" sin haber comprobado nada.**

---

## 6\. Configuración del tiempo de exposición

En **Sesiones y asistencia**, la vista Docente muestra el panel **Tiempo de
exposición** para el curso activo. Permite guardar un tiempo mínimo y máximo,
expresados en minutos, entre 1 y 240. El mínimo no puede superar al máximo.
Los valores iniciales son 1 y 5 minutos.

La configuración se consulta y actualiza mediante:

* `GET /courses/{course_id}/exposure-time-settings`
* `PUT /courses/{course_id}/exposure-time-settings`

La configuración se guarda por curso en `exposure_time_settings`, por lo que
cada curso puede utilizar límites diferentes.

Al elegir **Grupo expositor** en una ronda, se puede seleccionar una propuesta
guardada y, opcionalmente, sortear el orden de sus integrantes. El cronómetro
usa los límites del curso: el semáforo está en verde mientras la exposición
está dentro del tiempo, cambia a amarillo al alcanzar el 80 % del máximo y a
rojo al agotarlo. El tiempo mínimo se informa por separado para no confundirlo
con una alerta de cierre. Emite un tono prolongado y moderado al 80 % y una
alarma de tonos alternos, más fuerte y marcada, al llegar al máximo. El reloj
se puede pausar, reanudar o reiniciar.
Este flujo aún no guarda la duración real de cada exposición en el historial.

## 7\. De aquí a producción real: qué falta

Este proyecto es un backend funcionalmente completo y probado, pero
antes de exponerlo a usuarios reales en internet, considera agregar:

* **Migraciones de esquema (Alembic):** hoy `scripts/init\_db.py` usa
`Base.metadata.create\_all(...)`, que crea tablas que faltan pero no
sabe migrar cambios sobre una base con datos reales (agregar una
columna, por ejemplo). Como parche mínimo, `bootstrap.py` agrega
al arrancar las columnas nuevas del Sprint 1 (`students.active`,
`class_sessions.session_date`/`topic`) a bases anteriores; cualquier
cambio futuro debería pasar a Alembic. Alembic es la herramienta estándar de
SQLAlchemy para esto.
* **Autenticación/autorización:** la API no valida identidades ni roles.
El selector Profesor/Administrador del panel solo cambia el rol visible
localmente; no concede permisos de seguridad. No expongas la API a internet
sin añadir autenticación real.
* **Paginación:** `GET /courses/{id}/students` y `/students/{id}/history`
devuelven todo de una vez; con cursos grandes o historiales largos
convendría paginar.
* **Rate limiting / validación de tamaño de curso:** para proteger el
servicio de solicitudes de `k` o `present\_student\_ids` absurdamente
grandes.
* **Observabilidad:** hoy solo hay logging básico vía el `EventBus`
(`logging\_subscriber`); en producción real conviene métricas
(Prometheus/Grafana) y tracing distribuido si el sistema crece.
* **Índices de base de datos** explícitos sobre columnas de búsqueda
frecuente (`selection\_events.student\_id`, `students.course\_id`) si el
volumen de datos crece mucho — hoy dependen de las claves foráneas por
defecto del motor.

Ninguno de estos puntos cambia la arquitectura (capas, patrones,
contratos) descrita en este README: son extensiones sobre la misma base.

\---

## 8\. Estructura completa del proyecto

```
seleccion\_bayesiana/
├── README.md                          Este archivo
├── requirements.txt                   Dependencias Python
├── .env.example                       Variables de entorno de ejemplo
├── conftest.py                        Hace `src` importable para pytest
├── config/
│   └── default.yaml                   Configuración (BD, hiperparámetros, experimento)
├── src/
│   ├── domain/                        Entidades y value objects (sin dependencias externas)
│   │   ├── entities.py                Course, Student, StudentState, ClassSession, DecisionRun
│   │   ├── value\_objects.py           Candidate, PosteriorUpdate, DecisionResult (el "idioma común")
│   │   └── events.py                  DecisionRunCompleted + EventBus (Observer, opcional)
│   ├── strategies/                    Algoritmos de selección (Strategy) + registro (Factory)
│   │   ├── base.py                    BaseSelector (interfaz)
│   │   ├── roulette.py                Nivel 1: selección uniforme
│   │   ├── weighted\_softmax.py        Nivel 2: ponderado por historial
│   │   ├── bayesian\_fairness.py       Nivel 3: Thompson Sampling invertido (el algoritmo central)
│   │   └── registry.py                SelectorRegistry (Factory/Registry dinámico)
│   ├── repositories/                  Persistencia (Repository + Unit of Work)
│   │   ├── interfaces.py              Contratos abstractos (ningún detalle de BD aquí)
│   │   ├── sqlalchemy/                Implementación real (SQLite/PostgreSQL)
│   │   │   ├── models.py              Modelos ORM
│   │   │   ├── repository\_impl.py     Repos concretos + bloqueo/actualización atómica
│   │   │   └── unit\_of\_work.py        Transacción real
│   │   └── in\_memory/                 Implementación en memoria (simulación y tests)
│   │       ├── repository\_impl.py     Repos respaldados por diccionarios + lock
│   │       └── unit\_of\_work.py        "Transacción" in-memory
│   ├── services/                      Casos de uso (orquestan strategies + repositories)
│   │   ├── selection\_service.py       EL caso de uso central — leer esto con cuidado
│   │   ├── roster\_import.py           Lee y valida el Excel de estudiantes (HU-C1, sin BD)
│   │   ├── roster\_service.py          Importar lista, editar/retirar estudiantes (HU-C1)
│   │   ├── session\_service.py         Iniciar sesión, tema propuesto, asistencia (HU-S1, HU-S2)
│   │   ├── errors.py                  Errores de dominio de los servicios
│   │   ├── fairness\_service.py        Métricas de equidad de solo lectura
│   │   └── bootstrap.py               Composition root (arma todo el sistema)
│   ├── metrics/
│   │   └── fairness\_metrics.py        Gini, CV, std, cobertura (sin cambios de diseño)
│   ├── api/                           Capa HTTP (FastAPI)
│   │   ├── main.py                    Endpoints
│   │   ├── schemas.py                 Modelos Pydantic de request/response
│   │   ├── dependencies.py            Inyección de dependencias de FastAPI
│   │   └── static/                    Panel web servido por FastAPI
│   │       ├── index.html              Interfaz del sistema
│   │       ├── styles.css              Estilos responsive
│   │       └── app.js                  Integración con la API
│   ├── simulation/                    Modo investigación (Monte Carlo), sobre las mismas piezas
│   │   ├── engine.py                  Un trial completo, vía SelectionService + repos in-memory
│   │   └── experiment\_runner.py       Orquesta múltiples trials -> DataFrame
│   └── visualization/
│       └── plots.py                   Gráficos comparativos (solo simulación)
├── scripts/
│   ├── init\_db.py                     Crea el esquema de base de datos
│   ├── run\_api.py                     Levanta la API con uvicorn
│   └── run\_experiment.py              CLI del experimento Monte Carlo
└── tests/
    ├── test\_strategies.py             Estrategias + registro, en aislamiento
    ├── test\_metrics.py                Métricas de equidad
    ├── test\_selection\_service.py      El caso de uso central, sobre repos in-memory
    ├── test\_concurrency.py            Prueba de concurrencia (no lost updates)
    ├── test\_roster\_import.py          Parser del Excel (HU-C1)
    ├── test\_roster\_service.py         Importar/editar lista sobre repos in-memory (HU-C1)
    ├── test\_session\_service.py        Sesiones, asistencia y selección por asistencia (HU-S1/S2)
    └── test\_api.py                    Integración HTTP completa, contra SQLite temporal
```
