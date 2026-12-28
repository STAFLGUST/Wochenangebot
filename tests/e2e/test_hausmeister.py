"""Modul Hausmeister (app/module/hausmeister/, Oberfläche hausmeister.intern, Auftrag des Inhabers 28.12.2026): Aufgaben mit
Fotos einstellen und abarbeiten.
Geprüft: Register; Rechte serverseitig (ohne Anmeldung 401, ohne Modulzugang und je fehlendem Recht 403, fremde Aufgabe 404 –
auch ihre Fotos, CSRF, Lesen nur mit GET-Aktionen); Einstellen (Pflichtangaben, Grenzen, doppelt abgeschickt = eine Aufgabe);
jeder Schritt mit Stand, Verlauf, Berechtigung und veraltetem Stand (409); Ändern mit Fassung; Orte; Fotos (Prüfung des
Inhalts, fremder Upload, private Auslieferung mit 304); E-Mails (nur wer Bescheid braucht, nie über das eigene Tun);
Startseite; Oberfläche am PC und mit dem Finger bei 390 px, hell und dunkel. Läuft gegen den Test-Mailserver."""
import base64
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
from kunden_hilfe import API, B, Client
from smtp_test import TestSmtp
from umgebung import REPO, SH, SMTP_PORT, WORK, datenordner, until

PW = 'Sicheres-Passwort-1'
JPEG = ('/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDABsSFBcUERsXFhceHBsgKEIrKCUlKFE6PTBCYFVlZF9VXVtqeJmBanGQc1tdhbWGkJ6jq62rZ4C8ybqmx5moq6T/2wBDARweHigjKE4rK06kbl1upKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSk'
        'pKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKT/wAARCAAIAAgDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2Jy'
        'ggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEB'
        'AQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaH'
        'iImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCtRRRWJqf/2Q==')
res = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:400]) if i and not c else ''))


smtp = TestSmtp(SMTP_PORT, password='Test-Postfach-1')
A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)

# ---------- Register ----------
ms = A.call('module_status')[1]
m = next((x for x in ms['module'] if x['id'] == 'hausmeister'), None)
check('Register: Modul Hausmeister im Bereich „Anwendungen“ mit eigenem Zeichen', m and m['dashboard'] and m.get('gruppe') == 'anwendungen' and m['icon'] == 'wrench', m)

# ---------- Mitarbeiter ----------
USERS = {'mia': ('Mia Melder', ['hausmeister.melden']), 'moritz': ('Moritz Melder', ['hausmeister.melden']),
         'hans': ('Hans Hausmeister', ['hausmeister.bearbeiten']), 'vera': ('Vera Verwaltung', ['hausmeister.verwalten']), 'ole': ('Ole Ohne', [])}
uid = {}
for user, (name, grant) in USERS.items():
    A.call('user_save', {'id': '', 'name': name, 'username': user, 'role': 'viewer', 'active': True, 'password': 'Leser-Zugang-55', 'mustChange': False, 'email': f'{user}@example.org'})
    uid[user] = next(u['id'] for u in A.call('users')[1]['users'] if u['username'] == user)
    A.call('user_save', {'id': uid[user], 'name': name, 'role': 'viewer', 'active': True, 'email': f'{user}@example.org', 'grant': grant, 'deny': []})

# Bis zur produktiven Freigabe (eigener PR mit der Adresse) läuft das Modul hier im Testbetrieb; alle Testkonten sind Tester
admin_id = next(u['id'] for u in A.call('users')[1]['users'] if u['username'] == 'admin')
check('vor der Freigabe ist das Modul auch für Administratoren zu (GR-102)', A.call('hausmeister_start')[0] == 404)
check('Testbetrieb eingerichtet', A.call('modul_freigabe_save', {'bereich': 'hausmeister.intern', 'freigabe': 'test', 'grund': 'Test'})[0] == 200
      and A.call('modul_tester_save', {'bereich': 'hausmeister.intern', 'tester': [admin_id, *uid.values()], 'grund': 'Test'})[0] == 200)


def login(user):
    c = Client('198.51.100.' + str(10 + list(USERS).index(user)))
    code, r = c.call('login', {'username': user, 'password': 'Leser-Zugang-55'})
    assert code == 200, (user, code, r)
    return c


MIA, MORITZ, HANS, VERA, OLE = (login(u) for u in USERS)
P = Client('198.51.100.99')   # nicht angemeldet
perms = lambda c: {p for p in c.call('status')[1]['user']['perms'] if p.startswith('hausmeister.')}
check('Rechte bauen aufeinander auf: ein Häkchen genügt',
      perms(MIA) == {'hausmeister.zugang', 'hausmeister.melden'} and perms(HANS) == perms(MIA) | {'hausmeister.bearbeiten'} and perms(VERA) == perms(HANS) | {'hausmeister.verwalten'} and not perms(OLE),
      (perms(MIA), perms(HANS), perms(VERA), perms(OLE)))
kat = {p['key']: p for p in A.call('rechte')[1]['catalog'] if p['key'].startswith('hausmeister.')}
check('keine Rolle hat die Rechte von sich aus', len(kat) == 4 and all(p['default'] == [] for p in kat.values()), kat)

SCHREIBEND = ['hausmeister_foto_hochladen', 'hausmeister_einstellen', 'hausmeister_schritt', 'hausmeister_aendern', 'hausmeister_orte_save']
LESEND = ['hausmeister_start', 'hausmeister_erledigt', 'hausmeister_am_ort', 'hausmeister_aufgabe', 'hausmeister_foto']
check('ohne Anmeldung: keine Aktion', all(P.call(a, None if a in LESEND else {})[0] == 404 for a in LESEND + SCHREIBEND))
check('ohne Recht: jede Aktion 403', all(OLE.call(a, None if a in LESEND else {})[0] == 403 for a in LESEND + SCHREIBEND))
check('nur „melden“: Liste der erledigten und Orte 403', MIA.call('hausmeister_erledigt')[0] == 403 and MIA.call('hausmeister_orte_save', {'rev': 0, 'orte': []})[0] == 403)
check('„bearbeiten“ ohne „verwalten“: Orte 403', HANS.call('hausmeister_orte_save', {'rev': 0, 'orte': []})[0] == 403)
echt, MIA.csrf = MIA.csrf, 'falsch'
check('ohne gültiges CSRF-Token: Schreiben abgelehnt', MIA.call('hausmeister_einstellen', {})[0] == 403)
MIA.csrf = echt
check('Schreiben per GET abgelehnt', all(MIA.call(a)[0] == 405 for a in SCHREIBEND), [MIA.call(a)[0] for a in SCHREIBEND])

