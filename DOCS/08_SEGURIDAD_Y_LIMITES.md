# Seguridad y límites

## 1. Controles incorporados

| Control | Implementación |
|---|---|
| Contraseñas | Mínimo de 8 caracteres, sin el usuario, el código ni el DNI. Argon2id. Las derivaciones PBKDF2 anteriores se actualizan en el ingreso |
| Contraseñas iniciales | Aleatorias y con vencimiento para docentes; cambio obligatorio en el primer ingreso |
| Intentos de ingreso | Límite por cuenta y por dirección, sin bloquear los navegadores ya reconocidos |
| Sesiones | 12 horas como máximo, 60 minutos de inactividad y cinco por cuenta. Se revocan al cambiar la contraseña o desactivar la cuenta |
| Acceso | Comprobado en el servidor por rol y por curso |
| Navegador | Política de contenido, HSTS, protección contra marcos y cookie segura |
| Escrituras | Verificación del origen |
| Entradas | Tamaño máximo, también en peticiones sin `Content-Length`; validación de archivos y consultas parametrizadas |
| Calificaciones | Historial en `grade_audit`, consultable por curso |
| Registro | Eventos en JSON con el campo `evento`, sin contraseñas ni identificadores de sesión |
| Dependencias | Versiones y huellas fijadas |

Los eventos principales del registro son `login_correcto`, `login_fallido`, `login_bloqueado`, `acceso_denegado`, `cambio_clave`, `restablecimiento_clave` y `cambio_de_nota`.

Las cargas de archivos (`/materials`, `/students/import` y `/wayground-activities/{id}/preview` y `/results`) admiten hasta `MAX_UPLOAD_BYTES`; el resto de las peticiones, hasta `MAX_BODY_BYTES`. Los reportes de Wayground (.xlsx o .csv) tienen además un límite propio de 10 MB, 5 000 filas y 200 columnas, y los `.xlsx` pasan por la misma defensa contra paquetes que se expanden en exceso que el material académico.

## 2. Condiciones que debe asegurar el alojamiento

- HTTPS con redirección desde HTTP.
- Base de datos no accesible de forma pública o, en su defecto, con cifrado y contraseña aleatoria.
- Copias diarias fuera del proveedor.
- Dirección del cliente configurada (`TRUSTED_PROXY_HOPS`). Con un valor incorrecto, todos los usuarios compartirían una dirección y podrían alcanzar el límite de intentos.

Las credenciales que figuraban en la primera versión del proyecto deben considerarse expuestas. Se deben revocar y no reutilizar.

## 3. Capacidad medida

Las pruebas se realizaron en un equipo local con límites de CPU. No demuestran la capacidad de un alojamiento determinado.

| Escenario con 50 usuarios | 0,1 CPU | 0,5 CPU |
|---|---|---|
| Criterios de rendimiento definidos | Cumplimiento parcial | 9 de 9 ejecuciones |
| Respuestas del cuestionario registradas | 250 de 250, en cinco ejecuciones | 250 de 250, en tres ejecuciones |
| Primer ingreso simultáneo de 50 estudiantes, percentil 95 | De 12 a 14 segundos | 2 segundos |

La memoria máxima fue de 241 MB. Se recomiendan 0,5 CPU y 512 MB. Con 0,1 CPU conviene que los estudiantes ingresen antes del inicio de la clase.

## 4. Riesgos aceptados o pendientes

- La contraseña inicial del estudiante es su código. Otra persona que lo conozca podría realizar el primer ingreso. `STUDENT_INITIAL_PASSWORD=random` evita esta condición.
- El mínimo de contraseña se redujo de 12 a 8 caracteres por decisión del responsable de las pruebas. Para volver a 12 se modifican `hash_password` en `src/services/auth_service.py`, `PasswordChangeRequest` en `src/api/schemas.py` y `minlength` en `src/api/static/index.html`.
- No existe un segundo factor de autenticación para los administradores.
- El cierre del proceso interrumpe un cuestionario en curso. Las respuestas ya aceptadas permanecen en la base.
