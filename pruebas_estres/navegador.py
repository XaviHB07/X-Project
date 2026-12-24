#!/usr/bin/env python3
"""Pruebas en navegador real (Chromium). Uso: navegador.py <base_url> <carpeta_capturas>
Datos ficticios. Cada comprobación imprime CORRECTO o FALLA."""
import json, sys, http.server, threading
from playwright.sync_api import sync_playwright
BASE, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
X = '<img src=x onerror="window.__xss=1"><script>window.__xss=1</script>"\'><svg onload=window.__xss=1>'
R = []
def ok(i, name, cond, det=""):
    R.append(dict(id=i, prueba=name, resultado="CORRECTO" if cond else "FALLA", detalle=str(det)[:300])); print(i, "|", name, "|", R[-1]["resultado"], "|", str(det)[:300])
def api(page, m, u, body=None):
    return page.evaluate("""async ([m,u,b]) => { const r = await fetch(u,{method:m,headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined}); return {s:r.status, j: await r.json().catch(()=>null)} }""", [m, u, body])
def session(br, errors):
    ctx = br.new_context(viewport={"width": 1280, "height": 900}); p = ctx.new_page()
    p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None); p.on("pageerror", lambda e: errors.append("pageerror " + str(e)))
    return ctx, p
def ui_login(p, u, pw, new=None, path="/"):
    p.goto(BASE + path); p.fill("#login-username", u); p.fill("#login-password", pw); p.click("#login-submit")
    if new:
        p.wait_for_selector("#password-change-form:visible"); p.fill("#new-password", new); p.fill("#confirm-new-password", new); p.click("#password-change-submit")
    p.wait_for_selector("#logout-button", state="visible", timeout=15000); p.wait_for_load_state("networkidle")
