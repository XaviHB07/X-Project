# Despliegue en Windows y macOS

Complementa el [documento 04](04_DESPLIEGUE.md), que describe el despliegue en Linux, en una plataforma administrada y en un contenedor. La lista previa y la verificación posterior de ese documento se aplican también aquí.

**Alcance de la comprobación.** Estos procedimientos no se ejecutaron en Windows ni en macOS. Se comprobó que existen los paquetes para Windows de 64 bits y para macOS con procesador Apple, con las huellas registradas. Los archivos `iniciar.ps1` e `iniciar.sh` se ejecutaron en Linux, con PowerShell y Bash, e iniciaron el sistema. La tarea programada, el servicio de macOS y Caddy no se ejecutaron.

## 1. Cuándo utilizar un equipo propio

Un equipo con Windows o macOS permite desarrollar, probar o publicar el sistema en una institución. Para la publicación se requiere que el equipo permanezca encendido, una dirección pública o institucional y los puertos 80 y 443 abiertos. Si no se cumplen estas condiciones, se recomienda una plataforma administrada (documento 04, sección 5), que puede configurarse desde cualquier sistema operativo.

Para usar el sistema solo en el mismo equipo basta el inicio rápido del [documento 00](00_LEER_PRIMERO.md). No se necesita PostgreSQL ni HTTPS.

## 2. Windows 10, 11 o Server

Los comandos se ejecutan en PowerShell como administrador. Se recomienda una ruta corta, como `C:\lobo`, porque Windows limita la longitud de las rutas.

### 2.1. Programas

```powershell
winget install -e --id Python.Python.3.13
winget install -e --id PostgreSQL.PostgreSQL.17
winget install -e --id CaddyServer.Caddy
```

Si `winget` no está disponible, se utilizan los instaladores oficiales de python.org, postgresql.org y caddyserver.com. Después se abre una ventana nueva de PowerShell. Python debe quedar instalado para todos los usuarios, porque el servicio se ejecuta con otra cuenta; en su instalador corresponde a la opción «Install for all users».

### 2.2. Aplicación

El contenido de la carpeta del código se copia en `C:\lobo`. Después:

```powershell
cd C:\lobo
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install --require-hashes -r requirements.txt
.venv\Scripts\python -m pip check
```

### 2.3. Base de datos

```powershell
& "C:\Program Files\PostgreSQL\17\bin\psql.exe" -U postgres
```

```sql
CREATE ROLE lobo LOGIN PASSWORD 'clave-de-la-base';
CREATE DATABASE lobo OWNER lobo;
```

### 2.4. Variables

Archivo `C:\lobo\lobo.env`, sin comillas en los valores:

```
PUBLIC_BASE_URL=https://aula.universidad.example
DATABASE_URL=postgresql://lobo:clave-de-la-base@127.0.0.1:5432/lobo
ADMIN_USERNAME=admin
ADMIN_PASSWORD=una-clave-de-8-o-mas
TRUSTED_PROXY_HOPS=1
```

Se restringe su lectura a los administradores y a la cuenta del servicio. Los identificadores `S-1-5-…` evitan depender del idioma de Windows:

```powershell
icacls C:\lobo\lobo.env /inheritance:r /grant "*S-1-5-32-544:F" "*S-1-5-18:F" "*S-1-5-19:R"
```

### 2.5. Arranque

Archivo `C:\lobo\iniciar.ps1`:

```powershell
Set-Location C:\lobo
Get-Content C:\lobo\lobo.env | ForEach-Object {
    if ($_ -match '^\s*([A-Z_]+)=(.*)$') {
        [Environment]::SetEnvironmentVariable($matches[1], $matches[2].Trim(), 'Process')
    }
}
& C:\lobo\.venv\Scripts\python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-server-header
```

Primero se comprueba de forma manual:

```powershell
powershell -ExecutionPolicy Bypass -File C:\lobo\iniciar.ps1
```

Desde otra ventana, `curl.exe http://127.0.0.1:8000/ready` debe responder `{"status":"ok"}`. Después se detiene con Ctrl+C y se registra el inicio automático:

```powershell
$a = New-ScheduledTaskAction -Execute powershell.exe -Argument '-NoProfile -ExecutionPolicy Bypass -File C:\lobo\iniciar.ps1'
$t = New-ScheduledTaskTrigger -AtStartup
$s = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$p = New-ScheduledTaskPrincipal -UserId 'S-1-5-19' -LogonType ServiceAccount
Register-ScheduledTask -TaskName LoboFeroz -Action $a -Trigger $t -Settings $s -Principal $p
Start-ScheduledTask -TaskName LoboFeroz
```

