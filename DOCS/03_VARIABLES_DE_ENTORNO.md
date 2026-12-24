# Variables de entorno

La plantilla es `.env.example`. La aplicación lee el entorno del proceso y **no carga `.env` de forma automática**. En un alojamiento, las variables se declaran en su panel. En Linux, un archivo puede cargarse antes de iniciar con `set -a; . ./.env; set +a`.

## 1. Obligatorias en producción

| Variable | Ejemplo | Función |
|---|---|---|
| `PUBLIC_BASE_URL` | `https://aula.universidad.example` | Dirección pública. Sin ella, o sin `https://`, la aplicación no inicia. Define el enlace del QR y el origen permitido |
| `DATABASE_URL` | `postgresql://usuario:clave@servidor:5432/base` | Conexión a PostgreSQL. Algunos proveedores requieren `?sslmode=require` |
| `ADMIN_USERNAME` | `admin` | Primer administrador |
| `ADMIN_PASSWORD` | — | Su contraseña, con 8 caracteres como mínimo |

Las dos últimas se usan solo si no existe ningún administrador. Un cambio posterior no modifica la cuenta; para ello se utiliza `scripts/create_admin.py`. Después del primer ingreso pueden retirarse del alojamiento.

## 2. Según el alojamiento

| Variable | Valor por defecto | Función |
|---|---|---|
| `APP_ENV` | `production` | `development` permite el uso local sin HTTPS |
| `TRUSTED_PROXY_HOPS` | `0` | Cantidad de servidores intermedios que añaden su entrada a `X-Forwarded-For`. Con un servidor intermedio se usa `1` |
| `CLIENT_IP_HEADER` | vacío | Cabecera propia del proveedor con la dirección del cliente. Solo si todo el tráfico pasa por él |
| `HASH_CONCURRENCY` | `2` | Contraseñas procesadas a la vez. Con menos de 1 CPU se usa `1` |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | `5` / `5` | Conexiones permanentes y adicionales. La suma no debe superar el límite de la base |
| `DB_POOL_TIMEOUT` / `DB_POOL_RECYCLE` | `10` / `300` | Espera y renovación de las conexiones, en segundos |
| `LOG_LEVEL` | `INFO` | Detalle del registro |

`PORT` no la lee la aplicación. La define el alojamiento y se entrega a Uvicorn con `--port $PORT`.

## 3. Cuentas y sesiones

| Variable | Valor por defecto | Función |
|---|---|---|
| `STUDENT_INITIAL_PASSWORD` | `username` | `username`: igual al código. `random`: aleatoria y con vencimiento |
| `TEACHER_INITIAL_PASSWORD` | `random` | Mismas opciones, para docentes |
| `TEMP_PASSWORD_HOURS` | `72` | Vigencia de las contraseñas aleatorias |
| `SESSION_IDLE_MINUTES` | `60` | Cierre por inactividad |
| `SESSION_MAX_PER_USER` | `5` | Sesiones simultáneas por cuenta |
| `LOGIN_MAX_FAILURES` | `5` | Errores permitidos por cuenta en la ventana |
| `LOGIN_WINDOW_MINUTES` | `15` | Duración de la ventana |
| `LOGIN_IP_MAX_FAILURES` | `100` | Errores permitidos por dirección. El valor considera que una clase puede compartir dirección |
| `LOGIN_FAILURE_FLOOR_MS` | `400` | Duración mínima de un ingreso fallido |
| `JOIN_ATTEMPTS_PER_MINUTE` | `10` | Intentos de código de actividad |
| `AUTH_CACHE_SECONDS` | `30` | Memoria de la sesión validada |
| `AUTH_COOKIE_SECURE` | `false` | Solo tiene efecto en desarrollo. En producción la cookie siempre es segura |

## 4. Recursos

| Variable | Valor por defecto | Función |
|---|---|---|
| `MAX_BODY_BYTES` | `65536` | Tamaño máximo de una petición |
| `MAX_UPLOAD_BYTES` | `12582912` | Tamaño máximo de una carga de archivo |
| `MATERIALS_QUOTA_MB` | `100` | Espacio de material por curso |
| `QUIZ_CACHE_MS` | `500` | Memoria del estado del cuestionario, en milisegundos |

## 5. Correo de resultados

Función opcional, desactivada por defecto.

| Variable | Valor por defecto |
|---|---|
| `LIVE_RESULTS_EMAILS_ENABLED` | `false` |
| `SMTP_HOST` / `SMTP_PORT` | `smtp.gmail.com` / `587` |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | vacíos; obligatorios si se activa |

La dirección remitente está en la constante `SENDER_ADDRESS` de `src/services/quick_activity_email_service.py` y debe ajustarse antes de activar la función. Algunos planes gratuitos bloquean los puertos de correo.

## 6. Utilidades

`BACKUP_PASSPHRASE`, `RESTORE_URL` y `KEEP` corresponden a las copias (documento 05).
