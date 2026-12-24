# Base de datos

## 1. Motor

PostgreSQL en producción. SQLite se admite en desarrollo y pruebas. La aplicación acepta `postgresql://`, `postgres://` y `postgresql+psycopg://`.

## 2. Tablas

Son 33, definidas en `src/repositories/sqlalchemy/models.py`.

| Grupo | Tablas |
|---|---|
| Cuentas y acceso | `roles`, `users`, `auth_sessions`, `auth_attempts`, `trusted_devices`, `teacher_courses` |
| Institución | `universities`, `faculties`, `specialties`, `academic_cycles` |
| Cursos | `courses`, `course_materials`, `exposure_time_settings`, `course_group_plans`, `syllabus_entries` |
| Estudiantes | `students`, `student_state` |
| Clases y selección | `class_sessions`, `session_attendance`, `decision_runs`, `selection_events`, `student_participations` |
| Evaluación | `course_evaluations`, `student_evaluation_results`, `student_review_requests`, `grade_audit` |
| Exposiciones | `group_expositions`, `group_exposition_member_scores` |
| Cuestionarios | `quick_activities`, `quick_activity_questions`, `quick_activity_responses`, `quick_activity_answers` |
| Control interno | `schema_migrations` |

Relaciones principales:

```
universities ─< faculties ─< specialties ─< academic_cycles ─< courses ─< students ─ student_state
courses ─< class_sessions ─< decision_runs ─< selection_events
                                           └< student_participations
courses ─< quick_activities ─< quick_activity_questions
                           └< quick_activity_responses ─< quick_activity_answers
users ─< teacher_courses >─ courses        users ─< students
```

`users` contiene una cuenta por persona. `students` contiene una matrícula por persona y curso. Los documentos académicos se guardan en la base, por lo que ocupan su espacio.

## 3. Cambios de esquema

No se usa Alembic. En cada arranque:

1. `create_all` crea las tablas ausentes.
2. `_ensure_columns` añade las columnas de la lista `_ADDED_COLUMNS` (`src/services/bootstrap.py`).
3. Las migraciones de datos se ejecutan una vez y se registran en `schema_migrations`.

Este mecanismo no cambia tipos ni elimina columnas. Un cambio de esa clase requiere una instrucción SQL con copia previa o la incorporación de Alembic.

`scripts/init_db.py` ejecuta la misma preparación sin iniciar el servidor.

## 4. Copia de seguridad

```bash
DATABASE_URL='postgresql://…' BACKUP_PASSPHRASE='frase' scripts/backup_db.sh carpeta_de_copias
```

Genera un archivo cifrado con AES-256 y su huella, y conserva las últimas 30 copias (`KEEP`). Ejemplo de programación diaria con `cron`, a las 03:00:

```
0 3 * * * cd /opt/lobo && set -a && . /etc/lobo-copias.env && scripts/backup_db.sh /var/copias/lobo
```

El archivo `/etc/lobo-copias.env` contiene `DATABASE_URL` y `BACKUP_PASSPHRASE`. Las copias deben guardarse fuera del proveedor de la base, y la frase, en otro lugar. Sin la frase no es posible recuperarlas.

## 5. Restauración

```bash
RESTORE_URL='postgresql://…/base_vacia' BACKUP_PASSPHRASE='frase' \
  scripts/restore_db.sh carpeta_de_copias/lobo_FECHA.dump.gpg
```

El guion exige una base vacía, comprueba la huella y muestra la cantidad de usuarios, estudiantes y notas recuperados.

## 6. Administradores

```bash
DATABASE_URL='postgresql://…' .venv/bin/python scripts/create_admin.py nombre_de_usuario
```

Crea otro administrador o restablece la contraseña de uno existente. La contraseña se solicita por teclado.
