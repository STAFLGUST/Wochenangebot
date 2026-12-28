#!/usr/bin/env python3
"""Unterscheiden sich zwei Commits nur in den Digests festgelegter Container-Images?

Grundlage der automatischen Container-Updates (Entscheidung des Inhabers 28.12.2026): Nur ein solcher Unterschied geht ohne
Freigabe live (deploy/freigabe-einspielen.sh automatik). Alles andere – Programmcode, Einstellungen, eine andere Fassung oder ein
anderes Image – bleibt bei der Freigabe des Inhabers. Es läuft immer die Fassung des aktiven, freigegebenen Stands: Der neue
Commit kann seine eigene Prüfung nicht ändern.

  python3 deploy/nur_images.py <alt> <neu>     im Installationsordner
  Ende 0: nur Digests derselben Images geändert (Ausgabe: je Image „name:fassung alt → neu“), 1: mehr oder gar nichts geändert
  (Ausgabe: Grund), 2: Aufruf- oder Git-Fehler. Test: tests/deploy/test_nur_images.py.
"""
import re
import subprocess
import sys

# name:fassung@sha256:<64 Hex-Ziffern> – der Teil bis zum Doppelpunkt vor den Ziffern muss gleich bleiben
REF = re.compile(rb'([a-z0-9][a-z0-9./_-]*:[A-Za-z0-9._-]+)@sha256:([0-9a-f]{64})(?![0-9A-Za-z])')
GEWOEHNLICH = ('100644', '100755')   # keine Verweise (120000), keine Untermodule (160000)


def git(*a):
    return subprocess.run(['git', *a], stdout=subprocess.PIPE, check=True).stdout


def geaendert(alt, neu):
    """[(Datei, Blob alt, Blob neu)]; ValueError, wenn etwas anderes als der Inhalt einer Datei geändert ist"""
    teile = git('diff', '--raw', '--no-renames', '--no-abbrev', '-z', alt, neu).split(b'\0')[:-1]
    out = []
    for kopf, name in zip(teile[::2], teile[1::2]):
        modus_alt, modus_neu, blob_alt, blob_neu, art = kopf.decode().lstrip(':').split(' ')
        name = name.decode('utf-8', 'replace')
        if art != 'M' or modus_alt != modus_neu or modus_alt not in GEWOEHNLICH:
            raise ValueError(f'{name}: neu, gelöscht oder andere Rechte')
        out.append((name, blob_alt, blob_neu))
    return out


def images(alt, neu):
    """{(name:fassung, Digest alt): Digest neu}; ValueError mit dem Grund, wenn mehr geändert ist"""
    wechsel = {}
    for name, blob_alt, blob_neu in geaendert(alt, neu):
        a, b = git('cat-file', 'blob', blob_alt), git('cat-file', 'blob', blob_neu)
        if REF.sub(rb'\1', a) != REF.sub(rb'\1', b):
            raise ValueError(f'{name}: mehr als Image-Digests geändert')
        for x, y in zip(REF.finditer(a), REF.finditer(b)):
            if x[2] != y[2] and wechsel.setdefault((x[1], x[2]), y[2]) != y[2]:
                raise ValueError(f'{name}: {x[1].decode()} mit verschiedenen neuen Digests')
    if not wechsel:
        raise ValueError('keine Image-Digests geändert')
    return wechsel


def main(argv):
    if len(argv) != 2 or not all(re.fullmatch('[0-9a-f]{40}', c) for c in argv):
        print('Aufruf: python3 deploy/nur_images.py <alter Commit> <neuer Commit>', file=sys.stderr)
        return 2
    try:
        for (ref, alt), neu in sorted(images(*argv).items()):
            print(f'{ref.decode()} {alt.decode()[:12]} → {neu.decode()[:12]}')
    except ValueError as e:
        print(e)
        return 1
    except (OSError, subprocess.CalledProcessError) as e:
        print(f'Git-Fehler: {e}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