# ---------- Orte ----------
code, r = VERA.call('hausmeister_orte_save', {'rev': 0, 'orte': ['Kühlhaus 1', ' Kühlhaus  2 ', 'kühlhaus 1', 'Hof']})
check('Orte: Reihenfolge bleibt, doppelte und überzählige Leerzeichen entfallen', code == 200 and r['orte'] == ['Kühlhaus 1', 'Kühlhaus 2', 'Hof'] and r['orteRev'] == 1, r)
check('Orte: veralteter Stand 409', VERA.call('hausmeister_orte_save', {'rev': 0, 'orte': []})[0] == 409)
check('Orte: Name fehlt oder zu lang 422', all(VERA.call('hausmeister_orte_save', {'rev': 1, 'orte': [o]})[0] == 422 for o in ['', 'x' * 61, 5]))

# ---------- Einstellen ----------
N = iter(range(1, 1000))


def aufgabe(**mehr):
    return {'schluessel': f'{next(N):032x}', 'titel': 'Tür schließt nicht', 'ort': 'Kühlhaus 1', 'eile': 'woche', 'termin': '', 'text': '', 'fotos': [], **mehr}


def neu(c, **mehr):
    code, r = c.call('hausmeister_einstellen', aufgabe(**mehr))
    assert code == 200, (code, r)
    return r['aufgabe']


def foto(c, daten=JPEG, groesse=None):
    return c.call('hausmeister_foto_hochladen', {'groesse': len(base64.b64decode(daten)) if groesse is None else groesse, 'daten': daten})


def paar(c):
    return {'gross': foto(c)[1]['foto'], 'klein': foto(c)[1]['foto']}


def schritt(c, a, s, **mehr):
    return c.call('hausmeister_schritt', {'schluessel': f'{next(N):032x}', 'id': a['id'], 'schritt': s, **mehr})


falsch = {'ohne Titel': {'titel': ' '}, 'Titel zu lang': {'titel': 'x' * 121}, 'ohne Ort': {'ort': ''}, 'unbekannte Eile': {'eile': 'x'}, 'Eile als Liste': {'eile': []},
          'Termin gibt es nicht': {'termin': '2027-02-30'}, 'Text zu lang': {'text': 'x' * 2001}, 'Schlüssel fehlt': {'schluessel': ''}, 'Fotos keine Liste': {'fotos': {'a': 1}},
          'zu viele Fotos': {'fotos': [{'gross': 'a', 'klein': 'b'}] * 11}, 'unbekanntes Foto': {'fotos': [{'gross': 'a' * 24, 'klein': 'b' * 24}]}}
for name, mehr in falsch.items():
    code, r = MIA.call('hausmeister_einstellen', aufgabe(**mehr))
    check(f'Einstellen abgelehnt: {name}', code == 422 and r.get('error'), (code, r))
check('nichts davon ist gespeichert', HANS.call('hausmeister_start')[1]['zuTun'] == [])

b1 = aufgabe(text='Sie klemmt oben.\nSeit heute früh.', fotos=[paar(MIA), paar(MIA)])
code, r = MIA.call('hausmeister_einstellen', b1)
a1 = r.get('aufgabe', {})
check('Aufgabe eingestellt: Nummer 1, offen, zwei Fotos, Verlauf mit Namen', code == 200 and a1['nr'] == 1 and a1['stand'] == 'offen' and a1['eigen'] and len(a1['verlauf']) == 1
      and a1['verlauf'][0]['von'] == 'Mia Melder' and len(a1['verlauf'][0]['fotos']) == 2 and a1['text'] == 'Sie klemmt oben.\nSeit heute früh.', r)
code, r = MIA.call('hausmeister_einstellen', b1)
check('dasselbe Formular ein zweites Mal: dieselbe Aufgabe, keine zweite', code == 200 and r['neu'] is False and r['aufgabe']['id'] == a1['id'] and len(HANS.call('hausmeister_start')[1]['zuTun']) == 1, r)

# ---------- Fotos ----------
check('Foto: kein Bild, falsche Größe, zu groß → 422', foto(MIA, base64.b64encode(b'<script>alert(1)</script>').decode())[0] == 422 and foto(MIA, groesse=5)[0] == 422
      and foto(MIA, groesse=9999)[0] == 422 and foto(MIA, groesse=50_000_000)[0] == 422)
fremd = paar(MORITZ)
check('Foto: Upload eines anderen lässt sich nicht verwenden', MIA.call('hausmeister_einstellen', aufgabe(fotos=[fremd]))[0] == 422)
gut = paar(MIA)
code, r = MIA.call('hausmeister_einstellen', aufgabe(fotos=[gut, {'gross': 'a' * 24, 'klein': 'b' * 24}]))
check('Foto: fehlt eines auf dem Server, sagt die Antwort das eigens – die übrigen bleiben verwendbar', code == 422 and r['code'] == 'fotos_fehlen'
      and MIA.call('hausmeister_schritt', {'schluessel': 'c' * 32, 'id': a1['id'], 'schritt': 'vermerk', 'fotos': [gut]})[0] == 200, r)


def bild(c, a, f, klein=False, kopf=None):
    req = urllib.request.Request(API + f'hausmeister_foto&id={a["id"]}&foto={f}' + ('&klein=1' if klein else ''), headers={'X-Forwarded-For': c.ip, **(kopf or {})})
    try:
        return c.http.open(req)
    except urllib.error.HTTPError as e:
        return e


