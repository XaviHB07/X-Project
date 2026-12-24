# Instalación

## 1. Requisitos

| Componente | Versión | Necesario para |
|---|---|---|
| Python | 3.13 | Siempre |
| PostgreSQL | 17 | Producción. En desarrollo puede usarse SQLite |
| `psql` y `pg_dump` | Igual o posterior a la del servidor | Copias y restauración |
| `gpg` | 2.x | Copias cifradas |

Node.js no es necesario. En Debian y Ubuntu, el módulo `venv` puede requerir el paquete `python3.13-venv`.

## 2. Dependencias

```bash
python3.13 -m venv .venv
.venv/bin/pip install --require-hashes -r requirements.txt
.venv/bin/pip check
```

El último comando debe mostrar `No broken requirements found`. En Windows, las rutas son `.venv\Scripts\pip` y `.venv\Scripts\python`.

`requirements.txt` fija la versión y la huella de cada paquete. Contiene marcas de plataforma: `uvloop` se instala solo fuera de Windows, y `colorama` y `tzdata`, solo en Windows.

## 3. Ejecución con SQLite

Es la forma más breve de probar el sistema. No requiere un servidor de base de datos.

```bash
export DATABASE_URL=sqlite:///./local.db
export ADMIN_USERNAME=admin ADMIN_PASSWORD='una-clave-de-8-o-mas'
.venv/bin/python scripts/run_api.py
```

`run_api.py` define `APP_ENV=development` cuando escucha en `127.0.0.1`. Acepta `--port 8080` y `--reload`.

## 4. Ejecución con PostgreSQL local

Como administrador de PostgreSQL (`sudo -u postgres psql`):

```sql
CREATE ROLE lobo LOGIN PASSWORD 'clave-de-la-base';
CREATE DATABASE lobo OWNER lobo;
```

Después:

```bash
export DATABASE_URL='postgresql://lobo:clave-de-la-base@127.0.0.1:5432/lobo'
export ADMIN_USERNAME=admin ADMIN_PASSWORD='una-clave-de-8-o-mas'
.venv/bin/python scripts/run_api.py
```

El usuario de la base debe ser propietario de ella, porque la aplicación crea las tablas. Los caracteres especiales de la contraseña deben codificarse en la URL; por ejemplo, `@` se escribe `%40`.

## 5. Primer uso

1. Abrir <http://127.0.0.1:8000/> e ingresar con `ADMIN_USERNAME` y `ADMIN_PASSWORD`.
2. Registrar la universidad, la facultad y la especialidad, si se desea ese nivel de organización.
3. Crear un ciclo académico con su fecha de inicio.
4. Crear un curso dentro del ciclo.
5. Registrar un docente y asignarle el curso. La contraseña temporal se muestra una sola vez.
6. Cargar la lista de estudiantes en `.xlsx`, con las columnas `codigo` y `nombre`, y con el nombre o el código del curso en una fila anterior al encabezado. También pueden matricularse de forma individual.
7. Ingresar como docente, cambiar la contraseña e iniciar una sesión de clase.

El estudiante ingresa con su código como usuario y como contraseña inicial, y debe cambiarla en el primer ingreso.

Comprobación del servicio desde la terminal:

```bash
curl http://127.0.0.1:8000/ready      # {"status":"ok"}
```

## 6. Actualización de las dependencias

```bash
.venv/bin/pip install pip-tools
.venv/bin/pip-compile --allow-unsafe --generate-hashes --strip-extras requirements.in
```

`pip-compile` considera solo la plataforma donde se ejecuta. Después de regenerar el archivo deben restituirse las tres marcas de plataforma descritas en la sección 2; de lo contrario, la instalación en Windows falla.

## 7. Alcance de la comprobación

La instalación se ejecutó en Linux con Python 3.13. En Windows no se ejecutó: se comprobó que los 39 paquetes necesarios disponen de una versión para Windows de 64 bits y Python 3.13, con la huella registrada. En macOS tampoco se ejecutó: se comprobó la disponibilidad de los 38 paquetes para procesadores Apple. Con procesador Intel uno de ellos debe compilarse (documento 10, sección 3.1). Los guiones `.sh` requieren Linux, macOS o WSL.
