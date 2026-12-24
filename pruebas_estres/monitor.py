#!/usr/bin/env python3
"""Muestrea CPU y memoria del proceso servidor y conexiones/transacciones de PostgreSQL. Salida CSV."""
import os, sys, time, csv, psycopg
pid, dsn, out = int(sys.argv[1]), sys.argv[2], sys.argv[3]
tck = os.sysconf("SC_CLK_TCK"); conn = psycopg.connect(dsn, autocommit=True)
with open(out, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["t", "cpu_s", "rss_mb", "hilos", "bd_conexiones", "bd_activas", "bd_esperando_bloqueo", "bd_transacciones", "bd_deadlocks", "bd_conflictos"])
    while os.path.exists(f"/proc/{pid}"):
        try:
            p = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split(); st = open(f"/proc/{pid}/status").read()
            rss = int(next(l for l in st.splitlines() if l.startswith("VmRSS")).split()[1]) / 1024
            th = int(next(l for l in st.splitlines() if l.startswith("Threads")).split()[1])
            a = conn.execute("select count(*), count(*) filter (where state<>'idle'), count(*) filter (where wait_event_type='Lock') from pg_stat_activity where datname=current_database() and pid<>pg_backend_pid()").fetchone()
            b = conn.execute("select xact_commit+xact_rollback, deadlocks, conflicts from pg_stat_database where datname=current_database()").fetchone()
            w.writerow([round(time.time(), 2), (int(p[11]) + int(p[12])) / tck, round(rss, 1), th, *a, *b]); f.flush()
        except Exception: break
        time.sleep(1)