f1 = a1['verlauf'][0]['fotos'][0]
r = bild(MIA, a1, f1)
check('Foto: Einsteller und Hausmeister sehen es, als Bild und nie öffentlich zwischengespeichert',
      r.code == 200 and r.read() == base64.b64decode(JPEG) and r.headers['Content-Type'] == 'image/jpeg' and r.headers['Cache-Control'] == 'private, no-cache'
      and r.headers['X-Content-Type-Options'] == 'nosniff' and bild(HANS, a1, f1, True).code == 200, dict(r.headers))
check('Foto: unverändert → 304 ohne Inhalt, aber weiter nur mit Berechtigung', bild(MIA, a1, f1, kopf={'If-None-Match': r.headers['ETag']}).code == 304
      and bild(MORITZ, a1, f1, kopf={'If-None-Match': r.headers['ETag']}).code == 404 and bild(P, a1, f1).code == 404)
a2 = neu(MORITZ, titel='Lampe flackert', ort='Hof', eile='zeit', fotos=[fremd])
check('Foto: nur über seine eigene Aufgabe erreichbar', bild(MORITZ, a2, f1).code == 404 and bild(HANS, a2, f1).code == 404)

sys.path.insert(0, os.path.join(REPO, 'deploy'))
from dateien_sichern import verweise   # noqa: E402
v, _ = verweise(Path(datenordner('hausmeister-aufgaben')))
check('Sicherung kennt jedes Foto und jedes Vorschaubild (Größe und Prüfsumme)', sum(d == 'hausmeister-aufgaben' for d, _, _ in v.values()) == 8 and v.get(f1), v)

# ---------- Was jeder sieht ----------
check('fremde Aufgabe gibt es für andere Melder nicht (404)', MORITZ.call('hausmeister_aufgabe&id=' + a1['id'])[0] == 404 and schritt(MORITZ, a1, 'vermerk', text='x')[0] == 404
      and MORITZ.call('hausmeister_aendern', {'id': a1['id'], 'r': 1, **aufgabe()})[0] == 404 and MIA.call('hausmeister_aufgabe&id=gibtesnicht')[0] == 404)
s = MIA.call('hausmeister_start')[1]
check('Melder: nur eigene Meldungen, keine Liste „Zu tun“', s['zuTun'] is None and [a['id'] for a in s['meine']] == [a1['id']] and not s['bearbeiten'] and not s['verwalten'], s)
check('Melder: fremde Aufgaben nur als Hinweis zum gewählten Ort, nur Titel und Stand', 'Lampe' not in str(s) and MIA.call('hausmeister_am_ort&ort=hof')[1]['aufgaben'] == [{'titel': 'Lampe flackert', 'stand': 'offen'}]
      and MIA.call('hausmeister_am_ort')[1]['aufgaben'] == [], MIA.call('hausmeister_am_ort&ort=hof')[1])
a3 = neu(MIA, titel='Rampe defekt', eile='sofort', ort='Rampe 2', text='Fährt nicht hoch.')
a4 = neu(MIA, titel='Regal anbringen', eile='woche', termin='2027-01-05')
check('Zu tun: nach Eile, dann Termin, dann Alter', [a['nr'] for a in HANS.call('hausmeister_start')[1]['zuTun']] == [a3['nr'], a4['nr'], a1['nr'], a2['nr']],
      [(a['nr'], a['eile'], a['termin']) for a in HANS.call('hausmeister_start')[1]['zuTun']])

# ---------- E-Mail bei „Sofort“ ----------
until(lambda: len(smtp.messages) >= 2)
an = sorted(m['to'][0] for m in smtp.messages)
check('„Sofort“: E-Mail an alle mit „bearbeiten“, nicht an den Administrator und nicht bei anderer Eile', an == ['hans@example.org', 'vera@example.org'], an)
check('E-Mail nennt Aufgabe, Ort und führt zur Aufgabe', 'Rampe defekt' in smtp.messages[0]['subject'] and 'Rampe 2' in smtp.messages[0]['text'] and f'#aufgabe/{a3["id"]}' in smtp.messages[0]['text'], smtp.messages[0]['text'])


def mails(n):
    """Die nächsten n E-Mails als (Empfänger, Betreff); danach ist der Postkorb leer"""
    until(lambda: len(smtp.messages) >= n)
    l = [(m['to'][0], m['subject']) for m in smtp.messages]
    smtp.messages.clear()
    return l


mails(2)

# ---------- Schritte ----------
check('Melder darf nicht abarbeiten (403)', all(schritt(MIA, a1, s, grund='material')[0] == 403 for s in ('anfangen', 'warten', 'erledigen')))
check('Hausmeister darf fremde Aufgaben nicht zurückziehen (403)', schritt(HANS, a1, 'zurueckziehen')[0] == 403)
check('unbekannter Schritt oder ohne Schlüssel 422', schritt(HANS, a1, 'loeschen')[0] == 422 and schritt(HANS, a1, ['anfangen'])[0] == 422 and schritt(HANS, a1, 'anfangen', schluessel='x')[0] == 422)
doppelt = {'schluessel': 'd' * 32, 'text': 'nur einmal', 'fotos': [paar(HANS)]}
x, y = schritt(HANS, a1, 'vermerk', **doppelt), schritt(HANS, a1, 'vermerk', **doppelt)
check('derselbe Schritt ein zweites Mal (Antwort verloren): schon gespeichert, kein zweiter Eintrag', x[0] == 200 and x[1]['neu'] is True and y[0] == 200 and y[1]['neu'] is False and y[1]['aufgabe']['verlauf'] == x[1]['aufgabe']['verlauf'], y)
code, r = MIA.call('hausmeister_aendern', {'id': a1['id'], 'r': 1, **aufgabe(titel='Kühlhaustür schließt nicht')})
check('Einsteller ändert, solange niemand angefangen hat; im Verlauf steht, was', code == 200 and r['aufgabe']['titel'] == 'Kühlhaustür schließt nicht' and r['aufgabe']['r'] == 2
      and r['aufgabe']['verlauf'][-1]['text'] == 'Aufgabe, Beschreibung', r)
