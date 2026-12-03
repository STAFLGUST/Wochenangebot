"""Erzeugt die synthetische Testdatei packmittel-konto.xlsx im Aufbau der Packmittel-Liste eines Spediteurs (Kontoauszug
„Packmittel bekommen / mitgegeben“): Blatt „Pro Tag“ mit Monatszeilen, Tageszeilen (bekommen und mitgegeben je Packmittel),
Summenzeilen; Blatt „Stand Monatsende“ mit Stand vorher, Stand laut Auszug und Formeln ohne gespeicherten Wert.
Nur erfundene Zahlen (GR-007). Vorzeichen wie in der Liste: Stand neu = Stand vorher + mitgegeben − bekommen.

    python3 tests/fixtures/leergut/konto_erzeugen.py
"""
import datetime as dt
import os

import openpyxl

LM = ['Euro-Paletten', 'Fleischkästen (E2)', 'Hygienepaletten (H1)']
STAND_VORHER = [-10, 200, 20]   # Stand vom 31.07.2026 laut Auszug
# (Datum, bekommen eu/e2/h1, mitgegeben eu/e2/h1) – der 11.06. steht wie im Original in der Augustgruppe, der 01.09. hat nur Nullen
TAGE = {
    'August 2026 (inkl. 11.06.)': [(dt.date(2026, 6, 11), (0, 10, 2), (0, 0, 0)), (dt.date(2026, 8, 3), (0, 100, 5), (0, 120, 8)),
                                   (dt.date(2026, 8, 4), (2, 60, 3), (0, 50, 6))],
    'September 2026': [(dt.date(2026, 9, 1), (0, 0, 0), (0, 0, 0)), (dt.date(2026, 9, 2), (0, 40, 4), (1, 90, 2))],
    'Oktober 2026': [(dt.date(2026, 10, 5), (0, 30, 0), (0, 25, 5))],
}
MONATE = ['August', 'September', 'Oktober']


def bauen(pfad):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Pro Tag'
    ws['A1'] = 'Packmittel vom Spediteur – was wir bekommen und was wir mitgegeben haben (pro Tag)'
    ws['A2'] = 'Bekommen = Packmittel, die wir erhalten haben. Mitgegeben = Packmittel, die wir mitgegeben haben.'
    ws['A4'], ws['B4'], ws['C4'], ws['F4'] = 'Datum', 'Wochentag', 'Was wir bekommen haben', 'Was wir mitgegeben haben'
    for i, n in enumerate(LM * 2):
        ws.cell(5, 3 + i, n)
    ws.merge_cells('C4:E4')
    ws.merge_cells('F4:H4')
    r = 6
    summe = [0] * 6
    for monat, (gruppe, tage) in zip(MONATE, TAGE.items()):
        ws.cell(r, 1, gruppe)
        r += 1
        s = [0] * 6
        for d, bk, mg in tage:
            ws.cell(r, 1, dt.datetime(d.year, d.month, d.day)).number_format = 'DD.MM.YYYY'
            ws.cell(r, 2, d.strftime('%A'))
            for i, n in enumerate(bk + mg):
                ws.cell(r, 3 + i, n)
                s[i] += n
            r += 1
        ws.cell(r, 1, 'Summe ' + monat)
        for i, n in enumerate(s):
            ws.cell(r, 3 + i, n)
            summe[i] += n
        r += 1
    ws.cell(r, 1, 'GESAMT Aug–Okt')
    for i, n in enumerate(summe):
        ws.cell(r, 3 + i, n)

    st = wb.create_sheet('Stand Monatsende')
    st['A1'] = 'Wie viel steht uns noch zu? (Stand am Monatsende)'
    for c, n in enumerate(['Packmittel', 'Monat', 'Stand vorher', '+ mitgegeben', '− bekommen', 'Stand neu', 'Das heißt', 'Stand laut Auszug', 'Passt?'], 1):
        st.cell(4, c, n)
    r = 5
    for k, lm in enumerate(LM):
        stand = STAND_VORHER[k]
        for monat, (_, tage) in zip(MONATE, TAGE.items()):
            bk = sum(t[1][k] for t in tage)
            mg = sum(t[2][k] for t in tage)
            st.cell(r, 1, lm)
            st.cell(r, 2, monat)
            st.cell(r, 3, stand if monat == 'August' else f'=F{r - 1}')   # ab September Formel ohne gespeicherten Wert
            st.cell(r, 4, mg)
            st.cell(r, 5, bk)
            st.cell(r, 6, f'=C{r}+D{r}-E{r}')
            stand = stand + mg - bk
            st.cell(r, 8, stand)
            r += 1
        r += 1
    st.cell(r, 1, 'Stand vorher im August = Stand vom 31.07.2026 laut Auszug.')
    wb.save(pfad)


if __name__ == '__main__':
    bauen(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'packmittel-konto.xlsx'))
