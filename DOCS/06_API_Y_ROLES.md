# API, roles y cuentas

## 1. Roles

| Rol | Alcance |
|---|---|
| `administrador` | Todas las funciones de gestión: institución, ciclos, cursos, docentes, cuentas y datos de los cursos |
| `docente` | Sus ciclos y los cursos que tiene asignados. No accede a los de otros docentes |
| `estudiante` | Sus cursos, su historial, sus evaluaciones publicadas y las actividades en las que participa |

No existe un registro público. El administrador crea a los docentes; el docente o el administrador matricula a los estudiantes.

| Cuenta | Usuario | Contraseña inicial |
|---|---|---|
| Administrador | `ADMIN_USERNAME` | `ADMIN_PASSWORD` |
| Docente | DNI | Aleatoria, con 72 horas de vigencia. Se muestra una vez |
| Estudiante | Código | Igual al código, por decisión del responsable del proyecto |

Los docentes y los estudiantes deben cambiar la contraseña en el primer ingreso. Hasta entonces, el servidor rechaza las demás operaciones.

## 2. Uso de la API

- La autenticación utiliza la cookie `aula_session`. No se emplean tokens en cabeceras.
- Los cuerpos se envían en JSON, salvo las cargas de archivos (`multipart/form-data`, campo `file`).
- Las escrituras enviadas desde otro origen se rechazan con el código 403.
- La descripción OpenAPI, en `/openapi.json`, está disponible solo con `APP_ENV=development` y con la sesión iniciada.

Ejemplo:

```bash
B=http://127.0.0.1:8000
curl -s -c galletas.txt $B/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"una-clave-de-8-o-mas"}'
curl -s -b galletas.txt $B/cycles -H 'Content-Type: application/json' \
  -d '{"name":"2027-I","starts_on":"2027-03-15"}'
curl -s -b galletas.txt $B/courses -H 'Content-Type: application/json' \
  -d '{"name":"Cálculo II","code":"MA124","cycle_id":1}'
curl -s -b galletas.txt $B/courses
```

| Código | Significado |
|---|---|
| 401 | Sin sesión o con sesión vencida |
| 403 | Sin permiso, origen no admitido o cambio de contraseña pendiente |
| 404 | Recurso inexistente |
| 409 | Conflicto con el estado actual o con otra operación |
| 410 | Actividad vencida o cerrada |
| 413 | Petición o archivo de tamaño excesivo |
| 422 | Datos con formato no válido |
| 429 | Límite de intentos. `Retry-After` indica la espera |

## 3. Rutas

La lista contiene 108 operaciones y procede del código. El acceso se comprueba en `tests/test_autorizacion_matriz.py`.

### Infraestructura

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/` | Público |
| GET | `/health` | Público |
| GET | `/ready` | Público |
| GET | `/methods` | Sesión iniciada |

### Autenticación

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/auth/login` | Público |
| GET | `/auth/me` | Sesión iniciada |
| POST | `/auth/change-password` | Sesión iniciada |
| POST | `/auth/logout` | Sesión iniciada |

### Ciclos

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/cycles` | Administrador y docente |
| PATCH | `/cycles/{cycle_id}` | Administrador y docente propietario del ciclo |
| DELETE | `/cycles/{cycle_id}` | Administrador y docente propietario del ciclo |
| GET | `/cycles` | Sesión iniciada; ciclos propios |

### Estudiantes

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/student/courses` | Estudiante |
| GET | `/student/courses/{course_id}/weeks` | Estudiante |
| GET | `/student/history` | Estudiante |
| GET | `/student/live-activity-history` | Estudiante |
| GET | `/student/evaluations` | Estudiante |
| POST | `/student/review-requests` | Estudiante |
| GET | `/student/review-requests` | Estudiante |
| POST | `/courses/{course_id}/students` | Administrador y docente del curso |
| POST | `/courses/{course_id}/students/import` | Administrador y docente del curso |
| GET | `/courses/{course_id}/students` | Administrador y docente del curso |
| PATCH | `/students/{student_id}` | Administrador y docente del curso |
| POST | `/students/{student_id}/reset-password` | Administrador y docente del curso |
| GET | `/students/{student_id}/state` | Administrador y docente del curso |
| GET | `/students/{student_id}/history` | Administrador y docente del curso |