check('Ändern: veraltete Fassung 409', MIA.call('hausmeister_aendern', {'id': a1['id'], 'r': 1, **aufgabe()})[0] == 409)
code, r = schritt(HANS, a1, 'anfangen')
check('Anfangen → in Arbeit', code == 200 and r['aufgabe']['stand'] == 'arbeit' and 'anfangen' not in r['aufgabe']['moeglich'], r)
check('Anfangen ein zweites Mal 409', schritt(HANS, a1, 'anfangen')[0] == 409)
check('in Arbeit: Einsteller ändert nicht mehr (409), „verwalten“ schon', MIA.call('hausmeister_aendern', {'id': a1['id'], 'r': 2, **aufgabe()})[0] == 409
      and not MIA.call('hausmeister_aufgabe&id=' + a1['id'])[1]['aufgabe']['aenderbar'] and VERA.call('hausmeister_aendern', {'id': a1['id'], 'r': 2, **aufgabe(titel='Kühlhaustür klemmt')})[0] == 200)
check('Wartet: ohne Grund und Rückfrage ohne Frage 422', schritt(HANS, a1, 'warten')[0] == 422 and schritt(HANS, a1, 'warten', grund='rueckfrage')[0] == 422)
code, r = schritt(HANS, a1, 'warten', grund='material', text='Dichtung bestellt')
check('Wartet auf Material: keine E-Mail', code == 200 and r['aufgabe']['stand'] == 'wartet' and r['aufgabe']['grund'] == 'material' and schritt(MIA, a1, 'antworten', text='x')[0] == 409, r)
code, r = schritt(HANS, a1, 'warten', grund='rueckfrage', text='Welche Seite klemmt?')
check('Rückfrage → der Einsteller bekommt eine E-Mail', code == 200 and r['aufgabe']['letzter'] == {'von': 'Hans Hausmeister', 'text': 'Welche Seite klemmt?'} and mails(1) == [('mia@example.org', 'Rückfrage zu Ihrer Aufgabe: Kühlhaustür klemmt')], r)
check('Startseite: Rückfrage beim Einsteller, eilige Aufgabe beim Hausmeister',
      any('Rückfrage beantworten: Kühlhaustür klemmt' == x['titel'] for x in MIA.call('start_heute')[1]['punkte']) and any(x['titel'] == 'Rampe defekt' for x in HANS.call('start_heute')[1]['punkte']),
      (MIA.call('start_heute')[1].get('punkte'), HANS.call('start_heute')[1].get('punkte')))
check('Antworten: ohne Text 422', schritt(MIA, a1, 'antworten')[0] == 422)
code, r = schritt(MIA, a1, 'antworten', text='Die linke Seite.')
check('Antwort → wieder offen, der Hausmeister bekommt eine E-Mail', code == 200 and r['aufgabe']['stand'] == 'offen' and r['aufgabe']['grund'] == '' and mails(1) == [('hans@example.org', 'Antwort auf Ihre Rückfrage: Kühlhaustür klemmt')], r)
check('Vermerk: leer 422, Einsteller und Hausmeister dürfen', schritt(HANS, a1, 'vermerk')[0] == 422 and schritt(HANS, a1, 'vermerk', fotos=[paar(HANS)])[0] == 200 and schritt(MIA, a1, 'vermerk', text='Danke!')[0] == 200)
code, r = schritt(HANS, a1, 'erledigen', text='Dichtung getauscht', fotos=[paar(HANS)])
e1 = r.get('aufgabe', {})
check('Erledigt mit Foto: vorher und nachher, E-Mail an den Einsteller', code == 200 and e1['stand'] == 'erledigt' and e1['erledigt']['text'] == 'Dichtung getauscht' and e1['foto'] == f1
      and e1['nachher'] == e1['verlauf'][-1]['fotos'][0] and mails(1) == [('mia@example.org', 'Erledigt: Kühlhaustür klemmt')], r)
check('Wieder öffnen: ohne Text 422', schritt(MIA, a1, 'oeffnen')[0] == 422)
code, r = schritt(MIA, a1, 'oeffnen', text='Klemmt schon wieder')
check('Einsteller öffnet wieder → offen, E-Mail an den Hausmeister, der sie erledigt hat', code == 200 and r['aufgabe']['stand'] == 'offen' and mails(1) == [('hans@example.org', 'Noch nicht in Ordnung: Kühlhaustür klemmt')], r)
check('erneut erledigt', schritt(HANS, a1, 'erledigen')[0] == 200 and len(mails(1)) == 1)
code, r = schritt(MIA, a4, 'zurueckziehen')
check('Zurückziehen: verschwindet aus allen Listen; niemand war daran, also keine E-Mail', code == 200 and r['aufgabe']['moeglich'] == [] and a4['id'] not in str(HANS.call('hausmeister_start')[1]) and a4['id'] not in str(MIA.call('hausmeister_start')[1]), r)
eigene = neu(HANS, titel='Werkbank aufräumen', eile='zeit')
check('eigene Aufgabe des Hausmeisters erledigt: keine E-Mail an sich selbst', schritt(HANS, eigene, 'erledigen')[0] == 200 and mails(0) == [])
r = HANS.call('hausmeister_erledigt&q=')[1]
check('Erledigt: zuletzt erledigte zuerst, Suche über Titel, Ort und Namen', [a['nr'] for a in r['aufgaben']] == [eigene['nr'], a1['nr']] and r['anzahl'] == 2
      and [a['nr'] for a in HANS.call('hausmeister_erledigt&q=Mia%20klemmt')[1]['aufgaben']] == [a1['nr']], r)
log = str(A.call('log')[1])
check('Protokoll nennt Aufgabe und Schritt', 'Aufgabe 1 „Kühlhaustür klemmt“ (Kühlhaus 1) – Erledigt' in log and 'Hausmeister: Orte gespeichert (3)' in log)

# ---------- Wartung der Oberfläche (GR-107) ----------
A.call('modul_wartung_save', {'bereich': 'hausmeister.intern', 'active': True, 'grund': 'Test'})
check('Wartung: Mitarbeiter 503, Administrator arbeitet weiter', MIA.call('hausmeister_start')[0] == 503 and MIA.call('hausmeister_einstellen', aufgabe())[0] == 503 and A.call('hausmeister_start')[0] == 200)
A.call('modul_wartung_save', {'bereich': 'hausmeister.intern', 'active': False, 'grund': ''})

