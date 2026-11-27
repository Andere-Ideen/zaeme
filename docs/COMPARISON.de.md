# Zäme im Vergleich mit anderer Schweizer Vereinssoftware

Ein ehrlicher Direktvergleich: Wie schneidet Zäme gegenüber den Cloud- und Desktop-Programmen ab, die Schweizer Vereine für Mitglieder, Beiträge, Generalversammlung und Buchhaltung tatsächlich nutzen – und was offene Textdatei-Software anders macht.

**Stand Nov. 2026** `10 Produkte verglichen` `19 optionale Module` `Open Source (AGPL-3.0)` `CHF 0 selbst gehostet`
{: .badges }

[English](COMPARISON.md) · **Deutsch** · [Français](COMPARISON.fr.md) · [Funktionsübersicht](FEATURES.de.md)
{: .lang }

> Recherchiert am 23. November 2026 anhand der Websites und Preislisten der Anbieter sowie Schweizer Vergleichslisten (siehe [Quellen](#quellen)); die Zeilen *Briefe und E-Mails in der Sprache jedes Mitglieds* und *Kalender, Adressbücher und Logins mit offenen Standards* sowie die Anbieterspalten bei *Adressbücher für Telefon und Mailprogramm* wurden am 26. November 2026 recherchiert. Die Spalte Zäme entspricht dem Stand vom 26. November 2026. Anbieterseiten sind Werbung: Eine Funktion zählt nur dann als vorhanden, wenn der Anbieter sie nennt. Preise ändern oft – vor dem Zitieren bitte prüfen.
{: .note }

[TOC]

## Verglichene Produkte

Zwei Arten von Werkzeugen konkurrieren um dieselbe Kassierin oder denselben Kassier:

* **Komplettlösungen für Vereine**: Mitglieder, Beiträge und Buchhaltung an einem Ort
  (ClubDesk, Webling, DigitalMembers, Fairgate, hitobito, Membear).
* **Buchhaltungssoftware**, die Vereine zusammen mit einer Tabellenkalkulation für die Mitglieder nutzen
  (Banana, CashCtrl, bexio).

| Produkt | Firma, Sitz | Modell | Datenstandort | Sprachen Oberfläche | CHF pro Jahr, ~100 Mitglieder |
|---|---|---|---|---|---|
| **Zäme** | Open Source (AGPL-3.0) | Web-App (Docker), selbst gehostet oder bei einem Hoster | wo immer du es betreibst | DE, FR, IT, EN (IT noch nicht von Muttersprachler/in geprüft) | **0** selbst gehostet (zzgl. eigener Server) |
| [ClubDesk](https://www.clubdesk.ch) | reeweb ag, Basel | Cloud | CH (Anbieterangabe) | DE, FR, IT | 0 bis 50 Mitglieder (eingeschränkt) · 156 (S, 100) · 240 (M, 250) · 432 (L, 500), inkl. MWST |
| [Webling](https://www.webling.ch) | uSystems GmbH, Winterthur | Cloud | CH, zwei Rechenzentren in Zürich | DE, FR, IT, EN | 0 bis 50 (ohne Buchhaltung, ohne E-Mail) · 178.80 (100) · 310.80 (250) · 478.80 (500) |
| [DigitalMembers](https://digitalmembers.ch) | Truecode Engineering GmbH, Villigen AG | Cloud + native App | Deutschland (Hetzner) | DE, FR, IT, EN | 99 (30) · 149 (100) · 269 (300) · 419 (500), exkl. MWST |
| [Fairgate](https://www.fairgate.ch) | Fairgate AG, Dübendorf | Cloud, modular | keine Angabe | DE, FR, IT, EN | Kontakte gratis bis 100; Finanzmodul auf Anfrage (≈ 450 für 150 Mitglieder, Fremdschätzung) |
| [hitobito](https://hitobito.com) | Hitobito AG, Bern | Open Source, selbst gehostet oder Cloud | CH (Cloud-Abo) | mehrsprachig (von Verbänden dreisprachig genutzt) | 0 selbst gehostet · 1 320 Cloud (CHF 110/Monat, exkl. MWST), ohne Mitgliederlimit |
| [Membear](https://www.membear.ch) | siebenberge gmbh, CH | Cloud | keine Angabe | DE, EN (Website) | 0 (ohne Mitgliederlimit) · 90 mit Buchhaltung · 290 «Autopilot», inkl. MWST |
| [Banana Buchhaltung](https://www.banana.ch) | Banana.ch SA, Tessin | Desktop-Programm | eigener Computer | 8 Sprachen | 0 (max. 70 Buchungen) · 89 (Professional) · 179 (Advanced) |
| [CashCtrl](https://cashctrl.com) | CashCtrl AG, Münchenstein | Cloud | CH | DE, EN (PDFs auch FR, IT) | 0 (1 Benutzer) · PRO-Preis nicht publiziert; NPO-Rabatt auf Anfrage |
| [bexio](https://www.bexio.com/de-CH/vereinssoftware) | bexio AG | Cloud + App | CH (ISO 27001) | DE, FR, IT, EN | 420 (Basic, 1 Benutzer, exkl. MWST); 50 % Gutschein im 1. Jahr für Vereine bis 31.12.2026 |

Die Vereinssoftware-Liste von Swiss Olympic (Juli 2024) nennt ausserdem GestiClub, Insieme (Curion),
Localclubs, Q3 Vereinssoftware, VereinWeb, VVV sowie für reine Teamkommunikation BeUnity, Klubraum
und Unite. SportMember, Vereinsplaner, easyVerein und Campai sind deutsche, dänische oder
österreichische Produkte, die auch in der Schweiz verkauft werden. Sie fehlen in den Tabellen unten,
weil sie hier weniger verbreitet sind oder keine Schweizer Buchhaltung abdecken.

## Funktionsmatrix

✓ ja · ◐ teilweise oder erst im höheren Abo · – nein · ? keine Angabe des Anbieters
{: .legend }

### Mitglieder und Selbstbedienung

| Funktion | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Mitgliederverzeichnis mit Kategorien und Status | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ◐ | ◐ |
| Eigene Zusatzfelder für Mitglieder | ✓ | ✓ | ✓ | ✓ | ✓ | ? | ✓ | – | ✓ | ◐ |
| Haushalte / Familienmitgliedschaften | ✓ (eine Rechnung pro Haushalt, Beitrag pro Haushalt oder Mitglied) | ? | ? | ✓ | ✓ | ? | ? | – | – | – |
| Gruppen, Teams, Verbandshierarchie | ◐ (Arbeitsgruppen mit Leitung, automatische Gruppen pro Kategorie; keine Verbandshierarchie) | ✓ | ✓ | ✓ | ✓ | ✓ | ? | – | – | – |
| Login für jedes Mitglied | ✓ | ◐ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Mitglieder ändern eigene Daten selbst | ✓ | ✓ | ✓ | ✓ (Vorstand gibt frei) | ✓ | ✓ | ✓ | – | – | – |
| Mitglieder sehen und zahlen eigene Rechnungen | ✓ (mit archivierten Originalen; Mitglieder eines Haushalts sehen dessen Rechnung zum Lesen; mit den Modulen auch ihre Spendenbestätigungen, Lohnabrechnungen und Ausleihen) | ? | ? | ✓ | ? | ? | ✓ | – | – | – |
| Online-Beitrittsformular | ✓ (Spamschutz ohne Drittanbieter; Zustimmung zu Statuten und Datenschutzerklärung festgehalten; Annahme mit der ersten Beitragsrechnung) | ✓ | ✓ | ✓ | ✓ | ? | ✓ (mit Zahlung) | – | – | – |
| Online-Austritt mit Frist nach Art. 70 ZGB | **✓** | – | – | ◐ (Formular, ohne Fristregel) | – | – | – | – | – | – |
| Aufbewahrungsregel für Ehemalige (Art. 61a ZGB) | **✓** | – | – | ? | – | – | – | – | – | – |
| Selbstbedienungs-Datenexport (Art. 25 DSG) | **✓** (JSON mit allem, was jedes Modul speichert, auch aus ausgeschalteten Modulen) | – | – | ? | – | – | – | – | – | – |
| Änderungshistorie pro Mitglied (wer, wann, was) | ✓ | ? | ◐ (letzte Änderungen) | ? | ? | ? | ? | – | – | – |
| Native Mobile-App | – (Web-App, die sich dem Handy anpasst) | – | – | ✓ | – | – | – | – | – | ✓ (für Benutzer) |
| Digitaler Mitgliederausweis | – | – | – | ✓ | ◐ | ? | – | – | – | – |
| CSV-Import / -Export | ◐ / ✓ (Import nur auf der Kommandozeile des Servers, `zaeme import-members`, alles oder nichts; kein Import in der Web-App) | ✓ / ✓ | ✓ / ✓ | ? / ✓ | ? / ✓ | ? / ✓ | ? / ✓ | ◐ | ✓ / ✓ | ? / ✓ |

### Buchhaltung

| Funktion | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Doppelte Buchhaltung | ✓ | ✓ | ✓ | ✓ | ? | – | ◐ | ✓ | ✓ | ? |
| Einfache Einnahmen-/Ausgaben-Erfassung für Ehrenamtliche | ✓ | ✓ | ✓ | ? | ✓ | – | ✓ | ✓ | – | ? |
| Schweizer Kontenrahmen KMU | ✓ | ◐ | ✓ | ? | ✓ (eigener Plan) | – | ? | ◐ | ✓ (eigener Plan) | ? |
| Beleg an jeder Buchung angehängt | ✓ (Fotos verkleinert und ohne Standortangaben; auch ausgestellte Rechnungen, Mahnungen, Spendenbestätigungen und Lohnabrechnungen) | ? | ✓ | ✓ (KI-Erkennung) | ? | – | ✓ (Foto/KI) | ✓ | ◐ | ◐ |
| Buchungen unveränderbar, nur per Storno korrigierbar | **✓** | ? | ◐ (Änderungen archiviert) | ? | ✓ (Storno) | – | ? | – | ? | ? |
| Jahresabschluss sperrt die Periode | ✓ | ? | ✓ | ? | ? | – | ? | ◐ | ✓ | ? |
| Unveränderbare Historie (GeBüV) | **✓** (git, Abschluss-Tags `abschluss-<Jahr>`, Integritätsprüfung `git fsck` + Buchhaltung) | ? | ◐ | ? | ? | – | ? | – | ? | ◐ (Archiv, Optima) |
| Bilanz + Erfolgsrechnung mit Vorjahr | ✓ | ✓ | ✓ | ✓ | ✓ | – | ✓ | ✓ | ✓ | ✓ |
| Budget und Budgetvergleich (Ist/Soll) | ✓ (Modul) | ✓ | ✓ | ✓ | ? | – | ◐ | ✓ | ? | ? |
| Kostenstellen / Projekte | ✓ (beancount-Tags; Ergebnis pro Projekt in der Jahresrechnung und als CSV; auch beim Bankimport, bei Spesen, Spenden und Anstellungen) | ✓ | ✓ | ? | ✓ | – | ? | ✓ | ✓ | ◐ |
| Mehrwertsteuer (MWST) | – | ◐ | ✓ | ? | ✓ | ◐ (Satz pro Artikel) | ◐ | ✓ | ✓ | ✓ |
| Mehrere Buchhaltungen (Mandanten) | – | ◐ | ✓ | ? | ? | – | ? | ✓ | ◐ | ? |
| Lesezugriff für Revisor/innen | ✓ | ? | ✓ | ? | ? | – | ✓ | ◐ (PDF-Dossier) | ◐ | ◐ |
| Offenes Dateiformat, nutzbar mit anderen Werkzeugen | **✓** (beancount, YAML) | – | – | – | – | – | – | ◐ (eigenes Format) | – | – |

### Beiträge, Rechnungen und Zahlungen

| Funktion | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Schweizer QR-Rechnung | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| QR-IBAN mit QR-Referenz und IBAN mit RF-Referenz | ✓ | ? | ◐ (QR-IBAN) | ? | ? | ? | ? | ? | ✓ | ? |
| Jahresbeiträge nach Kategorie verrechnen | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ◐ (wiederkehrend) | ? |
| Teilzahlungen | ✓ | ? | ✓ | ? | ✓ | ? | ? | ? | ? | ? |
| Mahnwesen | ✓ (Stufen mit Gebühren, auf die Rechnung gebucht) | ✓ | ✓ | ✓ (automatisch) | ✓ (mit Gebühren) | ? | ✓ | ◐ | ✓ | ? |
| Bankdatei-Import (camt.053/054) | ✓ (auch der untertägige Auszug camt.052; Sammelgutschriften pro Zahlung aufgeteilt; eine Zeile wird auch bei sich überschneidenden Exporten nur einmal gebucht; die Datei bleibt als Beleg) | ◐ | ✓ | ✓ (Format ?) | ✓ | – | ◐ | ✓ | ◐ | ◐ (E-Banking-Anbindung) |
| Automatischer Abgleich von Zahlungen mit Rechnungen | ✓ (QR-/RF-Referenz, Rechnungsnummer im Text oder Betrag und Name; mit den Modulen auch die Auszahlungen von Spesen und Lohnabrechnungen) | ✓ | ✓ | ✓ | ✓ | ? | ✓ | ◐ (Regeln) | ✓ | ◐ |
| Rechnungsversand per E-Mail | ✓ (optional, SMTP, mit Wiederholung) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ? | ✓ | ✓ |
| Sammeldruck für Mitglieder ohne E-Mail | ✓ (ein PDF, sortiert nach PLZ) | ✓ | ✓ | ✓ (Post A-Post) | ✓ | ? | ? | ? | ? | ? |
| Briefe und E-Mails in der Sprache jedes Mitglieds | ✓ (DE, FR, IT, EN pro Mitglied gewählt: Rechnungen, QR-Zahlteil, Mahnungen, GV-Einladungen, Spendenbestätigungen, Lohnabrechnungen, E-Mails) | ? | ◐ (Sprache des QR-Zahlteils wählbar) | ? | ◐ (Korrespondenzsprache pro Kontakt, eine Vorlage pro Sprache) | ◐ (Rechnungen, Mahnungen und Login-E-Mails) | ? | ◐ (Rechnungstexte) | ◐ (Kontakte mehrsprachig; PDFs auch FR, IT) | ✓ (Verkaufsdokumente, Mahnungen, Lohnabrechnungen; Begriffe selbst übersetzt) |
| TWINT / Kartenzahlung | – | ◐ | ✓ (RaiseNow) | ✓ | ✓ | – | ✓ | – | – | ◐ (bexio Pay) |
| eBill / Lastschrift (LSV) | – | ? | – | – | ✓ / ✓ | ◐ (EBICS) | – | – | – | – |
| Spenden und Spendenbestätigungen | ✓ (pro Spender/in, Mitglieder und Externe; Jahresbestätigung PDF mit Steuerbefreiungstext, mit Nummer ausgestellt und als Beleg archiviert, neu ausgestellt nach Korrekturen, Sammeldruck) | ✓ | ◐ | ✓ | ✓ | ◐ | – | ✓ | – | – |
| Spesenabrechnungen und Auszahlungsdatei (pain.001) | ✓ (Modul: Belegfoto, Abrechnung von Arbeit mit Stunden × Ansatz und AHV-Hinweis, Logins für externe Personen, Genehmigung als Verbindlichkeit gegenüber dem Mitglied gebucht, Auszahlung per pain.001, der Bankimport bucht die Zahlungen, selbst genehmigte Spesen für die Revision markiert) | – | – | ✓ | – | – | ◐ (Kreditoren) | – | – | ◐ |
| TWINT (Codes pro Gruppe und Anlass, Auszahlungen mit Gebühren gebucht) | ◐ (Modul: Codes aus dem TWINT-Portal auf der Seite der Gruppe, des Anlasses und der öffentlichen Anmeldung und als Plakat; die Auszahlung wird aus der Abrechnung von TWINT pro Code mit Gebühr und Projekt erfasst, der Bankimport bucht die Gutschrift aufs Durchlaufkonto; kein automatischer Import von einem Zahlungsanbieter) | ✓ (TWINT-Angebot für Vereine) | ✓ (TWINT-Angebot für Vereine) | ? | ✓ (TWINT-Angebot für Vereine) | ? | ? | ? | ? | ? |
| Löhne für wenige Angestellte (AHV/ALV/UVG, geringfügige Löhne, Lohnabrechnungen, Lohnmeldung, Angaben für den Lohnausweis) | ◐ (Modul: Lohnabrechnungen mit AHV/IV/EO, ALV, UVG, FAK und den Regeln für geringfügige Löhne und Kulturvereine, Auszahlung per pain.001 mit Bankabgleich, AHV-Lohnmeldung als PDF/CSV, Angaben für den Lohnausweis; kein ELM/Swissdec, keine kantonalen Quellensteuertarife, keine BVG-Berechnung) | ? | ? | ? | ? | ? | ? | ? | ? | ? |

### Kommunikation, Anlässe, Dokumente

| Funktion | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Gruppen-E-Mail an gefilterte Mitglieder | ✓ (Rundschreiben nach Status, Kategorie und Gruppe, mit Abbestellen; plus Arbeits- und automatische Gruppen) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Newsletter | – | – | ◐ (Mailchimp) | ✓ | ✓ | ✓ | ✓ | – | – | ◐ |
| SMS / Push / WhatsApp | – | – | ✓ (SMS) | ✓ | ✓ (SMS) | – | – | – | – | – |
| Adressbücher für Telefon und Mailprogramm | ✓ (vCard pro Gruppe, Modul, oder auf jedem CardDAV-Server mit den Kalendern der Gruppen über CalDAV; jedes Mitglied wählt, wer seine Angaben sieht) | ? | ◐ (eigener CardDAV-Server, nicht mit 2FA) | ✓ (CardDAV) | ? | ◐ (vCard-Export) | ? | – | ◐ (vCard-Export) | ? |
| Serienbriefe und Etiketten | – | ✓ | ✓ | ✓ | ✓ | ✓ (Etiketten) | – | ✓ | – | – |
| Kalender und Anlässe mit Anmeldung | ✓ (Modul `events`: öffentliche Anlässe mit Anmeldung auch ohne Login, Plätze, Warteliste, Liste als CSV, Bestätigung per E-Mail, Daten der Gäste nach dem Anlass gelöscht; Gruppentermine mit Ja/Nein/Vielleicht, wöchentliche / monatliche Serien, Terminumfragen, iCal-Abo, Gruppenkalender auf jedem CalDAV-Server) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | ◐ |
| Präsenzlisten | ✓ (Gruppentermine und Generalversammlung, PDF mit Unterschriftenspalte) | ✓ | ✓ | ? | ? | ? | – | – | – | – |
| Kurse und Qualifikationen | – | – | – | ✓ | ✓ | ✓ | – | – | – | – |
| Generalversammlung: Einladung, Präsenz, Beschlüsse, Protokoll | ✓ (Traktanden, Einladungsfrist, Brief/E-Mail, Präsenzliste zum Unterschreiben, Abstimmungen und Wahlen, Protokoll in git) | ◐ (Vorlagen) | – | ◐ (Wiki) | – | – | – | – | – | – |
| Inventar und Ausleihe (Instrumente, Kostüme, Material) | ✓ (Modul: Seriennummer, Wert, Standort, Ausleihe an Mitglieder mit Geschichte, Mitglieder sehen ihre eigenen) | ? | ? | ? | ? | ? | ? | ? | ? | ? |
| Dokumentenablage | ✓ (Belege und jeder ausgestellte Brief: Rechnungen, Mahnungen, Spendenbestätigungen, Lohnabrechnungen; Modul: Statuten, Reglemente, Protokolle mit Fassungen, für Vorstand oder alle Mitglieder, auch unter *Meine Daten*; die gültigen Statuten öffentlich und vom Beitrittsformular aus verlinkt; GV-Einladungen und -Protokolle gelistet) | ✓ | ✓ | ✓ (Google Drive) | ✓ | ? | – | – | ◐ | ◐ |
| Website-Baukasten | – | ✓ | ◐ (WordPress-Plugin) | – | ✓ | – | – | – | – | – |

### Daten, Sicherheit, Offenheit

| Funktion | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Open Source | ✓ (AGPL) | – | – | – | – | ✓ | – | – | – | – |
| Selbst-Hosting möglich | ✓ (Docker Compose, gepinnte Images, Healthchecks, Smoke-Test; HTTPS automatisch; oder von einem Hosting-Dienst über eine Bereitstellungsschnittstelle betrieben, eine Instanz pro Verein) | – | – | – | – | ✓ | – | ✓ (Desktop) | – | – |
| Komplett-Backup mit ganzer Historie, ein Klick | **✓** (git-Bundle; dazu Push/Pull zu einem privaten git-Remote nach jedem Speichern) | ? | ◐ (Jahres-ZIP) | ✓ (Voll-Download) | ? | ✓ (selbst gehostet) | ✓ (Export) | ✓ (Datei) | ✓ (Backups) | ◐ (Export) |
| Vollständiger Prüfpfad jeder Änderung mit Autor | **✓** | ? | ◐ | ? | ? | ? | ? | – | ? | ? |
| Rollenbasierte Berechtigungen | ✓ (5 Rollen plus Gruppenleitungen; ein einfaches Mitglied sieht nur die eigenen Daten, von der API durchgesetzt) | ✓ | ✓ (pro Feld) | ✓ | ✓ (25 Rechte) | ✓ | ? | – | ◐ | ◐ |
| Zwei-Faktor-Anmeldung | ✓ (TOTP für jedes Login, angeboten, nicht verlangt, Ersatzcodes, Zurücksetzen durch Administrator/in) | ? | ✓ | ✓ (+ Passkeys) | ? | ? | ? | – | ? | ? |
| Single Sign-on (OpenID Connect) | ✓ (Modul `oidc`: jeder Standard-Anbieter oder die Konten des Hosting-Diensts, mit Zäme-Logins verknüpft, Back-Channel-Logout) | ? | ? | ? | ? | ? | ? | – | ? | ? |
| Kalender, Adressbücher und Logins mit offenen Standards (iCal, vCard, CalDAV/CardDAV, OpenID Connect) | ✓ (jeder Standard-Server oder -Anbieter, nichts produktspezifisch; Abgleich in eine Richtung, Zäme bleibt die Quelle) | ◐ (iCal-Abo und -Import) | ◐ (iCal; eigener CardDAV-Server, kein Abgleich mit einem anderen Server) | ◐ (CardDAV, Login mit OpenID Connect; Kalender nur über Google) | ◐ (.ics-Download und -Import) | ◐ (iCal, vCard-Export, OpenID-Connect-Anbieter) | ◐ (iCal-Abos) | – | ◐ (vCard-Import/-Export) | ◐ (OpenID Connect für andere Apps) |
| API | ◐ (typisierte JSON-API mit OpenAPI-Schema; API-Tokens nur zum Lesen mit Bereich und Ablaufdatum, Modul; dazu die Dateien) | – | ✓ (REST) | ✓ (REST, Webhooks) | ✓ | ? | ◐ (Nur-Lese-KI-Zugang) | – | ✓ | ✓ |
| Eigene Module (Erweiterungen) | ✓ (19 eingebaute optionale Module, ein- und ausschaltbar ohne Datenverlust, dazu Erweiterungen: Python-Pakete mit Entry Point (Routen, Jobs, Seiten, Übersetzungen), vom Betreiber freigegeben, von Administrator/in eingeschaltet) | ? | ? | ? | ? | ✓ (Wagons) | ? | ✓ (Erweiterungen) | ? | ? |

## Wo Zäme steht

### Was nur Zäme bietet (oder am besten löst)

* **Schweizer Vereinsrecht eingebaut** — Austrittsdaten nach Art. 70 ZGB, 5-jährige Aufbewahrung ehemaliger Mitglieder (Art. 61a ZGB), Einladungsfristen und Mehrheiten nach Art. 67 ZGB an der Generalversammlung, Selbstbedienungs-Datenexport (Art. 25 DSG), Anmeldungen von Gästen zu Anlässen nach dem Anlass gelöscht (DSG), jedes Mitglied entscheidet, wer seine Kontaktangaben sieht, und für bezahlte Angestellte die schriftliche Lohnabrechnung (Art. 323b OR) und die schriftlichen Angaben zum Arbeitsverhältnis (Art. 330b OR). Kein anderes verglichenes Produkt bewirbt all diese Punkte.
* **Bücher, denen jede Revision vertraut** — Buchungen sind unveränderbar mit Storno-Korrekturen, jede Änderung ist ein git-Commit mit Autor, abgeschlossene Jahre erhalten ein Tag und `zaeme check` führt die Integritätsprüfung aus (Art. 3 und 10 GeBüV).
* **Jeder ausgehende Brief als Beleg archiviert** — Jede Rechnung, Mahnung, Spendenbestätigung und Lohnabrechnung wird einmal und unveränderbar als PDF abgelegt, genau wie ausgestellt, und mit ihrer Buchung verknüpft. Jede GV-Einladung bleibt so erhalten, wie sie verschickt wurde. Dazu kommt ein fortlaufendes Ereignisprotokoll der Zustellungen (nur Mitgliedernummern, keine Mailinhalte).
* **Keine Anbieterbindung, offene Formate** — Einfache YAML-Dateien (von Hand lesbar und bearbeitbar, Kommentare bleiben) und [beancount](https://beancount.github.io/)-Dateien, direkt nutzbar mit Fava und `bean-query`, Komplett-Backup als `git bundle` mit einem Klick, Push/Pull zu jedem privaten git-Remote, AGPL-3.0-Lizenz und Docker-Compose-Betrieb überall in der Schweiz.
* **Offene Standards, keine Bindung an einen Anbieter** — iCal-Abos, vCard-Adressbücher, Abgleich in eine Richtung mit jedem CalDAV/CardDAV-Server, Anmeldung über jeden OpenID-Connect-Anbieter, eine typisierte OpenAPI-Schnittstelle und Erweiterungen als einfache Python-Pakete. Nichts hängt an einem einzelnen Produkt.
* **Kostenlos bei jeder Vereinsgrösse** — Keine Mitgliederlimits, keine kostenpflichtigen Stufen und keine Gebühren pro Mitglied (gegenüber CHF 150–500/Jahr bei typischen Cloud-Abos).
* **Schweizer Alltag bis ins Detail** — PDF-Briefe für Schweizer Fenstercouverts (Fenster links oder rechts) auf DE/FR/IT/EN mit QR-Zahlteil, Sammeldruck sortiert nach PLZ, Mahngebühren auf derselben QR-Referenz, Briefe in der Sprache jedes Mitglieds, Auszahlung von Spesen und Löhnen per pain.001, Spendenbestätigungen für steuerbefreite Vereine sowie die AHV-Lohnmeldung und die Angaben für den Lohnausweis mit den Regeln für geringfügige Löhne und Kulturvereine. Der Import von camt.052/053/054 erkennt Zahlungen von Rechnungen und auch die Auszahlungen von Spesen und Lohnabrechnungen.
{: .highlights }

### Was Zäme abdeckt

Neben Mitgliedern und Buchhaltung deckt Zäme ab:

* **Finanzen & Beiträge**: Bankdatei-Import (camt.052/053/054), PDF-Briefe für Fenstercouverts und Sammeldruck, Mahnwesen mit Gebühren, Jahresbudget mit Abweichungen, Projekte / Kostenstellen, Spesenabrechnungen mit ISO-20022-Datei `pain.001`, Spenden mit jährlichen PDF-Bestätigungen sowie einfache Löhne für die wenigen Personen, die ein Verein bezahlt.
* **Mitglieder, Kommunikation & Vereinsführung**: optionaler SMTP-E-Mail-Versand und gefilterte Rundschreiben mit Abbestellen, spamgeschützte Online-Anmeldung, Haushalte mit Sammelrechnungen für Familien, eigene Zusatzfelder, Zwei-Faktor-Anmeldung (TOTP) und Passwort-Zurücksetzen, Arbeitsgruppen mit Terminen, Terminserien, Umfragen, iCal-Abo sowie Kalendern und Adressbüchern auf jedem CalDAV/CardDAV-Server, öffentliche Anlässe mit Anmeldung für Nichtmitglieder (Plätze, Warteliste, Daten der Gäste nach dem Anlass gelöscht), das Modul Generalversammlung (Traktanden, Fristen, Präsenz, Abstimmungen und Protokoll in git), ein Inventar mit Ausleihe an Mitglieder, Vereinsdokumente mit Fassungen, italienische Oberfläche, Briefe und E-Mails, Single Sign-on mit OpenID Connect (jeder Standard-Anbieter oder der Hosting-Dienst, Back-Channel-Logout), API-Tokens nur zum Lesen mit Bereich und Ablaufdatum, die 19 optionalen Module, ein- und ausschaltbar ohne Datenverlust, sowie Erweiterungen ausserhalb des Quellcodes. Ein Hosting-Dienst kann eine Instanz betreiben und den CalDAV/CardDAV-Server und das Login mit OpenID Connect stellen.

Die Oberfläche benötigt JavaScript (eine Solid-2-Single-Page-App auf einer typisierten JSON-API).

### Nicht enthalten

Im Vergleich zu grossen kommerziellen Paketen bietet Zäme nicht:

* Mehrwertsteuer-Abrechnung (MWST; beancount kann MWST-Konten führen, Mitgliederbeiträge sind ausgenommen)
* Online-Zahlungsdienste (Karten, TWINT bei der Anmeldung); Beiträge deckt die QR-Rechnung ab, TWINT-Codes aus dem TWINT-Portal werden unterstützt
* eBill und Lastschrift (LSV)
* Marketing-Newsletter und SMS, Serienbriefe und Etiketten
* Kurse und Qualifikationen, eine Verbandshierarchie, mehrere Buchhaltungen (Mandanten)
* den Mitgliederimport in der Web-App (er geht über die Kommandozeile)
* Schreiben über die API, Webhooks
* Löhne über den kleinen Fall hinaus (ELM/Swissdec, kantonale Quellensteuertarife, BVG-Berechnung)
* eine native Mobile-App

### Bewusst anderen Werkzeugen überlassen

* **Website-Baukasten** oder **native Mobile-App**: ClubDesk und DigitalMembers haben hier jahrelangen
  Vorsprung, und die meisten Vereine besitzen bereits eine Website. Ein gutes Mobile-Layout (das Zäme hat)
  und einbindbare Links wie das Beitrittsformular reichen aus.
* **Chat und Team-Kommunikation**: Klubraum, BeUnity und Unite sind kostenlos und dafür spezialisiert.
* **Lohnbuchhaltung über einige Angestellte hinaus**: ELM/Swissdec, kantonale Quellensteuertarife,
  Pensionskassenpläne und Krankentaggeld bleiben bei bexio, KLARA oder einer Treuhandstelle. Das Modul
  `employment` deckt den häufigen kleinen Fall ab (Dirigentin, Trainer, Reinigung) und sagt, wann es
  Zeit für mehr ist.

## Quellen

Anbieterseiten gelesen am 23. November 2026:

* ClubDesk: [Startseite](https://www.clubdesk.ch/de/startseite), [Preise](https://www.clubdesk.ch/de/preise), [Mitglieder](https://www.clubdesk.ch/de/mitgliederverwaltung), [Rechnungen & Buchhaltung](https://www.clubdesk.ch/de/rechnungen-und-vereinsbuchhaltung), [Spenden](https://www.clubdesk.ch/de/spendenverwaltung), [Kalender](https://www.clubdesk.ch/de/vereinskalender), [Vergleich](https://www.clubdesk.ch/de/vereinssoftware-vergleich)
* Webling: [Funktionen](https://www.webling.ch/funktionen), [Angebote](https://www.webling.ch/angebote), [Buchführung](https://www.webling.ch/buchfuehrung), [Rechnungen](https://www.webling.ch/rechnungen), [Kommunikation](https://www.webling.ch/kommunikation), [Kalender](https://www.webling.ch/kalenderfunktionen)
* DigitalMembers: [Startseite](https://digitalmembers.ch/), [Vereinssoftware](https://digitalmembers.ch/vereinssoftware/), [Preise](https://digitalmembers.ch/preise/)
* Fairgate: [Startseite](https://www.fairgate.ch), [Angebot](https://fairgate.ch/angebot/), [Highlights](https://fairgate.ch/highlights/), [Finanzen](https://fairgate.ch/finanzen/), [Instant Payment](https://fairgate.ch/instant-payment/)
* hitobito: [Startseite](https://hitobito.com/), [Rechnungen & Zahlungen](https://hitobito.com/de/produkt/key-features/rechnungen-und-zahlungen), [Preise](https://hitobito.com/de/preise), [Open Source](https://hitobito.com/de/produkt/hitobito/open-source)
* Membear: [Startseite](https://www.membear.ch), [Mitbewerber](https://www.membear.ch/en/competitors) (Preisschätzungen des Anbieters)
* Banana: [Startseite](https://www.banana.ch/de), [Vereine](https://www.banana.ch/en/node/11569), [Kaufen](https://www.banana.ch/de/buy)
* CashCtrl: [Startseite](https://cashctrl.com/de/), [Pakete](https://cashctrl.com/de/info/plans), [PRO](https://cashctrl.com/de/info/pro)
* bexio: [Vereinssoftware](https://www.bexio.com/de-CH/vereinssoftware), [Pakete & Preise](https://www.bexio.com/de-CH/pakete-preise)
* Übersichten: [vereinsfinanzen.ch – Vereinssoftware Schweiz im Vergleich 2026](https://vereinsfinanzen.ch/software/), [Swiss Olympic – Zusammenstellung Vereinssoftwares (Juli 2024)](https://academy.swissolympic.ch/asset/download/67fddc2b73faefa6800416b3), [PostFinance – Vereinssoftware-Partner](https://www.postfinance.ch/de/unternehmen/unternehmensart/vereine/vereinssoftware.html)
* Zäme selbst: [Funktionsübersicht](FEATURES.de.md), [Rechtliche Grundlagen](RESEARCH.md)

Gelesen am 26. November 2026 für die Zeilen zu Briefen in der Sprache jedes Mitglieds, zu offenen Standards und zu Adressbüchern:

* ClubDesk: [Kalender](https://www.clubdesk.ch/de/vereinskalender)
* Webling: [Changelog](https://support.webling.ch/hc/de/articles/360000083203-Changelog-Was-ist-neu), [FAQ](https://www.webling.ch/faq)
* DigitalMembers: [Integrationen](https://digitalmembers.ch/de/integrationen)
* Fairgate: [Vorlagen](https://support.fairgate.ch/de/kb/articles/vorlagen-2), [Kalender](https://support.fairgate.ch/de/kb/articles/kalender)
* hitobito: [Changelog](https://github.com/hitobito/hitobito/blob/master/CHANGELOG.md)
* Membear: [Veranstaltungen](https://www.membear.ch/de/docs/veranstaltungen/uebersicht)
* Banana: [Rechnungssprache](https://www.banana.ch/doc/en/node/9644), [Startseite](https://www.banana.ch/en)
* CashCtrl: [Personen](https://cashctrl.com/de/info/free/people)
* bexio: [Kontaktverwaltung](https://www.bexio.com/en-CH/contact-management), [API-Dokumentation](https://docs.bexio.com/)
