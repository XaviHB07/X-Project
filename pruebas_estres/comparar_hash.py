#!/usr/bin/env python3
"""CPU por verificación de contraseña según algoritmo (mediana de 15)."""
import hashlib, os, statistics, time
from argon2.low_level import Type, hash_secret_raw
s = os.urandom(16); p = b"Clave-Ficticia-Hash-01"
A = {
 "PBKDF2-SHA256 310 000 (línea base)": lambda: hashlib.pbkdf2_hmac("sha256", p, s, 310_000),
 "PBKDF2-SHA256 600 000 (OWASP)": lambda: hashlib.pbkdf2_hmac("sha256", p, s, 600_000),
 "scrypt N=2^16 r=8 p=2, 64 MiB (OWASP)": lambda: hashlib.scrypt(p, salt=s, n=2**16, r=8, p=2, maxmem=2**28),
 "Argon2id m=19 MiB t=2 p=1 (OWASP)": lambda: hash_secret_raw(p, s, 2, 19456, 1, 32, Type.ID),
 "Argon2id m=46 MiB t=1 p=1 (OWASP)": lambda: hash_secret_raw(p, s, 1, 47104, 1, 32, Type.ID),
}
for n, f in A.items():
    f(); t = []
    for _ in range(15):
        c = time.process_time(); f(); t.append(time.process_time() - c)
    print(f"{n:42s} {1000*statistics.median(t):6.1f} ms de CPU")
