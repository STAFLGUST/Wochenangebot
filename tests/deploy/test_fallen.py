#!/usr/bin/env python3
"""Falle für Angriffswerkzeuge (Caddyfile, Abschnitt „falle“) mit echtem Caddy in der Fassung des Betriebs und dem unveränderten
Caddyfile (nur ohne Zertifikate, Ziele auf eine Nachbildung der Anwendung umgeleitet, die Pfad, Host und Köpfe zurückgibt).

- Angriffspfade landen auf allen Hosts mit Anwendung bei waf_probe, die Keycloak-Hosts über den Host der Anmeldung
- auf dem Host der Anmeldung auch die nie erreichbare Verwaltung von Keycloak
- jede Datei und jede Seite, die es wirklich gibt, kommt nie in die Falle
- ein Pfad mit „&action=…“ kann die Aktion nicht austauschen
- /data bleibt gesperrt; Besucher-IP wird weitergegeben
Braucht Docker (wie die Prüfung des Caddyfile in der CI)."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

REPO = Path(__file__).resolve().parent.parent.parent
caddy = (REPO / "Caddyfile").read_text(encoding="utf-8")
IMAGE = re.search(r"^\s*image:\s*(caddy:\S+)", (REPO / "docker-compose.yml").read_text(encoding="utf-8"), re.MULTILINE).group(1)
res = []


def check(name, ok, info=""):
    res.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + (f"  {info}" if info and not ok else ""), flush=True)


if not shutil.which("docker"):
    check("Docker vorhanden (nötig für die Probe mit echtem Caddy)", False)
    sys.exit(1)

# Unverändertes Caddyfile, aber alle Hosts über einen HTTP-Port und die Ziele auf die Nachbildung
HOSTS = {"angebot-stafl.de": "app", "dashboard-stafl.de": "mitarbeiter", "crm.dashboard-stafl.de": "mitarbeiter", "login.dashboard-stafl.de": "keycloak"}
konfig = "{\n\tauto_https off\n\tadmin off\n\thttp_port 8080\n}\n" + caddy
for kopf in re.findall(r"^(?!\(|http:|\s|#)([^\n{]*(?:\{\$DOMAIN\}|dashboard-stafl\.de)[^\n]*) \{$", konfig, re.MULTILINE):
    konfig = konfig.replace(kopf + " {", ", ".join("http://" + h.strip() for h in kopf.split(",")) + " {", 1)
for ziel, port in (("app-mitarbeiter:80", 9002), ("keycloak:8080", 9003), ("app:80", 9001)):
    konfig = konfig.replace(ziel, f"127.0.0.1:{port}")
for port, name in ((9001, "app"), (9002, "mitarbeiter"), (9003, "keycloak")):
    konfig += f'\n:{port} {{\n\trespond "{name}|{{http.request.orig_uri}}|{{host}}|{{header.X-Forwarded-For}}|{{header.X-Stafl-Cdn}}"\n}}\n'
arbeit = Path(tempfile.mkdtemp(prefix="wa-fallen-"))
(arbeit / "Caddyfile").write_text(konfig, encoding="utf-8")
behaelter = f"wa-fallen-{int(time.time())}"
start = subprocess.run(["docker", "run", "-d", "--name", behaelter, "-e", "DOMAIN=angebot-stafl.de", "-p", "127.0.0.1::8080",
                        "-v", f"{arbeit / 'Caddyfile'}:/etc/caddy/Caddyfile:ro", IMAGE], capture_output=True, text=True)
if start.returncode != 0:
    check("Caddy startet", False, start.stderr[-300:])
    sys.exit(1)


class Ohne(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), Ohne())


def abruf(host, pfad):
    """(Status, Ziel, Pfad beim Ziel, Host beim Ziel, X-Forwarded-For)"""
    try:
        r = OPENER.open(urllib.request.Request(BASIS + pfad, headers={"Host": host}), timeout=10)
    except urllib.error.HTTPError as e:
        r = e
    teile = (r.read().decode("utf-8", "replace").split("|") + [""] * 5)[:5]
    return (r.code, *teile[:4])


def gefangen(host, pfad):
    st, ziel, uri, vhost, xff = abruf(host, pfad)
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(uri).query, keep_blank_values=True)
    if not uri.startswith("/api/index.php?") or q.get("action", [""])[-1] != "waf_probe":
        return False
    erwartet = ("app", "angebot-stafl.de") if host == "angebot-stafl.de" else ("mitarbeiter", "login.dashboard-stafl.de")
    return (ziel, vhost) == erwartet and xff != ""


try:
    port = subprocess.run(["docker", "port", behaelter, "8080"], capture_output=True, text=True).stdout.split()
    BASIS = f"http://{port[0]}" if port else ""
    for _ in range(100):
        try:
            if abruf("angebot-stafl.de", "/")[1] == "app":
                break
        except (urllib.error.URLError, OSError):
            time.sleep(0.1)
    angriff = ["/wp-login.php", "/wp-admin/", "/blog/wp-includes/wlwmanifest.xml", "/.env", "/.env.production", "/config/.env", "/.git/config", "/phpmyadmin/index.php",
               "/index.php", "/shell.php", "/a/b/c/x.php", "/vendor/phpunit/phpunit/src/Util/PHP/eval-stdin.php", "/backup.sql", "/site.bak", "/login.aspx", "/cgi-bin/luci",
               "/actuator/health", "/xmlrpc.php", "/.DS_Store", "/sicherung.tar.gz", "/_ignition/execute-solution"]
    for host in HOSTS:
        durch = [p for p in angriff if not gefangen(host, p)]
        check(f"{host}: alle Angriffspfade in der Falle", not durch, durch)
    admin = ["/admin", "/admin/master/console/", "/realms/master/protocol/openid-connect/auth", "/auth/admin/", "/metrics"]
    durch = [p for p in admin if not gefangen("login.dashboard-stafl.de", p)]
    check("Anmeldung: Verwaltung und Master-Realm von Keycloak in der Falle", not durch, durch)

    # Alles, was es wirklich gibt: Dateien der Anwendung (über Git, also ohne Daten) und Adressen der Seiten
    dateien = subprocess.run(["git", "-C", str(REPO), "ls-files", "app", "dashboard"], capture_output=True, text=True).stdout.split("\n")
    echte = ["/" + urllib.parse.quote(d.split("/", 1)[1]) for d in dateien if d.startswith("app/") and not re.search(r"\.php$|\.htaccess$|^app/data/", d)]
    echte += ["/dashboard/" + urllib.parse.quote(d.split("/", 1)[1]) for d in dateien if d.startswith("dashboard/")]
    echte += sorted({e.rsplit("/", 1)[0] + "/" for e in echte})
    echte += ["/", "/admin/?ansicht=importe", "/import", "/oidc/callback?code=a&state=b", "/api/?action=status", "/api/index.php?action=offer", "/karte/karte.pmtiles",
              "/kontakt/", "/impressum/", "/favicon.ico", "/robots.txt", "/.well-known/security.txt", "/apple-touch-icon.png", "/?vergleich=aenderungen", "/einzelangebot"]
    for host in ("angebot-stafl.de", "crm.dashboard-stafl.de"):
        falsch = [p for p in echte if "waf_probe" in abruf(host, p)[2]]
        check(f"{host}: {len(echte)} echte Adressen nie in der Falle", len(echte) > 200 and not falsch, falsch[:5])
    kc = ["/resources/x/login/stafl/css/login.css", "/realms/mitarbeiter/.well-known/openid-configuration", "/realms/mitarbeiter/protocol/openid-connect/certs"]
    check("Anmeldung: Seiten und Dateien von Keycloak unverändert", all(abruf("login.dashboard-stafl.de", p)[1] == "keycloak" for p in kc), [abruf("login.dashboard-stafl.de", p) for p in kc])
    check("Anmeldung: Startadresse führt weiter zum Dashboard", abruf("login.dashboard-stafl.de", "/")[0] == 302)

    # Pfad mit eigener „action“, kodiert und unkodiert: PHP nimmt die letzte Angabe
    tausch = ["/wp-login.php&action=offer", "/wp-login.php%26action=offer", "/wp-login.php%3Faction=offer", "/wp-login.php?action=offer", "/wp-login.php%23&action=status"]
    durch = [(p, abruf("angebot-stafl.de", p)[2]) for p in tausch if not gefangen("angebot-stafl.de", p)]
    check("Aktion lässt sich über den Pfad nicht austauschen", not durch, durch)
    check("/data bleibt gesperrt (404 von Caddy)", all(abruf(h, p)[:2] == (404, "") for h in ("angebot-stafl.de", "crm.dashboard-stafl.de") for p in ("/data", "/data/nutzer", "/data/.storage.lock")))
finally:
    subprocess.run(["docker", "rm", "-f", behaelter], capture_output=True)
    shutil.rmtree(arbeit, ignore_errors=True)
print(f"{sum(res)}/{len(res)} Prüfungen bestanden")
sys.exit(0 if all(res) else 1)
