# Cambios de seguridad y rendimiento (diciembre de 2026)

La rama `seguridad-y-rendimiento` parte de la etiqueta `linea-base-2026-12-14`. Este archivo resume los aspectos
que afectan al desarrollo. El registro completo, con su evidencia, consta en `05_REGISTRO_DE_CAMBIOS_IMPLEMENTADOS.xlsx`.

* **Entorno local.** `APP_ENV=development` permite trabajar sin HTTPS. `scripts/run_api.py` define ese valor.
* **Dependencias.** Las versiones se declaran en `requirements.in`. `pip-compile --generate-hashes` genera `requirements.txt`.
* **Rutas nuevas.** Cada ruta debe declararse en la política de `tests/test_autorizacion_matriz.py`.
* **Calificaciones.** Un evento de SQLAlchemy registra sus cambios (`src/services/grade_audit.py`).
* **Dependencias de FastAPI.** Las que no consultan la base de datos se definen con `async def`; las demás, con `def`.
* **Contenido externo.** La política de seguridad de contenido bloquea los guiones y las hojas de estilo de otros sitios.
* **Contraseña inicial.** Los estudiantes reciben su código y los docentes, una clave aleatoria. `STUDENT_INITIAL_PASSWORD`
  y `TEACHER_INITIAL_PASSWORD` modifican ese comportamiento.
* **Avance del cuestionario.** `POST .../live/advance` acepta `from_phase` y `from_position`, que indican lo que mostraba la
  pantalla. Si el cuestionario ya cambió, devuelve el estado actual sin avanzar. Sin esos datos, avanza siempre.
* **Contraseñas.** El mínimo es de 8 caracteres. La clave temporal no puede conservarse como definitiva.
* **Datos en memoria.** La sesión se conserva hasta 30 segundos y el estado del cuestionario, hasta 2 minutos. Toda operación
  que retire un acceso debe descartarlos (`invalidate_user`, `forget_student`). Los cambios hechos desde otro proceso o
  directamente en la base tardan hasta 30 segundos en aplicarse.
