# Problemas conocidos y resolución de fallas

## 1. Fecha de las clases iniciadas después de las 19:00

**Condición.** La función `_today()` de `src/services/session_service.py` obtiene la fecha en UTC. Perú utiliza UTC−5, por lo que una clase iniciada entre las 19:00 y las 24:00 recibe la fecha del día siguiente.

**Efecto.** La sesión puede ubicarse en otro día y, al final de una semana, en la semana siguiente. La condición existía en la versión original.

**Efecto en las pruebas.** Entre esas horas falla una prueba si el equipo usa la hora de Perú. Con `TZ=UTC` se aprueban las 403.

**Situación.** Pendiente. La corrección consiste en calcular la fecha con la zona `America/Lima`, que ya utiliza `src/services/quick_activity_service.py`. Modifica un comportamiento funcional y requiere la conformidad del responsable del proyecto. Mientras tanto, la fecha correcta puede indicarse en el campo `session_date` de `POST /courses/{course_id}/class-sessions`; la interfaz no ofrece ese campo.

### 1.1 Prueba intermitente `test_nota_oculta`

**Condición.** La prueba `tests/test_seguridad.py::TestAutorizacion::test_nota_oculta` comprueba que la nota reservada no aparece en la respuesta buscando el texto `4.5`. La respuesta incluye `created_at` con microsegundos, y una hora como `23:16:34.512345` contiene ese texto.

**Efecto en las pruebas.** Falla de forma ocasional (cerca de una de cada cien ejecuciones) con la sola coincidencia de la hora. Se comprobó fijando `created_at` en `23:16:34.512345` (falla) y en `23:16:35.712345` (aprueba). No es un defecto de la aplicación: la nota no se filtra.

**Situación.** Pendiente. La corrección consiste en verificar que la clave `score` no esté en la respuesta, en lugar de buscar un número.

## 2. Otras condiciones

- **Cambios de esquema:** no existe una herramienta de migraciones (documento 05, sección 3).
- **Un solo proceso:** la aplicación no admite varias instancias (documento 01, sección 6).
- **Docker:** la imagen no se construyó durante la revisión.
- **Archivos sin uso:** `src/app.js`, `src/index.html` y `src/styles.css`.
- **Guion obsoleto:** `scripts/check_postgres.py` (documento 07, sección 2).
- **README:** conserva descripciones de etapas anteriores. Ante una diferencia prevalecen el código y este directorio.

## 3. Resolución de fallas

| Síntoma | Causa probable | Acción |
|---|---|---|
| `PUBLIC_BASE_URL es obligatoria en producción` | Variable ausente o sin `https://` | Definirla. En un equipo local, usar `APP_ENV=development` |
| `ADMIN_USERNAME y ADMIN_PASSWORD deben configurarse juntos` | Falta una de las dos | Definir ambas |
| `La contraseña debe tener al menos 8 caracteres` en el arranque | `ADMIN_PASSWORD` corta | Usar una de 8 o más |
| No puede ingresarse porque no hay administrador | El primer arranque se realizó sin las variables | Definirlas y reiniciar, o ejecutar `scripts/create_admin.py` |
| Se cambió `ADMIN_PASSWORD` y la contraseña anterior sigue vigente | La variable solo se usa en la creación | Ejecutar `scripts/create_admin.py` |
| `connection refused` o `password authentication failed` | `DATABASE_URL` incorrecta o PostgreSQL detenido | Revisar el servicio, la contraseña y su codificación en la URL |
| `permission denied for schema public` | El usuario no es propietario de la base | `ALTER DATABASE base OWNER TO usuario;` |
| Las variables de `.env` no tienen efecto | El archivo no se carga de forma automática | Exportarlas o cargarlas antes de iniciar |
| El ingreso es correcto, pero la sesión no se conserva | Acceso por HTTP con `APP_ENV=production` | Usar HTTPS o, en local, `APP_ENV=development` |
| Error 403 al guardar | La dirección visitada difiere de `PUBLIC_BASE_URL` | Corregir la variable |
| Error 413 al cargar un archivo | Límite de la aplicación o del servidor intermedio | Revisar `MAX_UPLOAD_BYTES` y `client_max_body_size` |
| El QR dirige a otra dirección | `PUBLIC_BASE_URL` anterior | Actualizar y reiniciar |
| Varios usuarios reciben 429 | Todos comparten la dirección del servidor intermedio | Configurar `TRUSTED_PROXY_HOPS` |
| La cámara no se activa para el QR | Página sin HTTPS | Usar HTTPS o `localhost` |
| El ingreso demora al inicio de la clase | CPU limitada | Aumentar la CPU y usar `HASH_CONCURRENCY=1` con menos de 1 CPU |
| `No matching distribution found for uvloop` en Windows | `requirements.txt` sin marcas de plataforma | Usar el archivo del proyecto (documento 02, sección 6) |
| `No matching distribution` para otros paquetes | Versión de Python distinta | Usar Python 3.13 |
| `address already in use` | Puerto ocupado | Iniciar con `--port 8080` |

Ante un error interno, la respuesta contiene un identificador que permite ubicar el detalle en el registro del servicio.
