<?php
declare(strict_types=1);
/* Excel-Dateien (Office Open XML) ohne PHP-Erweiterung „zip“ – das Produktions-Image hat sie nicht. Gemeinsame Bausteine der
   Exporte von HR, REWE, MHD-Liste und Audit-Bericht; Blätter, Stile und Mappe baut jeder Export selbst. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* ZIP-Archiv aus [Name => Inhalt], unkomprimiert (Methode „stored“) und ohne Zeitstempel: gleiche Inhalte ergeben dieselbe Datei */
function zip_unkomprimiert(array $dateien): string
{
    $daten = ''; $verz = ''; $n = 0;
    foreach ($dateien as $name => $inhalt) {
        $crc = crc32($inhalt); $len = strlen($inhalt); $off = strlen($daten);
        // Version 2.0, Flag 0x0800 = Dateinamen in UTF-8, Methode 0, Zeit 00:00, Datum 01.01.1980
        $kopf = pack('vvvvvVVVvv', 20, 0x0800, 0, 0, 0x21, $crc, $len, $len, strlen($name), 0);
        $daten .= "PK\x03\x04" . $kopf . $name . $inhalt;
        $verz .= "PK\x01\x02" . pack('vvvvvvVVVvvvvvVV', 20, 20, 0x0800, 0, 0, 0x21, $crc, $len, $len, strlen($name), 0, 0, 0, 0, 0, $off) . $name;
        $n++;
    }
    return $daten . $verz . "PK\x05\x06" . pack('vvvvVVv', 0, 0, $n, $n, strlen($verz), strlen($daten), 0);
}
/* Spaltenbuchstaben zur Spalte ab 0: 0 → A, 25 → Z, 26 → AA */
function xl_spalte(int $n): string { $s = ''; for ($n++; $n > 0; $n = intdiv($n - 1, 26)) $s = chr(65 + ($n - 1) % 26) . $s; return $s; }
/* Text für eine Zelle: maskiert, Steuerzeichen entfernt (in XML nicht erlaubt) */
function xl_text(string $t): string { return htmlspecialchars(preg_replace('/[\x00-\x08\x0b\x0c\x0e-\x1f]/', '', $t) ?? '', ENT_XML1 | ENT_QUOTES | ENT_DISALLOWED, 'UTF-8'); }