### Evaluaciones

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/courses/{course_id}/evaluations` | Administrador y docente del curso |
| POST | `/courses/{course_id}/evaluations` | Administrador y docente del curso |
| GET | `/courses/{course_id}/evaluations/{evaluation_id}/students` | Administrador y docente del curso |
| PATCH | `/courses/{course_id}/evaluations/{evaluation_id}/students/{student_id}` | Administrador y docente del curso |

### Participación

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/courses/{course_id}/review-requests` | Administrador y docente del curso |
| PATCH | `/courses/{course_id}/review-requests/{request_id}` | Administrador y docente del curso |
| POST | `/courses/{course_id}/decision-runs/{decision_run_id}/participations` | Administrador y docente del curso |
| GET | `/courses/{course_id}/participations` | Administrador y docente del curso |
| PATCH | `/courses/{course_id}/participations/{participation_id}/visibility` | Administrador y docente del curso |
| PATCH | `/courses/{course_id}/participations/{participation_id}/comment` | Administrador y docente del curso |
| PATCH | `/courses/{course_id}/participations/{participation_id}/void` | Administrador y docente del curso |

### Administración

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/admin/teachers` | Administrador |
| GET | `/admin/students` | Administrador |
| POST | `/admin/students` | Administrador |
| POST | `/admin/students/{student_id}/reset-password` | Administrador |
| POST | `/admin/teachers` | Administrador |
| PUT | `/admin/teachers/{teacher_id}` | Administrador |
| PATCH | `/admin/teachers/{teacher_id}/status` | Administrador |
| POST | `/admin/teachers/{teacher_id}/reset-password` | Administrador |
| PUT | `/admin/teachers/{teacher_id}/courses` | Administrador |

### Cursos

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/courses` | Administrador y docente propietario del ciclo |
| PATCH | `/courses/{course_id}` | Administrador y docente del curso |
| DELETE | `/courses/{course_id}` | Administrador y docente del curso |
| GET | `/courses` | Administrador y docente; cursos propios |
| GET | `/courses/{course_id}` | Administrador y docente del curso |

### Material académico

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/courses/{course_id}/materials` | Administrador y docente del curso |
| POST | `/courses/{course_id}/materials` | Administrador y docente del curso |
| GET | `/courses/{course_id}/materials/{material_id}/content` | Administrador y docente del curso |
| GET | `/courses/{course_id}/materials/{material_id}/text` | Administrador y docente del curso |
| PUT | `/courses/{course_id}/materials/{material_id}` | Administrador y docente del curso |
| DELETE | `/courses/{course_id}/materials/{material_id}` | Administrador y docente del curso |

### Cacería en Wayground

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/courses/{course_id}/wayground-activities` | Administrador y docente del curso |
| GET | `/courses/{course_id}/wayground-activities` | Administrador y docente del curso |
| POST | `/courses/{course_id}/wayground-activities/{activity_id}/preview` | Administrador y docente del curso |
| POST | `/courses/{course_id}/wayground-activities/{activity_id}/results` | Administrador y docente del curso |
| GET | `/courses/{course_id}/wayground-activities/{activity_id}/results` | Administrador y docente del curso |

El estudiante no usa estas rutas: ve el resultado en su historial de cacerías (`GET /student/live-activity-history`) y en el ranking acumulado del curso.

### Sesiones

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/courses/{course_id}/syllabus` | Administrador y docente del curso |
| GET | `/courses/{course_id}/syllabus` | Administrador y docente del curso |
| GET | `/courses/{course_id}/class-sessions/proposal` | Administrador y docente del curso |
| GET | `/courses/{course_id}/exposure-time-settings` | Administrador y docente del curso |
| PUT | `/courses/{course_id}/exposure-time-settings` | Administrador y docente del curso |
| POST | `/courses/{course_id}/class-sessions` | Administrador y docente del curso |
| GET | `/courses/{course_id}/class-sessions` | Administrador y docente del curso |
| GET | `/class-sessions/{class_session_id}` | Administrador y docente del curso |
| PUT | `/class-sessions/{class_session_id}/attendance` | Administrador y docente del curso |

### Selección

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/courses/{course_id}/sessions/select` | Administrador y docente del curso |