`ExecutionTimeLimit` con valor cero evita que Windows detenga la tarea a los tres días.

### 2.6. HTTPS

Se utiliza Caddy (sección 4). Los puertos se abren en el cortafuegos con:

```powershell
New-NetFirewallRule -DisplayName "Lobo Feroz HTTPS" -Direction Inbound -Protocol TCP -LocalPort 80,443 -Action Allow
```

El puerto 8000 no debe abrirse.

### 2.7. Copias de seguridad

Los guiones `.sh` requieren WSL. Sin él se utiliza la herramienta de PostgreSQL, que solicita la contraseña:

```powershell
& "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" --format=custom --no-owner --file=C:\copias\lobo.dump "postgresql://lobo@127.0.0.1:5432/lobo"
```

La copia obtenida de este modo no está cifrada. Debe guardarse en un disco o archivo cifrado. Se restaura en una base vacía con `pg_restore --no-owner --dbname="postgresql://lobo@127.0.0.1:5432/base_vacia" C:\copias\lobo.dump`.

## 3. macOS

### 3.1. Programas, con Homebrew

```bash
brew install python@3.13 postgresql@17 caddy gnupg
brew services start postgresql@17
export PATH="$(brew --prefix postgresql@17)/bin:$PATH"
```

En un equipo con procesador Intel, el paquete `argon2-cffi-bindings` no se distribuye compilado para macOS. Se compila durante la instalación, para lo cual se requiere `xcode-select --install`.

### 3.2. Aplicación y base de datos

Desde la carpeta del código:

```bash
sudo mkdir -p /usr/local/lobo && sudo cp -R . /usr/local/lobo/ && sudo chown -R "$(whoami)" /usr/local/lobo
cd /usr/local/lobo
python3.13 -m venv .venv
.venv/bin/pip install --require-hashes -r requirements.txt
psql postgres -c "CREATE ROLE lobo LOGIN PASSWORD 'clave-de-la-base'" -c "CREATE DATABASE lobo OWNER lobo"
```

No se recomienda utilizar las carpetas Escritorio o Documentos, porque macOS restringe el acceso de los servicios a ellas.

### 3.3. Variables y arranque

El archivo `/usr/local/lobo/lobo.env` tiene el mismo contenido que en la sección 2.4. Los valores con caracteres especiales se escriben entre comillas simples. Se protege con `chmod 600 lobo.env`.

Archivo `/usr/local/lobo/iniciar.sh`:

```bash
#!/bin/bash
cd /usr/local/lobo || exit 1
set -a; . ./lobo.env; set +a
exec .venv/bin/uvicorn src.api.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-server-header
```

Se comprueba con `bash iniciar.sh` y, desde otra terminal, con `curl http://127.0.0.1:8000/ready`.

Para el inicio automático se crea `~/Library/LaunchAgents/pe.lobo.feroz.plist`. El servicio comienza cuando el usuario inicia sesión:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>pe.lobo.feroz</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>/usr/local/lobo/iniciar.sh</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardErrorPath</key><string>/usr/local/lobo/lobo.log</string>
  <key>StandardOutPath</key><string>/usr/local/lobo/lobo.log</string>
</dict>
</plist>
```

```bash
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/pe.lobo.feroz.plist
```

Las copias se realizan con `scripts/backup_db.sh` y `scripts/restore_db.sh` (documento 05). El equipo debe configurarse para que no entre en reposo.

## 4. HTTPS con Caddy, en ambos sistemas

Caddy obtiene y renueva el certificado y redirige HTTP a HTTPS. Requiere que el dominio apunte al equipo y que los puertos 80 y 443 sean accesibles. Archivo `Caddyfile`:

```
aula.universidad.example {
    request_body {
        max_size 12MB
    }
    reverse_proxy 127.0.0.1:8000
}
```

```bash
caddy validate --config Caddyfile
caddy run --config Caddyfile
```

Para el inicio automático, en macOS se copia el archivo en `$(brew --prefix)/etc/Caddyfile` y se ejecuta `sudo brew services start caddy`. En Windows se registra otra tarea programada con el comando `caddy run --config C:\lobo\Caddyfile`, con el mismo método de la sección 2.5. La cuenta debe poder escribir en su carpeta de datos, donde Caddy guarda los certificados.

Si la institución entrega un certificado, se añade dentro del bloque la línea `tls ruta_del_certificado ruta_de_la_clave`.

## 5. Verificación

Windows:

```powershell
.venv\Scripts\python scripts\verificar_despliegue.py https://aula.universidad.example
```

macOS:

```bash
.venv/bin/python scripts/verificar_despliegue.py https://aula.universidad.example
```

Todas las líneas deben indicar `CORRECTO`.