with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    e_adm, e_doc, e_est = [], [], []
    ca, adm = session(br, e_adm); ui_login(adm, "admin.carga", "Clave-Ficticia-Carga-01")
    ok("N-01", "Ingreso del Administrador por la interfaz", True)
    for name in ("Universidad " + X,): api(adm, "POST", "/institutions/universities", {"name": name})
    cy = api(adm, "POST", "/cycles", {"name": "Ciclo " + X, "starts_on": "2026-12-14"})["j"]
    co = api(adm, "POST", "/courses", {"name": "Curso " + X, "cycle_id": cy["id"]})["j"]["id"]
    t = api(adm, "POST", "/admin/teachers", {"dni": "47000001", "last_names": "Doc " + X, "first_names": "Ana", "email": "nav@ficticio.example", "course_ids": [co]})["j"]
    adm.reload(); adm.wait_for_load_state("networkidle"); adm.screenshot(path=f"{OUT}/administrador.png")
    cd, doc = session(br, e_doc); ui_login(doc, "47000001", t["temporary_password"], "Definitiva-Docente-Ficticia")
    ok("N-02", "Primer ingreso del docente con clave temporal y cambio obligatorio", api(doc, "GET", "/courses")["s"] == 200)
    st = api(doc, "POST", f"/courses/{co}/students", {"external_ref": "NAV01", "display_name": "Est " + X, "email": "e1@ficticio.example"})["j"]
    for i in (2, 3): api(doc, "POST", f"/courses/{co}/students", {"external_ref": f"NAV0{i}", "display_name": f"Estudiante {i}"})
    ses = api(doc, "POST", f"/courses/{co}/class-sessions", {"topic": "Tema " + X})["j"]
    run = api(doc, "POST", f"/courses/{co}/sessions/select", {"class_session_id": ses["id"], "k": 3, "method": "roulette"})["j"]
    api(doc, "POST", f"/courses/{co}/decision-runs/{run['decision_run_id']}/participations", {"participations": [{"student_id": i, "score": 3, "present": True, "grade_visible": True, "question": "P " + X, "comment": "C " + X} for i in run["selected_student_ids"]]})
    q = api(doc, "POST", f"/courses/{co}/quick-activities", {"title": "Quiz " + X, "mode": "live", "question_seconds": 60, "questions": [{"prompt": "Pregunta " + X, "options": ["A " + X, "B"], "correct_option": 0}]})["j"]
    q = api(doc, "POST", f"/courses/{co}/quick-activities/{q['id']}/publish", {"duration_minutes": 30})["j"]
    # recorrido por todas las pestañas visibles del docente
    doc.reload(); doc.wait_for_load_state("networkidle")
    visited = 0
    def click_all(sel):
        global visited
        for el in doc.query_selector_all(sel)[:30]:
            try:
                if el.is_visible() and el.is_enabled() and "logout" not in (el.get_attribute("id") or ""):
                    el.click(timeout=700); visited += 1; doc.wait_for_timeout(200)
            except Exception: pass
    click_all(".sidebar button, nav button")
    for s_ in doc.query_selector_all("select"):      # elige ciclo y curso donde haya
        try:
            if s_.is_visible() and len(s_.query_selector_all("option")) > 1: s_.select_option(index=1, timeout=700); doc.wait_for_timeout(400)
        except Exception: pass
    click_all(".sidebar button, nav button"); doc.click(".sidebar >> text=Sesiones y asistencia"); doc.wait_for_timeout(500)
    tabs = [t_ for t_ in ("#attendance-tab", "#participations-tab", "#groups-tab", "#materials-tab", "#quick-tab") if doc.is_visible(t_)]
    for t_ in tabs: doc.click(t_); visited += 1; doc.wait_for_timeout(500)
    doc.screenshot(path=f"{OUT}/docente.png")
    ok("N-03", "Recorrido de la interfaz del docente con marcas HTML en todos los textos", visited > 10 and len(tabs) == 5 and not doc.evaluate("window.__xss"), f"{visited} pulsaciones; pestañas del curso={len(tabs)}; código ejecutado={doc.evaluate('window.__xss')}")
    ce, est = session(br, e_est); ui_login(est, "NAV01", st["temporary_password"], "Definitiva-Estud-Ficticia", f"/?actividad={q['join_code']}")
    est.wait_for_timeout(1500)
    body = est.inner_text("body")
    ok("N-04", "El enlace del QR lleva al estudiante al quiz tras ingresar", "Quiz" in body, "")
    api(doc, "POST", f"/courses/{co}/quick-activities/{q['id']}/live/advance"); est.wait_for_timeout(2500); est.screenshot(path=f"{OUT}/estudiante_pregunta.png")
    opts = [b for b in est.query_selector_all("button") if b.is_visible() and "live" in ((b.get_attribute("class") or "") + (b.get_attribute("data-live-option") or ""))]
    if opts: opts[0].click(); est.wait_for_timeout(800)
    n = api(doc, "GET", f"/courses/{co}/quick-activities/{q['id']}/live")["j"]["answered_count"]
    if n == 0:
        for b in est.query_selector_all("#student-live button"):
            if b.is_visible(): print("boton", b.get_attribute("class"), b.get_attribute("id"))
    ok("N-05", "El estudiante responde el quiz en vivo desde la interfaz", n == 1, f"respuestas registradas={n}")
    api(doc, "POST", f"/courses/{co}/quick-activities/{q['id']}/live/advance"); est.wait_for_timeout(2500); est.screenshot(path=f"{OUT}/estudiante_resultado.png")
    api(doc, "POST", f"/courses/{co}/quick-activities/{q['id']}/live/advance"); est.wait_for_timeout(2500)
    ok("N-06", "Interfaz del estudiante: textos con marcas HTML no se ejecutan", not est.evaluate("window.__xss"), "")
    ok("N-07", "Interfaz del Administrador: textos con marcas HTML no se ejecutan", not adm.evaluate("window.__xss"), "")
    ok("N-08", "La cookie de sesión no es accesible desde JavaScript", est.evaluate("document.cookie") == "", est.evaluate("document.cookie"))
    store = est.evaluate("JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)])")
    ok("N-09", "El navegador no guarda claves ni tokens", "Definitiva" not in store and st["temporary_password"] not in store, store)
    normal = list(e_adm + e_doc + e_est)
    # CSP como segunda barrera: se inserta código a propósito
    blocked = est.evaluate("""() => { const d=document.createElement('div'); d.innerHTML='<img src=x onerror="window.__csp=1">'; document.body.append(d); const s=document.createElement('script'); s.textContent='window.__csp=2'; document.body.append(s); return new Promise(r=>setTimeout(()=>r(window.__csp===undefined),700)) }""")
    ok("N-10", "La CSP bloquea código insertado aunque fallara el escape", blocked)
    inj = [m for m in normal if "Content Security Policy" in m]
    ok("N-11", "El uso normal no infringe la CSP", not inj, inj[:3])
    js = [m for m in e_adm + e_doc + e_est if m.startswith("pageerror")]
    ok("N-12", "Sin errores de JavaScript", not js, js[:3])
    # otro sitio intenta incrustar la aplicación y enviar una escritura
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers()
            self.wfile.write(f"<iframe id=f src='{BASE}/'></iframe><form id=g method=post enctype='text/plain' target=o action='{BASE}/cycles'><input name='{{\"name\":\"CSRF\",\"x\":\"' value='\"}}'></form><iframe name=o></iframe>".encode())
        def log_message(self, *a): pass
    srv = http.server.HTTPServer(("127.0.0.1", 58990), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    evil = ca.new_page(); msgs = []; evil.on("console", lambda m: msgs.append(m.text)); codes = []
    evil.on("response", lambda r: codes.append((r.request.method, r.status)) if "/cycles" in r.url else None)
    evil.goto("http://localhost:58990/"); evil.wait_for_timeout(800); evil.evaluate("document.getElementById('g').submit()"); evil.wait_for_timeout(1000)
    ok("N-13", "Otro sitio no puede incrustar la aplicación", any("frame-ancestors" in m or "X-Frame-Options" in m for m in msgs), msgs[:1])
    names = [c["name"] for c in api(adm, "GET", "/cycles")["j"]]
    ok("N-14", "Un formulario de otro sitio no crea datos con la sesión del Administrador", "CSRF" not in names, codes)
    est.click("#logout-button"); est.wait_for_timeout(700); est.go_back() if False else est.reload(); est.wait_for_timeout(700)
    ok("N-15", "Tras cerrar sesión y recargar se pide ingresar de nuevo", est.is_visible("#login-form"), "")
    m = br.new_context(viewport={"width": 390, "height": 800}).new_page(); m.goto(BASE + "/"); r = m.reload(); sizes = m.evaluate("performance.getEntriesByType('resource').map(e=>[e.name.split('/').pop(), e.transferSize, e.decodedBodySize])"); m.screenshot(path=f"{OUT}/movil_ingreso.png")
    ok("N-16", "Segunda visita: los archivos se revalidan sin volver a descargarse", sum(s[1] for s in sizes) < 5000, f"{sum(s[1] for s in sizes)} bytes transferidos de {sum(s[2] for s in sizes)}")
    br.close()
json.dump(R, open(f"{OUT}/resultado.json", "w"), ensure_ascii=False, indent=1)
print("RESUMEN:", sum(x["resultado"] == "CORRECTO" for x in R), "de", len(R))