### Análisis académico

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/courses/{course_id}/grade-audit` | Administrador y docente del curso |
| GET | `/courses/{course_id}/weekly-grades` | Administrador y docente del curso |
| GET | `/courses/{course_id}/weekly-grades/details` | Administrador y docente del curso |
| GET | `/courses/{course_id}/weekly-group-grades/details` | Administrador y docente del curso |

### Exposiciones

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/courses/{course_id}/group-expositions` | Administrador y docente del curso |
| PUT | `/courses/{course_id}/group-expositions/{exposition_id}` | Administrador y docente del curso |
| GET | `/courses/{course_id}/group-expositions` | Administrador y docente del curso |
| GET | `/courses/{course_id}/group-expositions/{exposition_id}` | Administrador y docente del curso |

### Grupos

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/courses/{course_id}/group-plans` | Administrador y docente del curso |
| POST | `/courses/{course_id}/group-plans` | Administrador y docente del curso |
| POST | `/courses/{course_id}/group-plans/manual` | Administrador y docente del curso |
| POST | `/courses/{course_id}/group-plans/confirm` | Administrador y docente del curso |
| PUT | `/courses/{course_id}/group-plans/{plan_id}` | Administrador y docente del curso |
| DELETE | `/courses/{course_id}/group-plans/{plan_id}` | Administrador y docente del curso |

### Métricas

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/courses/{course_id}/fairness-metrics` | Administrador y docente del curso |

### Institución

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/institutions` | Administrador y docente |
| POST | `/institutions/universities` | Administrador |
| PATCH | `/institutions/universities/{university_id}` | Administrador |
| DELETE | `/institutions/universities/{university_id}` | Administrador |
| POST | `/institutions/universities/{university_id}/faculties` | Administrador |
| PATCH | `/institutions/faculties/{faculty_id}` | Administrador |
| DELETE | `/institutions/faculties/{faculty_id}` | Administrador |
| POST | `/institutions/faculties/{faculty_id}/specialties` | Administrador |
| PATCH | `/institutions/specialties/{specialty_id}` | Administrador |
| DELETE | `/institutions/specialties/{specialty_id}` | Administrador |

### Actividades rápidas

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/courses/{course_id}/quick-activities` | Administrador y docente del curso |
| GET | `/courses/{course_id}/quick-activities` | Administrador y docente del curso |
| GET | `/courses/{course_id}/quick-activities/{activity_id}` | Administrador y docente del curso |
| POST | `/courses/{course_id}/quick-activities/{activity_id}/publish` | Administrador y docente del curso |
| POST | `/courses/{course_id}/quick-activities/{activity_id}/close` | Administrador y docente del curso |
| GET | `/courses/{course_id}/quick-activities/{activity_id}/responses` | Administrador y docente del curso |
| GET | `/courses/{course_id}/quick-activities/{activity_id}/results` | Administrador y docente del curso |
| POST | `/student/quick-activities/join` | Estudiante |
| POST | `/student/quick-activities/{activity_id}/responses` | Estudiante |
| GET | `/student/quick-activities/responses` | Estudiante |
| GET | `/courses/{course_id}/quick-activities/{activity_id}/qr.svg` | Administrador y docente del curso |
| GET | `/courses/{course_id}/live-ranking` | Administrador, docente del curso y estudiante matriculado |
| GET | `/courses/{course_id}/quick-activities/{activity_id}/live` | Administrador y docente del curso |
| POST | `/courses/{course_id}/quick-activities/{activity_id}/live/advance` | Administrador y docente del curso |
| GET | `/student/quick-activities/{activity_id}/live` | Estudiante |
| POST | `/student/quick-activities/{activity_id}/live/answers` | Estudiante |
