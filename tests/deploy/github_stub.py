"""Minimaler Ersatz für die GitHub-API im Deploy-Test: liefert Release- und CI-Läufe aus einer Zustandsdatei."""
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

STATE = sys.argv[2]


class H(BaseHTTPRequestHandler):
    ci_abfragen = 0   # „ci_leer“: so viele CI-Abfragen antworten zuerst mit leerer Liste (kommt bei GitHub vor)

    def log_message(self, *a):
        pass

    def do_GET(self):
        st = json.load(open(STATE))
        u = urlparse(self.path); q = parse_qs(u.query)
        if self.headers.get('Authorization') != 'Bearer test-token':
            self.send_response(401); self.end_headers(); return
        if u.path.endswith('/actions/workflows/release.yml/runs'):
            # „laeufe“: mehrere Läufe in genau dieser Reihenfolge (wie eine falsch sortierte Antwort von GitHub),
            # je {"sha": …, "t": Startzeit}; sonst ein Lauf für „release“
            laeufe = st.get('laeufe') or ([{'sha': st['release'], 't': '2026-01-01T00:00:00Z'}] if st.get('release') else [])
            # Lauf-Kennungen ab 10
            runs = [{'id': 10 + i, 'head_sha': l['sha'], 'head_branch': st.get('release_branch', 'main'), 'path': '.github/workflows/release.yml',
                     'event': 'workflow_dispatch', 'conclusion': 'success', 'created_at': l['t']} for i, l in enumerate(laeufe)]
        elif u.path.endswith('/actions/workflows/ci.yml/runs'):
            sha = q.get('head_sha', [''])[0]
            H.ci_abfragen = H.ci_abfragen + 1 if st.get('ci_leer') else 0
            da = sha in st.get('ci_ok', []) and (not st.get('ci_leer') or H.ci_abfragen > st['ci_leer'])
            runs = [{'id': 2, 'head_sha': sha, 'head_branch': 'main', 'event': 'push', 'conclusion': 'success'}] if da else []
        elif u.path.endswith('/approvals'):
            # Freigaben eines Release-Laufs: „freigaben“ als Liste [Konto, Zustand, Umgebung]; ohne Angabe vom Inhaber „x“ freigegeben
            body = json.dumps([{'state': z, 'user': {'login': k}, 'environments': [{'name': n}]} for k, z, n in st.get('freigaben', [['X', 'approved', 'produktion']])]).encode()
            self.send_response(st.get('freigaben_status', 200)); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body); return
        elif u.path.endswith('/actions/runs/2/jobs'):
            # Aufträge des CI-Laufs: „auftraege“ (nur für die Automatik von Bedeutung)
            jobs = [{'name': n, 'conclusion': c} for n, c in st.get('auftraege', [])]
            body = json.dumps({'total_count': len(jobs), 'jobs': jobs}).encode()
            self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body); return
        else:
            self.send_response(404); self.end_headers(); return
        body = json.dumps({'total_count': len(runs), 'workflow_runs': runs}).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body)


HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
