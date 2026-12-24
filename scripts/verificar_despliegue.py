#!/usr/bin/env python3
"""Verificación de solo lectura tras un despliegue (PRU-04). No es una prueba de carga.

Uso: python scripts/verificar_despliegue.py https://mi-dominio
Hace unas diez peticiones, sin credenciales. Termina con código 1 si algo falla.
"""
import http.client
import json
import ssl
import sys
from urllib.parse import urlsplit

base = urlsplit(sys.argv[1].rstrip("/")) if len(sys.argv) == 2 else sys.exit(__doc__)
failures = 0


def call(method, path, body=None, headers=None, scheme=None):
    secure = (scheme or base.scheme) == "https"
    cls = http.client.HTTPSConnection if secure else http.client.HTTPConnection
    extra = {"context": ssl.create_default_context()} if secure else {}
    c = cls(base.hostname, base.port if scheme is None else None, timeout=90, **extra)
    c.request(method, path, body=body, headers=headers or {})
    r = c.getresponse(); data = r.read()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, data


def check(name, ok, detail=""):
    global failures
    failures += not ok
    print(("CORRECTO  " if ok else "FALLA     ") + name + (f"  [{detail}]" if detail else ""))


status, h, body = call("GET", "/")
check("La página responde", status == 200, status)
for name in ("content-security-policy", "x-content-type-options", "x-frame-options", "referrer-policy", "permissions-policy"):
    check(f"Cabecera {name}", name in h)
check("HSTS", "strict-transport-security" in h)
check("Nada inyecta scripts ajenos en la página", b"cloudflareinsights" not in body and b"rocket-loader" not in body)
check("Base de datos disponible (/ready)", call("GET", "/ready")[0] == 200)
for path in ("/docs", "/redoc", "/openapi.json"):
    check(f"{path} no es público", call("GET", path)[0] in (401, 404))
status, h, _ = call("GET", "/courses")
check("La API exige sesión", status == 401, status)
check("Respuestas privadas con no-store", "no-store" in h.get("cache-control", ""), h.get("cache-control"))
check("El proxy no guarda la API", h.get("cf-cache-status", "DYNAMIC") in ("DYNAMIC", "BYPASS"), h.get("cf-cache-status", "sin Cloudflare"))
check("Sin listado de directorios", call("GET", "/assets/")[0] == 404)
status, _, _ = call("POST", "/cycles", "{}", {"Content-Type": "application/json", "Origin": "https://otro.example"})
check("Escrituras de otro origen rechazadas", status == 403, status)
status, _, _ = call("POST", "/auth/login", json.dumps({"username": "x", "password": "A" * 70000}), {"Content-Type": "application/json"})
check("Peticiones excesivas rechazadas", status == 413, status)
if base.scheme == "https":
    try:
        status, h, _ = call("GET", "/", scheme="http")
        check("HTTP redirige a HTTPS", status in (301, 302, 307, 308) and h.get("location", "").startswith("https"), status)
    except OSError:
        check("HTTP cerrado", True)
print("\nResultado:", "correcto" if not failures else f"{failures} comprobaciones fallan")
sys.exit(bool(failures))
