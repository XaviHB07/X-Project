#!/usr/bin/env python3
"""Consolida las corridas de Locust + monitor en un JSON y evalúa los criterios de aceptación."""
import csv, json, re, sys
from pathlib import Path

D = Path(sys.argv[1]); OUT = Path(sys.argv[2])
CRIT = dict(p95_lectura_ms=1000, p95_escritura_ms=2000, p95_login_ms=5000, error_pct=1.0, memoria_mb=410, conexiones=80, recuperacion_x=2.0)
res = []
for meta in sorted(D.glob("*_meta.json")):
    m = json.loads(meta.read_text()); L = m["etiqueta"]
    rows = list(csv.DictReader(open(D / f"{L}_stats.csv", encoding="utf-8")))
    agg = next(r for r in rows if r["Name"] == "Aggregated")
    fx = lambda v: float(v) if v not in ("", "N/A") else 0.0
    eps = []
    for r in rows:
        if r["Name"] == "Aggregated": continue
        eps.append(dict(nombre=r["Name"], n=int(r["Request Count"]), fallos=int(r["Failure Count"]), mediana_ms=fx(r["Median Response Time"]),
                        media_ms=round(fx(r["Average Response Time"]), 1), p95_ms=fx(r["95%"]), p99_ms=fx(r["99%"]), max_ms=round(fx(r["Max Response Time"]), 0)))
    fallos = list(csv.DictReader(open(D / f"{L}_failures.csv", encoding="utf-8"))) if (D / f"{L}_failures.csv").exists() else []
    cod = {"429": 0, "500": 0, "503": 0, "otros": 0}
    for f in fallos:
        mm = re.search(r"\b(4\d\d|5\d\d)\b", f["Error"]); k = mm.group(1) if mm and mm.group(1) in cod else "otros"; cod[k] += int(f["Occurrences"])
    mon = list(csv.DictReader(open(D / f"{L}_monitor.csv")))
    dur = float(mon[-1]["t"]) - float(mon[0]["t"]) if len(mon) > 1 else 0
    cpu = (float(mon[-1]["cpu_s"]) - float(mon[0]["cpu_s"])) / dur if dur else 0
    a, d = [int(x) for x in m["filas_antes"].split(",")], [int(x) for x in m["filas_despues"].split(",")]
    envios_ok = sum(e["n"] - e["fallos"] for e in eps if e["nombre"].startswith("E10"))
    notas_ok = sum(e["n"] - e["fallos"] for e in eps if e["nombre"].startswith("D09"))
    sel_ok = sum(e["n"] - e["fallos"] for e in eps if e["nombre"].startswith("D08"))
    rec = [float(x) for x in m["health_despues_s"].split()]
    n = int(agg["Request Count"]); nf = int(agg["Failure Count"])
    lect = [e for e in eps if "(escritura)" not in e["nombre"] and "inicio de sesión" not in e["nombre"] and e["n"]]
    escr = [e for e in eps if "(escritura)" in e["nombre"] and e["n"]]
    logi = [e for e in eps if "inicio de sesión" in e["nombre"] and e["n"]]
    r = dict(etiqueta=L, escenario=m["escenario"], usuarios=m["usuarios"], tasa_alta=m["tasa_alta"], duracion=m["duracion"], limite=m["limite"],
             arranque_s=m["arranque_s"], solicitudes=n, fallos=nf, error_pct=round(100 * nf / n, 2) if n else None, rps=round(fx(agg["Requests/s"]), 1),
             media_ms=round(fx(agg["Average Response Time"]), 1), mediana_ms=fx(agg["Median Response Time"]), p95_ms=fx(agg["95%"]), p99_ms=fx(agg["99%"]), max_ms=round(fx(agg["Max Response Time"])),
             http_429=cod["429"], http_500=cod["500"], http_503=cod["503"], otros_errores=cod["otros"],
             p95_lectura_ms=max((e["p95_ms"] for e in lect), default=None), p95_escritura_ms=max((e["p95_ms"] for e in escr), default=None), p95_login_ms=max((e["p95_ms"] for e in logi), default=None),
             cpu_nucleos=round(cpu, 3), memoria_max_mb=max(float(x["rss_mb"]) for x in mon), hilos_max=max(int(x["hilos"]) for x in mon),
             bd_conexiones_max=max(int(x["bd_conexiones"]) for x in mon), bd_activas_max=max(int(x["bd_activas"]) for x in mon),
             bd_esperas_bloqueo_max=max(int(x["bd_esperando_bloqueo"]) for x in mon), bd_deadlocks=int(mon[-1]["bd_deadlocks"]) - int(mon[0]["bd_deadlocks"]),
             envios_ok=envios_ok, envios_en_bd=d[0] - a[0], notas_ok=notas_ok, filas_nota_nuevas=d[1] - a[1], selecciones_ok=sel_ok, decisiones_nuevas=d[2] - a[2],
             duplicados=m["duplicados"], health_antes_ms=round(m["health_antes_s"] * 1000, 2), health_despues_ms=[round(x * 1000, 2) for x in rec],
             errores_log_servidor=m["errores_log_servidor"], endpoints=eps)
    r["estadisticas_reiniciadas"] = "estable" in L   # con --reset-stats el recuento del cliente no incluye lo anterior al reinicio
    r["perdida_o_duplicacion"] = (m["duplicados"] != "0,0") if r["estadisticas_reiniciadas"] else not (r["envios_ok"] == r["envios_en_bd"] and r["selecciones_ok"] == r["decisiones_nuevas"] and m["duplicados"] == "0,0")
    c = {"p95 lecturas ≤ 1 s": (r["p95_lectura_ms"] or 0) <= CRIT["p95_lectura_ms"], "p95 escrituras ≤ 2 s": (r["p95_escritura_ms"] or 0) <= CRIT["p95_escritura_ms"],
         "p95 inicio de sesión ≤ 5 s": (r["p95_login_ms"] or 0) <= CRIT["p95_login_ms"], "errores ≤ 1 %": (r["error_pct"] or 0) <= CRIT["error_pct"],
         "sin 429/500/503": r["http_429"] + r["http_500"] + r["http_503"] == 0, "memoria ≤ 410 MB": r["memoria_max_mb"] <= CRIT["memoria_mb"],
         "conexiones a la base ≤ 80": r["bd_conexiones_max"] <= CRIT["conexiones"], "sin pérdida ni duplicación": not r["perdida_o_duplicacion"],
         "recuperación ≤ 30 s": rec[-1] * 1000 <= max(CRIT["recuperacion_x"] * r["health_antes_ms"], 50)}
    r["criterios"] = c; r["cumple"] = all(c.values())
    res.append(r)
    print(f"{L:16s} u={r['usuarios']:>2} {r['limite']} | n={n} err={r['error_pct']}% rps={r['rps']} | med={r['mediana_ms']:.0f} p95={r['p95_ms']:.0f} p99={r['p99_ms']:.0f} | login p95={r['p95_login_ms']} lect p95={r['p95_lectura_ms']} escr p95={r['p95_escritura_ms']} | "
          f"cpu={r['cpu_nucleos']} mem={r['memoria_max_mb']} bd={r['bd_conexiones_max']} bloqueos={r['bd_esperas_bloqueo_max']} | envíos {r['envios_ok']}/{r['envios_en_bd']} sel {r['selecciones_ok']}/{r['decisiones_nuevas']} | 5xx={r['http_500']+r['http_503']} | {'CUMPLE' if r['cumple'] else 'NO CUMPLE: ' + ', '.join(k for k, v in c.items() if not v)}")
OUT.write_text(json.dumps(dict(criterios=CRIT, corridas=res), ensure_ascii=False, indent=1), encoding="utf-8")