# ---------- Oberfläche ----------
FOTO = os.path.join(WORK, 'hausmeister-{}.png')
MALEN = """([w, h, farbe, text]) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d');
  const g = x.createLinearGradient(0, 0, w, h); g.addColorStop(0, farbe); g.addColorStop(1, '#2b3a44'); x.fillStyle = g; x.fillRect(0, 0, w, h);
  x.fillStyle = 'rgba(255,255,255,.75)'; x.fillRect(w * .32, h * .18, w * .36, h * .82); x.fillStyle = farbe; x.fillRect(w * .62, h * .55, w * .03, h * .1);
  x.fillStyle = '#fff'; x.font = `600 ${h / 12}px sans-serif`; x.fillText(text, w * .04, h * .12); return c.toDataURL('image/png').split(',')[1]; }"""
QUER = 'document.documentElement.scrollWidth <= innerWidth'

with sync_playwright() as pw:
    br = pw.chromium.launch()
    errs = []

    def seite(user, ziel='', handy=False, schema='light'):
        ctx = br.new_context(viewport={'width': 390, 'height': 844} if handy else {'width': 1440, 'height': 900}, color_scheme=schema, has_touch=handy, is_mobile=handy, device_scale_factor=2 if handy else 1)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)   # abgelehnte Aktionen sind Teil des Tests
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', 'Leser-Zugang-55'); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/hausmeister/' + ziel)
        return pg

    o = seite('ole'); o.wait_for_selector('#hm-err:not([hidden])')
    check('Seite ohne Zugang: Hinweis statt Inhalt, nicht in der Seitenleiste', o.is_hidden('#hm-app') and o.locator('#r-leiste [data-modul="hausmeister"]').count() == 0, o.inner_text('#hm-err'))
    for name, breite, hoehe, farbe, text in [('vorher', 2400, 1800, '#8a5a3c', 'vorher'), ('nachher', 1800, 2400, '#3c7a5a', 'nachher')]:
        with open(FOTO.format(name), 'wb') as f:
            f.write(base64.b64decode(o.evaluate(MALEN, [breite, hoehe, farbe, text])))
    with open(FOTO.format('kaputt'), 'wb') as f:
        f.write(b'kein Bild')
    o.context.close()

    # Melder am Handy
    h = seite('mia', '#meine/neu', handy=True)
    h.wait_for_selector('#dlg-melden[open]')
    check('Handy: „Aufgabe einstellen“ aus der Schnellaktion öffnet das Formular', h.is_visible('.hm-fotoknopf.kamera') and h.get_attribute('.kamera input', 'capture') == 'environment' and h.evaluate(QUER))
    check('Handy: Melder sieht keine Reiter', h.is_hidden('#hm-reiter'))
    h.click('#me-ok'); h.wait_for_function("document.querySelector('#me-fehler').textContent.startsWith('Bitte')")
    check('Formular: fehlende Angabe wird benannt', 'Was ist zu tun' in h.inner_text('#me-fehler'), h.inner_text('#me-fehler'))
    h.set_input_files('.hm-fotoknopf:not(.kamera) input >> nth=0', [FOTO.format('vorher'), FOTO.format('kaputt')])
    h.wait_for_selector('#me-fotos li.da'); h.wait_for_selector('#me-fotos li.kaputt')
    check('Fotos: gutes ist hochgeladen, unlesbares steht mit Meldung, ohne „Erneut“', h.locator('#me-fotos li.da').count() == 1 and h.locator('#me-fotos .hm-erneut').count() == 0 and 'nicht lesen' in h.inner_text('#me-fotos .hm-meldung'))
    h.fill('#me-was', 'Rolltor klemmt'); h.select_option('#me-ort', label='Kühlhaus 2')
    h.wait_for_selector('#dlg-melden:not([data-busy])'); h.click('#me-ok'); h.wait_for_function("document.querySelector('#me-fehler').textContent.includes('Foto')")
    check('Einstellen wartet, bis jedes Foto da oder entfernt ist', h.locator('#dlg-melden[open]').count() == 1)
    h.click('#me-fotos li.kaputt .hm-weg')
    check('Foto entfernt: die Meldung ist weg', h.inner_text('#me-fehler') == '' and h.inner_text('#me-fotos .hm-meldung') == '')
    h.select_option('#me-ort', label='Anderer Ort …')
    check('„Anderer Ort“ öffnet ein freies Feld', h.is_visible('#me-ort-frei'))
    h.fill('#me-ort-frei', 'hof'); h.wait_for_selector('#me-schon:not([hidden])')
    check('Hinweis: am selben Ort schon gemeldet', 'Lampe flackert' in h.inner_text('#me-schon'), h.inner_text('#me-schon'))
    h.fill('#me-ort-frei', 'Halle <b>3</b>'); h.click('#me-eile label:has-text("Sofort")')
    h.evaluate("document.querySelector('#dlg-melden .dlg-body').scrollTo(0, 0)"); h.screenshot(path=SH + '/hausmeister-melden-390.png')
    h.click('#dlg-melden [data-zu]'); h.wait_for_function("location.hash === '#meine'"); h.click('#hm-neu')
    check('geschlossenes Formular behält Eingaben und Foto', h.input_value('#me-was') == 'Rolltor klemmt' and h.locator('#me-fotos li.da').count() == 1)
    h.go_back(); h.wait_for_selector('#dlg-melden', state='hidden')
    check('„Zurück“ am Handy schließt das Formular, nicht das Modul', h.evaluate('location.hash') == '#meine')
    h.click('#hm-neu'); check('… und die Eingaben sind noch da', h.input_value('#me-was') == 'Rolltor klemmt' and h.locator('#me-fotos li.da').count() == 1)
    # auf dem Server sind die Fotos inzwischen weggeräumt: das Gerät lädt sie von selbst noch einmal hoch
    versuche = []
    def weggeraeumt(route):
        versuche.append(1)
        route.fulfill(status=422, content_type='application/json', body='{"ok":false,"error":"Ein Foto fehlt","code":"fotos_fehlen"}') if len(versuche) == 1 else route.continue_()
    h.route('**/api/?action=hausmeister_einstellen', weggeraeumt)
    h.click('#me-ok'); h.wait_for_selector('#dlg-melden', state='hidden'); h.wait_for_selector('.hm-karte:has-text("Rolltor klemmt")')
    h.unroute('**/api/?action=hausmeister_einstellen'); check('Fotos auf dem Server weggeräumt: von selbst erneut hochgeladen und eingestellt', len(versuche) == 2)
    t = next(a for a in HANS.call('hausmeister_start')[1]['zuTun'] if a['titel'] == 'Rolltor klemmt')
    check('eingestellt: eilig, freier Ort, Foto', t['eile'] == 'sofort' and t['ort'] == 'Halle <b>3</b>' and t['foto'], t)
    voll = HANS.call('hausmeister_aufgabe&id=' + t['id'])[1]['aufgabe']
    masse = h.evaluate("""async ([id, foto]) => { const m = async (k) => { const i = new Image(); i.src = `../../api/?action=hausmeister_foto&id=${id}&foto=${foto}` + k; await i.decode(); return [i.naturalWidth, i.naturalHeight]; };
      return [await m(''), await m('&klein=1')]; }""", [t['id'], t['foto']])
    check('Foto auf dem Gerät verkleinert: 1600 px und Vorschau 320 px', masse == [[1600, 1200], [320, 240]], masse)
    check('fremder Text wird nie als HTML gezeigt', h.locator('.hm-karte b, .hm-karte p b').count() == 0)
    h.click('#hm-neu'); check('neues Formular ist danach leer, „Diese Woche“ vorgewählt', h.input_value('#me-was') == '' and h.locator('#me-fotos li').count() == 0 and h.is_checked('[name=eile][value=woche]'))
    h.click('#dlg-melden [data-zu]')
    h.screenshot(path=SH + '/hausmeister-meine-390.png', full_page=True)

    # Hausmeister am Handy
    g = seite('hans', '', handy=True)
    g.wait_for_selector('.hm-zeile'); mails(0)
    check('Handy: Hausmeister landet in „Zu tun“, „Sofort“ zuerst, keine Querlage', g.get_attribute('[data-reiter=zutun]', 'aria-selected') == 'true' and g.inner_text('.hm-liste h2 >> nth=0') == 'Sofort' and g.evaluate(QUER))
    g.screenshot(path=SH + '/hausmeister-zutun-390.png', full_page=True)
    g.tap('.hm-zeile:has-text("Rolltor klemmt")'); g.wait_for_selector('#dlg-aufgabe[open]')
    check('Aufgabe öffnet über den ganzen Bildschirm, Adresse nennt sie', g.evaluate("location.hash") == '#aufgabe/' + t['id'] and g.evaluate("document.querySelector('#dlg-aufgabe').offsetWidth === innerWidth") and g.evaluate(QUER))
    check('neue Aufgabe: Hauptknopf „Anfangen“', g.inner_text('#dlg-aufgabe .btn.primary') == 'Anfangen')
    klein = g.evaluate("[...document.querySelectorAll('#dlg-aufgabe button')].filter((b) => b.offsetParent && Math.min(b.offsetWidth, b.offsetHeight) < 36).map((b) => b.outerHTML.slice(0, 80))")
    check('Handy: Knöpfe groß genug für den Finger', not klein, klein)
    g.screenshot(path=SH + '/hausmeister-aufgabe-390.png')
    g.go_back(); g.wait_for_selector('#dlg-aufgabe', state='hidden')
    check('„Zurück“ am Handy schließt die Aufgabe und bleibt im Modul', g.evaluate('location.hash') == '#zutun' and g.is_visible('.hm-zeile'))
    g.tap('.hm-zeile:has-text("Rolltor klemmt")'); g.wait_for_selector('#dlg-aufgabe[open]')
    g.tap('#au-anfangen'); g.wait_for_selector('#dlg-aufgabe .btn.primary:has-text("Erledigt")')
    g.tap('#dlg-aufgabe [data-ziel$="/warten"]'); g.wait_for_selector('#dlg-schritt[open]')
    g.go_back(); g.wait_for_selector('#dlg-schritt', state='hidden')
    check('„Zurück“ bei offenem Schritt schließt nur ihn, die Aufgabe bleibt offen', g.locator('#dlg-aufgabe[open]').count() == 1)
    g.tap('#dlg-aufgabe [data-ziel$="/warten"]'); g.wait_for_selector('#dlg-schritt[open]')
    g.tap('#sch-gruende label:has-text("Rückfrage")')
    check('Rückfrage: Feld heißt nach dem Einsteller, Hinweis auf die E-Mail', 'Ihre Frage an Mia Melder' in g.inner_text('#sch-textname') and 'bekommt eine E-Mail' in g.inner_text('#sch-bescheid'), g.inner_text('#dlg-schritt'))
    check('Handy: Fenster für einen Schritt über die ganze Breite', g.evaluate("document.querySelector('#dlg-schritt').offsetWidth === innerWidth"))
    g.screenshot(path=SH + '/hausmeister-wartet-390.png')
    g.fill('#sch-text', 'Welches Tor?'); g.tap('#sch-ok'); g.wait_for_selector('#dlg-schritt', state='hidden'); g.wait_for_selector('#dlg-aufgabe .hm-marke:visible:has-text("Rückfrage")')

    # Melder antwortet
    h.reload(); h.wait_for_selector('.hm-karte [data-ziel$="/antworten"]')
    check('Meine Meldungen: Rückfrage steht oben mit Text', 'Hans Hausmeister: Welches Tor?' in h.inner_text('.hm-karte >> nth=0'), h.inner_text('.hm-karte >> nth=0'))
    h.tap('.hm-karte [data-ziel$="/antworten"]'); h.wait_for_selector('#dlg-schritt[open]'); h.fill('#sch-text', 'Das große.'); h.tap('#sch-ok'); h.wait_for_selector('#dlg-schritt', state='hidden')
    h.wait_for_function("!document.querySelector('.hm-karte [data-ziel$=\"/antworten\"]')")
    check('aus der Karte beantwortet: danach steht wieder die Liste da', h.locator('dialog[open]').count() == 0)

    # Hausmeister meldet mit Foto erledigt; der offene Stand auf seinem Handy ist inzwischen veraltet
    g.reload(); g.wait_for_selector('#dlg-aufgabe[open] .hm-verlauf :text("Das große.")')
    check('Aufgabe direkt über die Adresse geöffnet', True)
    g.tap('#dlg-aufgabe [data-ziel$="/erledigen"]'); g.wait_for_selector('#dlg-schritt[open]')
    g.set_input_files('#sch-fotos .kamera input', FOTO.format('nachher')); g.wait_for_selector('#sch-fotos li.da'); g.fill('#sch-text', 'Laufschiene gerichtet')
    g.screenshot(path=SH + '/hausmeister-erledigt-390.png')
    # die Antwort des Servers geht verloren – gespeichert ist aber schon: der zweite Versuch meldet nichts doppelt
    def verloren(route):
        route.fetch(); route.abort()
    g.route('**/api/?action=hausmeister_schritt', verloren, times=1)
    g.tap('#sch-ok'); g.wait_for_function("document.querySelector('#sch-fehler').textContent.includes('Keine Verbindung')")
    check('Antwort verloren: Meldung, Eingaben und Foto bleiben', g.input_value('#sch-text') == 'Laufschiene gerichtet' and g.locator('#sch-fotos li.da').count() == 1)
    g.tap('#sch-ok'); g.wait_for_selector('#dlg-aufgabe', state='hidden')
    check('zweiter Versuch: „schon gespeichert“, nur ein Eintrag', 'schon gespeichert' in g.inner_text('#hm-toast') and [x['was'] for x in HANS.call('hausmeister_aufgabe&id=' + t['id'])[1]['aufgabe']['verlauf']].count('erledigen') == 1, g.inner_text('#hm-toast'))
    g.wait_for_function("![...document.querySelectorAll('.hm-zeile')].some((z) => z.textContent.includes('Rolltor'))")
    check('Erledigt: aus „Zu tun“ verschwunden', HANS.call('hausmeister_aufgabe&id=' + t['id'])[1]['aufgabe']['stand'] == 'erledigt')
    g.tap('[data-reiter=erledigt]'); g.wait_for_selector('.hm-zeile:has-text("Rolltor klemmt")')
    g.context.close()
    h.reload(); h.wait_for_selector('.hm-paar')
    check('Meine Meldungen: Vorher und Nachher nebeneinander, „Noch nicht in Ordnung“', h.locator('.hm-karte:has-text("Rolltor") .hm-paar img').count() == 2 and h.locator('.hm-karte:has-text("Rolltor") [data-ziel$="/oeffnen"]').count() == 1)
    h.wait_for_function("[...document.querySelectorAll('.hm-paar img')].every((i) => i.complete)"); h.screenshot(path=SH + '/hausmeister-meine-fertig-390.png', full_page=True)
    h.context.close()

    # PC
    schritt(HANS, a3, 'anfangen')
    for i, (titel, ort, eile, termin) in enumerate([('Leuchtmittel tauschen', 'Büro 1. OG', 'zeit', ''), ('Abfluss reinigen', 'Kühlhaus 2', 'woche', '2020-01-02'), ('Hofbeleuchtung prüfen', 'Hof', 'woche', '')]):
        neu(MIA, titel=titel, ort=ort, eile=eile, termin=termin, text='Bitte kurz ansehen.' if i else '')
    v = seite('vera', '')
    v.wait_for_selector('.hm-zeile')
    kopf = v.evaluate("[...document.querySelectorAll('.hm-kopf span')].map((s) => s.textContent)")
    check('PC: Liste mit Spalten', kopf == ['Aufgabe', 'Ort', 'Wie eilig', 'Stand', 'Eingestellt'] and v.evaluate("getComputedStyle(document.querySelector('.hm-zeile')).display") == 'grid' and v.evaluate(QUER), kopf)
    check('PC: überfälliger Termin rot', v.locator('.hm-zeile:has-text("Abfluss") small.rot:visible').count() == 1)
    v.wait_for_selector('#r-leiste [data-modul="hausmeister"][aria-current="page"]')
    v.screenshot(path=SH + '/hausmeister-zutun-1440.png')
    v.select_option('#hm-ort', 'Hof'); check('PC: Filter nach Ort', v.locator('.hm-zeile').count() == 2)
    v.fill('#hm-suche', 'Lampe'); check('PC: Suche dazu', v.locator('.hm-zeile').count() == 1)
    v.fill('#hm-suche', ''); v.select_option('#hm-ort', '')
    v.click('.hm-zeile:has-text("Rampe defekt")'); v.wait_for_selector('#dlg-aufgabe[open]')
    v.fill('#au-text', 'Techniker angerufen'); v.evaluate("(() => { const f = document.querySelector('#au-schnell'); f.requestSubmit(); f.requestSubmit(); })()"); v.wait_for_selector('.hm-verlauf :text("Techniker angerufen")')
    check('PC: Vermerk direkt im Fenster, auch doppelt gedrückt nur einmal', v.input_value('#au-text') == '' and v.locator('.hm-verlauf :text("Techniker angerufen")').count() == 1)
    v.fill('#au-text', 'mit Foto'); v.click('#au-schnell [data-ziel$="/vermerk"]'); v.wait_for_selector('#dlg-schritt[open]')
    check('PC: Vermerk mit Foto übernimmt den Text; nur ein Knopf für Fotos', v.input_value('#sch-text') == 'mit Foto' and v.is_hidden('#sch-fotos .kamera') and v.is_visible('#sch-fotos .maus'))
    v.set_input_files('#sch-fotos .hm-fotoknopf:not(.kamera) input', [FOTO.format('vorher'), FOTO.format('nachher')]); v.wait_for_function("document.querySelectorAll('#sch-fotos li.da').length === 2")
    v.click('#sch-ok'); v.wait_for_selector('#dlg-schritt', state='hidden'); v.wait_for_selector('.hm-galerie')
    v.fill('#au-text', 'halb getippt'); v.click('.hm-galerie .hm-streifen button >> nth=1')
    check('PC: Foto wählen, der angefangene Vermerk bleibt stehen', 'Foto 2 von 2' in v.inner_text('.hm-galerie') and v.input_value('#au-text') == 'halb getippt')
    v.wait_for_function("document.querySelector('.hm-galerie > a > img').complete"); v.screenshot(path=SH + '/hausmeister-aufgabe-1440.png')
    v.click('#dlg-aufgabe [data-ziel$="/aendern"]'); v.wait_for_selector('#dlg-melden[open]')
    check('Ändern: Angaben vorbelegt, freier Ort im freien Feld, ohne Fotos', v.input_value('#me-was') == 'Rampe defekt' and v.input_value('#me-ort-frei') == 'Rampe 2' and v.is_hidden('#me-fotos') and v.input_value('#me-text') == 'Fährt nicht hoch.')
    schritt(HANS, a3, 'vermerk', text='nebenbei')
    v.fill('#me-was', 'Laderampe defekt'); v.click('#me-ok'); v.wait_for_selector('#dlg-melden', state='hidden'); v.wait_for_selector('#au-titel:has-text("Laderampe defekt")')
    check('Ändern: ein Vermerk zwischendurch stört nicht', True)
    v.click('#dlg-aufgabe [data-ziel$="/aendern"]'); v.wait_for_selector('#dlg-melden[open]'); v.fill('#me-was', 'Laderampe fährt nicht')
    A.call('hausmeister_aendern', {'id': a3['id'], 'r': 2, **aufgabe(titel='Rampe links', ort='Rampe 2')})
    v.click('#me-ok'); v.wait_for_function("document.querySelector('#me-fehler').textContent.includes('inzwischen geändert')")
    check('gleichzeitig geändert: Meldung, eigene Eingaben bleiben, darunter schon der neue Stand', v.input_value('#me-was') == 'Laderampe fährt nicht' and until(lambda: v.text_content('#au-titel') == 'Rampe links'))
    v.wait_for_selector('#dlg-melden:not([data-busy])'); v.click('#me-ok'); v.wait_for_selector('#dlg-melden', state='hidden')
    check('… nochmals „Speichern“ übernimmt die eigenen Angaben', v.text_content('#au-titel') == 'Laderampe fährt nicht')
    schritt(HANS, a3, 'erledigen')
    v.click('#dlg-aufgabe [data-ziel$="/zurueckziehen"]'); v.wait_for_selector('#dlg-schritt[open]'); v.click('#sch-ok'); v.wait_for_function("document.querySelector('#sch-fehler').textContent")
    v.wait_for_function("document.querySelector('#sch-fehler').textContent.includes('Stand')")
    check('veralteter Stand: Meldung im Fenster, nichts verloren', 'anderen Stand (Erledigt)' in v.inner_text('#sch-fehler') and v.locator('#dlg-schritt[open]').count() == 1, v.inner_text('#sch-fehler'))
    v.wait_for_selector('#dlg-schritt:not([data-busy])'); v.click('#dlg-schritt [data-zu]'); v.wait_for_selector('#dlg-schritt', state='hidden')
    check('… die Aufgabe darunter zeigt schon den neuen Stand', 'Erledigt' in v.inner_text('#dlg-aufgabe .dlg-head') and v.locator('#dlg-aufgabe [data-ziel$="/zurueckziehen"]').count() == 0)
    v.click('#dlg-aufgabe [data-zu]'); v.wait_for_selector('#dlg-aufgabe', state='hidden')
    v.click('#hm-orte'); v.fill('#or-liste', 'Kühlhaus 1\nWerkstatt\n\n'); v.click('#or-ok'); v.wait_for_selector('#dlg-orte', state='hidden')
    check('Orte gepflegt', MIA.call('hausmeister_start')[1]['orte'] == ['Kühlhaus 1', 'Werkstatt'])
    v.click('[data-reiter=erledigt]'); v.wait_for_selector('.hm-liste.erledigt .hm-zeile'); v.fill('#hm-suche', 'rolltor')
    v.wait_for_function("document.querySelectorAll('.hm-zeile').length === 1")
    check('Erledigt: Suche auf dem Server', 'Laufschiene gerichtet' in v.inner_text('.hm-zeile'))
    v.context.close()

    d = seite('hans', '#aufgabe/' + a2['id'], schema='dark'); d.wait_for_selector('#dlg-aufgabe[open]'); d.screenshot(path=SH + '/hausmeister-aufgabe-dunkel.png')
    d.click('#dlg-aufgabe [data-zu]'); d.wait_for_selector('#dlg-aufgabe', state='hidden')
    d.wait_for_function("location.hash === '#zutun'")
    check('direkt geöffnete Aufgabe geschlossen: die Liste steht da, nicht die vorige Seite', d.is_visible('.hm-zeile'))
    d.screenshot(path=SH + '/hausmeister-zutun-dunkel.png')
    # Sitzung der zentralen Anmeldung abgelaufen: zur Anmeldung und danach zurück zur selben Aufgabe
    d.route('**/api/?action=status*', lambda r: r.fulfill(status=403, content_type='application/json', body='{"ok":false,"code":"reauth_required","anmelden":"/oidc/neu?ziel=","error":"abgelaufen"}'))
    d.route('**/oidc/**', lambda r: r.fulfill(status=200, content_type='text/html', body='Anmeldung'))
    d.goto(B + '/module/hausmeister/?neu#aufgabe/' + a2['id']); d.wait_for_url('**/oidc/neu**')
    check('abgelaufene Sitzung: weiter zur Anmeldung, mit der Adresse der Aufgabe', d.url.endswith(urllib.parse.quote('/module/hausmeister/?neu#aufgabe/' + a2['id'], safe='')), d.url)
    d.context.close()
    d = seite('hans', '', handy=True, schema='dark'); d.wait_for_selector('.hm-zeile'); d.screenshot(path=SH + '/hausmeister-zutun-390-dunkel.png'); d.context.close()
    check('keine JavaScript-Fehler', not errs, errs[:3])
    br.close()

print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
