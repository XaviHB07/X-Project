# Pruebas

## 1. Suite automatizada

```bash
.venv/bin/pip install pytest httpx
TZ=UTC .venv/bin/python -m pytest -q
```

Resultado esperado: **403 pruebas aprobadas**, en alrededor de un minuto. No requiere PostgreSQL, navegador ni conexión: cada prueba usa una base SQLite temporal.

`TZ=UTC` evita una falla que depende de la hora (documento 09, sección 1). En Windows se ejecuta `.venv\Scripts\python -m pytest -q` antes de las 19:00, hora de Perú.

Las dependencias completas de desarrollo, que incluyen carga, navegador y simulación, se instalan con `pip install -r requirements-dev.txt`.

| Archivo | Contenido |
|---|---|
| `test_api.py` | Rutas principales |
| `test_seguridad.py` | Controles de seguridad |
| `test_autorizacion_matriz.py` | Todas las operaciones con seis perfiles |
| `test_concurrency.py` | Operaciones simultáneas |
| `test_bootstrap.py` | Arranque y actualización de bases anteriores |
| `test_sprint7_and_pending.py` | Cuestionarios en vivo e institución |
| `test_integral_demo.py` | Recorrido completo |
| Los demás | Servicios, repositorios, métricas y métodos de selección |

Un subconjunto se ejecuta con `-k`; por ejemplo, `python -m pytest -q -k ranking`.

## 2. Compatibilidad con PostgreSQL

La suite utiliza SQLite. Para comprobar PostgreSQL, se inicia la aplicación con una base vacía de PostgreSQL 17 (documento 02, sección 4), se consulta `/ready` y se repite el ejemplo del documento 06, sección 2.

`scripts/check_postgres.py` no debe utilizarse: consulta la tabla `participations`, que ya no existe, y termina con un error. La condición procede de la versión original.

## 3. Pruebas de carga

`pruebas_estres/` contiene escenarios con 50 estudiantes para un equipo local con Linux. Requieren `requirements-dev.txt` y los programas de PostgreSQL 17. Cada guion describe su uso en las primeras líneas.

```bash
VENV=$PWD/.venv SALIDA=/tmp/resultados bash pruebas_estres/quiz.sh ensayo 50 libre
```

Los guiones crean una base temporal en el puerto 55432 y usan datos ficticios. No deben dirigirse a un alojamiento sin autorización de su titular y del proveedor.

## 4. Verificación de un servidor publicado

`scripts/verificar_despliegue.py` realiza comprobaciones de solo lectura (documento 04, sección 7).
