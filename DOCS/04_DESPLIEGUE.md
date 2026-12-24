# Despliegue

## 1. Elección de la modalidad

El sistema no depende de un proveedor. Funciona en cualquier alojamiento que ejecute Python 3.13 o un contenedor, con HTTPS y acceso a PostgreSQL.

| Modalidad | Sección | Estado de la comprobación |
|---|---|---|
| Servidor propio con systemd y nginx | 4 | Aplicación y nginx ejecutados en un equipo local con un certificado de prueba. La unidad de systemd se validó sin instalarla |
| Equipo propio con Windows o macOS | [Documento 10](10_DESPLIEGUE_WINDOWS_Y_MACOS.md) | Sin ejecutar. Se comprobó la disponibilidad de los paquetes |
| Plataforma administrada (Render, Railway u otra similar) | 5 | Sin ejecutar en el proveedor. Los comandos de instalación y arranque se ejecutaron en local |
| Contenedor | 6 | Sin ejecutar. Los archivos se revisaron |

No son adecuados los alojamientos de páginas estáticas, los de PHP sin acceso a procesos ni las funciones sin servidor, porque la aplicación requiere un proceso permanente.

**Condiciones de los planes gratuitos**, según la documentación oficial consultada en diciembre de 2026. Deben verificarse antes de elegir:

- La base PostgreSQL gratuita de Render se elimina a los 30 días. Se requiere otra base para un ciclo académico.
- El plan gratuito de Render ofrece 0,1 CPU, detiene el servicio tras un periodo sin uso y bloquea los puertos de correo.
- Con 0,1 CPU, el ingreso simultáneo de una clase puede demorar (documento 08). Se recomiendan 0,5 CPU.

## 2. Comandos comunes

| Etapa | Comando |
|---|---|
| Instalación | `pip install --require-hashes -r requirements.txt` |
| Arranque | `uvicorn src.api.main:app --host 0.0.0.0 --port $PORT --no-proxy-headers --no-server-header` |
| Comprobación de estado | `/health` |

El comando se ejecuta desde la raíz del proyecto. No se añade `--workers`. No existe una etapa de compilación ni de migración: las tablas se crean en el arranque.

## 3. Lista previa

- [ ] Base PostgreSQL vacía, con un usuario propietario y sin fecha de eliminación.
- [ ] Dirección pública con `https://`.
- [ ] `PUBLIC_BASE_URL`, `DATABASE_URL`, `ADMIN_USERNAME` y `ADMIN_PASSWORD` en el gestor de secretos.
- [ ] `APP_ENV` sin definir o con el valor `production`.
- [ ] `TRUSTED_PROXY_HOPS=1` si existe un servidor intermedio.
- [ ] `HASH_CONCURRENCY=1` si se dispone de menos de 1 CPU.
- [ ] Copia de seguridad, si la base contiene datos.

## 4. Servidor propio con Linux

### 4.1. Aplicación

```bash
sudo useradd --system --home-dir /opt/lobo --shell /usr/sbin/nologin lobo
sudo mkdir -p /opt/lobo && sudo cp -r . /opt/lobo/
cd /opt/lobo
sudo python3.13 -m venv .venv
sudo .venv/bin/pip install --require-hashes -r requirements.txt
```

La base se crea con las instrucciones del documento 02, sección 4.

### 4.2. Variables

Archivo `/etc/lobo.env`, con permisos restringidos (`sudo chmod 600 /etc/lobo.env`):

```
PUBLIC_BASE_URL=https://aula.universidad.example
DATABASE_URL=postgresql://lobo:clave-de-la-base@127.0.0.1:5432/lobo
ADMIN_USERNAME=admin
ADMIN_PASSWORD=una-clave-de-8-o-mas
TRUSTED_PROXY_HOPS=1
```

### 4.3. Servicio

Archivo `/etc/systemd/system/lobo.service`:

```ini
[Unit]
Description=Lobo Feroz
After=network-online.target postgresql.service
Wants=network-online.target

[Service]
User=lobo
WorkingDirectory=/opt/lobo
EnvironmentFile=/etc/lobo.env
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=/opt/lobo/.venv/bin/uvicorn src.api.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-server-header
Restart=on-failure
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now lobo
curl http://127.0.0.1:8000/ready
```

### 4.4. HTTPS con nginx

```nginx
server {
    listen 80;
    server_name aula.universidad.example;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name aula.universidad.example;
    ssl_certificate     /etc/ssl/aula/fullchain.pem;
    ssl_certificate_key /etc/ssl/aula/privkey.pem;
    client_max_body_size 12m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_read_timeout 90s;
    }
}
```

El certificado puede proceder de la institución o de Let's Encrypt. La configuración se comprueba con `sudo nginx -t`.

## 5. Plataforma administrada

1. Subir el código a un repositorio privado, sin archivos `.env`.
2. Crear la base PostgreSQL y copiar su cadena de conexión.
3. Crear un servicio web de Python 3.13 con los comandos de la sección 2.
4. Declarar las variables de la sección 3.
5. Configurar `/health` como comprobación de estado y **una sola instancia**.
6. Desplegar. Si la dirección se conoce solo después de crear el servicio, se actualiza `PUBLIC_BASE_URL` y se reinicia.

Para Render, el archivo `render.yaml` contiene esta configuración. Los valores marcados con `sync: false` se solicitan en el panel. Con una base externa, como Neon, se añade `?sslmode=require` a la cadena y se elige la misma región que la aplicación. El monitor externo debe dirigirse a `/health`, porque `/ready` mantiene activa la base y consume sus horas gratuitas.

## 6. Contenedor

`Dockerfile` construye la imagen y `docker-compose.yml` añade PostgreSQL con almacenamiento persistente. Se requieren las variables `POSTGRES_PASSWORD`, `PUBLIC_BASE_URL`, `ADMIN_USERNAME` y `ADMIN_PASSWORD`:

```bash
docker compose up -d --build
```

La contraseña de la base debe contener solo letras y números, porque se incorpora a una URL. La aplicación escucha en `127.0.0.1:8000`, por lo que requiere un servidor HTTPS delante (sección 4.4). En ese caso se define también `TRUSTED_PROXY_HOPS=1`.

## 7. Verificación posterior

```bash
.venv/bin/python scripts/verificar_despliegue.py https://aula.universidad.example
```

El guion no usa credenciales ni modifica datos. Todas las líneas deben indicar `CORRECTO`. Después se recomienda:

1. Ingresar como administrador y retirar `ADMIN_PASSWORD` del alojamiento.
2. Provocar un ingreso fallido desde un teléfono y comprobar que el evento `login_fallido` del registro contiene la dirección del teléfono y no la del servidor intermedio.
3. Publicar un cuestionario de prueba e ingresar mediante el QR.
4. Reiniciar el servicio y comprobar que los datos permanecen.
5. Programar la copia de seguridad (documento 05).

## 8. Actualización y reversión

**Actualización:** realizar una copia de la base, instalar el código nuevo en otra carpeta, detener la versión anterior e iniciar la nueva con la misma `DATABASE_URL`. Las columnas nuevas se añaden en el arranque. Se recomienda realizarla fuera del horario de clases, porque el reinicio interrumpe los cuestionarios en curso.

**Reversión:** detener el servicio, restaurar la copia en una base vacía e iniciar el código anterior con esa base.
