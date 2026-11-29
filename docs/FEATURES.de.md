# Zäme – Funktionsübersicht

So führst du einen Schweizer Verein mit Zäme: Mitglieder, Buchhaltung, QR-Rechnungen und Jahresrechnung, für den Vorstand, die Kassierin und jedes Mitglied.

**AGPL-3.0** `DE · FR · IT · EN` `Beancount + git` `19 optionale Module` `Docker-ready`
{: .badges }

[English](FEATURES.md) · **Deutsch** · [Français](FEATURES.fr.md) · [Software-Vergleich](COMPARISON.de.md)
{: .lang }

[TOC]

## Überblick

Zäme ist Vereinsverwaltung für Schweizer Vereine. Mitglieder und Buchhaltung sind immer da; alles
andere ist ein [Modul](#module), das du einschaltest, wenn du es brauchst. Alles ist eine Textdatei, geordnet im Ordner, wo sie hingehört: keine Datenbank und keine Struktur, die euch aufgezwungen wird, die Daten gehören einfach euch. Zäme legt sie in git ab: Jede Änderung ist ein Schnappschuss, und jeder baut auf dem vorherigen auf. Leicht zu prüfen, schwer zu fälschen. Dafür steht das Logo, ein **Z aus einer Kette**.

Diese Übersicht zeigt, wie du Zäme benutzt. Was jedes Modul im Detail tut (Einstellungen, Daten,
Berechtigungen, Grenzen), steht in seinem eigenen README (Englisch), verlinkt am Ende jedes
Abschnitts.

| Bereich | Wofür |
|---|---|
| [Mitglieder](#mitglieder-verwalten) | Mitgliederverzeichnis, Kategorien, Zusatzfelder, CSV-Export |
| [Selbstbedienung](#selbstbedienung-fur-mitglieder) | Mitglieder pflegen ihre Daten, sehen ihre Rechnungen, treten online aus |
| [Rollen](#rollen-und-berechtigungen) | Vorstand, Kassier/in, Revisor/in, Administrator/in; Zwei-Faktor-Anmeldung auf Wunsch |
| [Buchhaltung](#buchhaltung) | Einnahmen und Ausgaben mit Beleg, doppelte Buchhaltung im Hintergrund, Projekte |
| [Jahresrechnung](#jahresrechnung-und-jahresabschluss) | Erfolgsrechnung, Bilanz, Jahresabschluss, Budget |
| [Rechnungen](#rechnungen-und-qr-rechnung) | Mitgliederbeiträge mit QR-Rechnung, Mahnungen, Bankimport, E-Mail |
| [Online-Anmeldung](#online-mitgliedschaftsantrag) | ein öffentliches Formular für den Beitritt |
| [Gruppen](#gruppen-und-termine) | Arbeitsgruppen, Nachrichten, Termine, Terminumfragen, Kalender |
| [Anlässe](#anlasse) | Anlässe mit Anmeldung, auch für Nichtmitglieder |
| [Adressbücher](#adressbucher) | ein Adressbuch (vCard) pro Gruppe, auf Wunsch auf einem CalDAV/CardDAV-Server |
| [Generalversammlung](#generalversammlung) | Traktanden, Einladung, Präsenz, Abstimmungen, Protokoll |
| [Spesen](#spesen) | Mitglieder rechnen Spesen und Arbeit ab, Kassier/in zahlt mit einer pain.001-Datei |
| [Haushalte](#haushalte) | eine Beitragsrechnung pro Familie |
| [Spenden](#spenden) | Spenden pro Spender/in und die jährliche Spendenbestätigung |
| [TWINT](#twint) | TWINT-Codes pro Zweck, Auszahlungen pro Code gebucht |
| [Anstellungen und Löhne](#anstellungen-und-lohne) | Lohnabrechnungen mit Schweizer Sozialversicherungen für wenige Angestellte |
| [Inventar](#inventar) | was dem Verein gehört und wer es ausgeliehen hat |
| [Dokumente](#dokumente) | Statuten, Reglemente und Protokolle mit allen Fassungen |
| [API-Tokens](#api-tokens) | Lesezugriff für andere Programme |
| [Daten und Backup](#daten-backup-und-teilen) | jede Änderung ein git-Commit, Backup mit einem Klick |

Die Oberfläche spricht **Deutsch, Französisch, Italienisch und Englisch** (Umschalter DE · FR · IT
· EN in der Menüleiste; die italienischen Texte hat noch keine Muttersprachlerin geprüft). Die
Bildschirmfotos stammen aus dem Demo-Verein, alle Namen sind erfunden.

> **Selbst ausprobieren:** `zaeme demo ~/zaeme-demo && zaeme serve ~/zaeme-demo`, dann
> `npm run dev` im Ordner `frontend/` und http://localhost:5173 öffnen. Anmelden als `anna`
> (Administratorin und Vorstand), `beat` (Kassier), `carla` (Revisorin), `dario` oder `erika`
> (Mitglieder eines Haushalts), Passwort `demo-passwort-1`.

## Anmelden

![Anmeldeseite](screenshots/de/01-login.png "Mitglieder melden sich mit Benutzername oder E-Mail-Adresse an.")

* Mitglieder melden sich mit **Benutzername oder E-Mail-Adresse** an. Eine Selbstregistrierung gibt
  es nicht.
* **Login erstellen** (Administrator/in): Auf der Seite des Mitglieds, Karte **Login**, einen
  Benutzernamen und allfällige zusätzliche Rollen wählen. Zäme schickt die Einladung per E-Mail
  oder zeigt einmal einen persönlichen Link zum Weitergeben. Der Link gilt einmal, 14 Tage lang.
* Ein **Passwort** hat mindestens 10 Zeichen und nicht nur Kleinbuchstaben.
* **Passwort vergessen?** schickt einen Link per E-Mail, zwei Stunden gültig. Ohne E-Mail erstellt
  eine Administratorin auf der Seite des Mitglieds einen neuen Rücksetzlink.
* **Zwei-Faktor-Anmeldung** (auf Wunsch): Unter *Passwort ändern* einen Code aus einer
  Authenticator-App dazunehmen. Die acht **Ersatzcodes** ausdrucken oder speichern: Sie werden nur
  einmal gezeigt. Wer Handy und Codes verliert, lässt sich von einer Administratorin unter
  *Verwaltung → Logins* zurücksetzen.
* Nach mehreren Fehlversuchen ist die Anmeldung 15 Minuten gesperrt. Eine Anmeldung gilt etwa
  8 Stunden. Ein neues Passwort meldet alle anderen Sitzungen dieses Logins ab.

Details: [Core](../backend/src/zaeme/core/README.md)

### Anmeldung mit OpenID Connect

![Anmeldung mit OpenID Connect](screenshots/de/49-oidc.png "Adresse, Client-ID und Secret des Anmeldediensts und die Adressen, die du beim Dienst einträgst.")

Mit diesem Modul melden sich Mitglieder mit dem Konto eines Anmeldediensts an (Keycloak, Authentik,
Nextcloud, Microsoft, Google oder der Hosting-Dienst, der Zäme betreibt). Rollen und Berechtigungen
bleiben in Zäme.

1. Eine Administratorin trägt Zäme beim Dienst ein (die Seite zeigt die Adressen dafür) und füllt
   **Verwaltung → Anmeldung mit OpenID Connect** aus: Adresse des Diensts, Client-ID und Secret.
2. **Verbindung testen**.
3. Jedes Mitglied verknüpft sein Login einmal unter **Meine Daten → Anmelden mit …**. Danach bietet
   die Anmeldeseite **Anmelden mit *Name*** an.

Auf Wunsch verknüpft die erste Anmeldung Logins über die E-Mail-Adresse, und verknüpfte Logins
lassen sich auf den Dienst beschränken (Anmeldung mit Passwort aus).

Details: [Anmeldung mit OpenID Connect](../backend/src/zaeme/modules/oidc/README.md)

### Die Übersicht

![Übersicht für ein Vorstandsmitglied](screenshots/de/02-dashboard-admin.png "Die Übersicht richtet sich nach den Rollen der angemeldeten Person.")

Die Startseite (**Übersicht**) zeigt, was für dich wichtig ist: deine Mitgliedschaft und offene
Rechnungen; für den Vorstand Mitgliederzahlen, Anmeldungen und erklärte Austritte; für Kassier/in
und Revision Kontostände, das Jahresergebnis und offene Forderungen. Module fügen ihre Karten
hinzu: deine nächsten Termine und die GV, offene Spesen, auszuzahlende Löhne, Ausgeliehenes, neue
Dokumente.

## Selbstbedienung für Mitglieder

![Meine Daten](screenshots/de/03-me.png "«Meine Daten»: Mitglieder halten ihre Kontaktdaten aktuell und sehen ihre Rechnungen.")

Jedes Mitglied mit Login kann unter **Meine Daten**:

* seine Kontaktdaten, die **Sprache für Briefe und E-Mails** und für Spesen-Rückzahlungen seine
  IBAN ändern;
* seine Mitgliedschaft, seinen Haushalt und sein Login sehen (ändern kann sie nur der Vorstand);
* seine **Rechnungen** mit QR-Zahlteil öffnen;
* das Passwort ändern und die Zwei-Faktor-Anmeldung einschalten;
* *Keine Rundschreiben per E-Mail* ankreuzen;
* sehen, was die Module ihm zeigen: Gruppen, Spesen, Ausgeliehenes, Dokumente,
  Spendenbestätigungen, Lohnabrechnungen;
* **alle seine Daten exportieren** als Datei (Auskunftsrecht, Art. 25 DSG). Der Export enthält
  alles, was über das Mitglied gespeichert ist, auch die internen Notizen des Vorstands: Schreib
  dort nur, was du dem Mitglied auch zeigen könntest;
* **den Austritt erklären**.

Details: [Core](../backend/src/zaeme/core/README.md)

### Austritt nach Art. 70 ZGB

![Austritt erklären](screenshots/de/04-resign.png "Vor dem Bestätigen sieht das Mitglied, wann der Austritt wirksam wird.")

Ein Mitglied kann immer austreten, mit **sechs Monaten Frist auf Ende Jahr** (Art. 70 Abs. 2 ZGB);
die Statuten dürfen die Frist verkürzen, nicht verlängern. Zäme zeigt das Austrittsdatum, bevor das
Mitglied bestätigt:

| Erklärt am | Frist | Wirksam |
|---|---|---|
| 30. Juni 2026 | 6 Monate | 31.12.2026 |
| 1. Juli 2026 | 6 Monate | 31.12.2027 |
| jeder Tag | 0 Monate | am selben Tag |

Frist und Geschäftsjahr stehen in den **Einstellungen**. Am Austrittsdatum wechselt der Status von
selbst auf *Ausgetreten*.

### Was ein Mitglied nicht sieht

![Kein Zugriff](screenshots/de/19-forbidden.png "Ein einfaches Mitglied, das die Mitgliederliste öffnet, bekommt «Kein Zugriff».")

Ein einfaches Mitglied sieht und ändert **nur die eigenen Daten**. Seiten ohne Berechtigung stehen
nicht im Menü, und wer eine über ihre Adresse öffnet, bekommt **Kein Zugriff**: Der Server prüft
jede Aktion.

Das Menü zeigt **Übersicht**, **Meine Daten** und die Seiten des Vereins (GV, Dokumente, Gruppen,
Termine, Anlässe, Adressbücher, wenn ihre Module eingeschaltet sind). Vorstand, Kassier/in,
Revision und Administration bekommen die Bereiche **Verein**, **Mitglieder**, **Finanzen** und
**Verwaltung**. Auf dem Handy liegt das Menü hinter dem Knopf ☰.

![Ansicht auf dem Handy](screenshots/de/18-mobile.png "Auf dem Handy klappt das Menü hinter den Knopf ☰.")

## Rollen und Berechtigungen

Jedes Login gehört zu einem Mitglied und hat die Rolle **Mitglied**. Weitere Rollen geben Rechte
dazu:

| Berechtigung | Mitglied | Vorstand | Kassier/in | Revisor/in | Administrator/in |
|---|:-:|:-:|:-:|:-:|:-:|
| Eigene Daten, eigene Rechnungen, Datenexport, Austritt | ✓ | ✓ | ✓ | ✓ | ✓ |
| Mitgliederliste sehen | | ✓ | ✓ | | ✓ |
| Mitglieder erfassen und bearbeiten | | ✓ | | | ✓ |
| Buchhaltung und Berichte einsehen | | ✓ | ✓ | ✓ | ✓ |
| Buchen, Rechnungen stellen, Zahlungen erfassen, Jahresabschluss | | | ✓ | | ✓ |
| Datensicherung und git-Synchronisation | | | ✓ | | ✓ |
| Gruppen, Rundschreiben, Generalversammlung, Inventar, Dokumente, Anlässe | | ✓ | | | ✓ |
| Adressbuch aller Mitglieder, API-Tokens | | ✓ | ✓ | | ✓ |
| Löhne einsehen | | | ✓ | ✓ | ✓ |
| Löhne abrechnen | | | ✓ | | ✓ |
| Logins, Rollen, Einstellungen, Module | | | | | ✓ |

![Logins und Rollen](screenshots/de/15-logins-roles.png "«Logins & Rollen»: Administratoren vergeben Rollen per Kontrollkästchen.")

* Die **Revisorin** liest alle Bücher und Berichte, ändert aber nichts und sieht die
  Mitgliederliste nicht.
* Gruppenleitungen verwalten ihre eigene Gruppe und deren Anlässe.
* Die letzte aktive Administratorin lässt sich nicht entfernen. Wer das Häkchen bei *Aktiv*
  entfernt, sperrt ein Login sofort.
* *Logins & Rollen* erklärt jede Rolle für die eingeschalteten Module.

Jedes Modul-README nennt seine eigenen Berechtigungen. Details: [Core](../backend/src/zaeme/core/README.md)

## Mitglieder verwalten

![Mitgliederliste](screenshots/de/05-members.png "Mitgliederliste mit Suche, Filter nach Status und Kategorie und CSV-Export.")

**Mitglieder** zeigt die aktuellen Mitglieder; filtern nach Status und Kategorie, suchen nach Name,
Ort, E-Mail oder einem Zusatzfeld.

* **Mitglied erfassen** (Vorstand): *+ Mitglied erfassen*; nötig sind nur Vor- und Nachname. Jede
  E-Mail-Adresse gehört zu einem Mitglied, weil sie auch zum Anmelden dient.
* **Bearbeiten** auf der Seite des Mitglieds: Personalien, Kategorie, Status, Daten, Funktion,
  interne Notizen, *Keine Mahnungen*.
* **CSV-Export** lädt alle Mitglieder jedes Status herunter; die Datei öffnet sich in Excel.
* **Import** vieler Mitglieder auf einmal: Wer den Server betreibt, nimmt `zaeme import-members`
  mit einer CSV-Datei in den Spalten des Exports. Die Web-App hat keinen Import.
* Die Seite des Mitglieds zeigt auch das Login, die Rechnungen (und für Kassier/in
  *Einzelrechnung*) und die letzten 20 Änderungen mit der Person, die sie gemacht hat.

![Seite eines Mitglieds](screenshots/de/06-member-detail.png "Seite eines Mitglieds: Personalien, Mitgliedschaft, Login, Rechnungen und Änderungsprotokoll.")

**Status:** Beitritt beantragt · Mitglied · Austritt erklärt · Ausgetreten · Ausgeschlossen ·
Verstorben · Extern (kein Mitglied, siehe [Spesen](#arbeit-abrechnen-externe-personen)).

**Löschen** lassen sich die Daten eines ehemaligen Mitglieds erst nach der **Aufbewahrungsfrist**
(standardmässig 5 Jahre nach dem Austrittsdatum, Art. 61a ZGB); trag das Austrittsdatum auch bei
ausgeschlossenen oder verstorbenen Mitgliedern ein. Dann erscheint auf der Seite des Mitglieds
*Personendaten löschen*. Buchungen und Belege bleiben, weil die Bücher 10 Jahre aufbewahrt werden.

Details: [Core](../backend/src/zaeme/core/README.md)

### Zusatzfelder für Mitglieder

Unter **Einstellungen → Zusatzfelder für Mitglieder** legt die Administratorin Felder wie
*Instrument* oder *T-Shirt-Grösse* an (Text, Zahl, Datum oder eine Auswahl). Jedes Feld ist *nur
Vorstand*, für das Mitglied *sichtbar* oder *sichtbar und änderbar*. Die Felder erscheinen auf der
Seite des Mitglieds und im CSV-Export. Wer ein Feld entfernt, behält die bereits erfassten Werte.

### Haushalte

![Haushalte](screenshots/de/32-households.png "Mitglieder, die zusammenleben, erhalten eine gemeinsame Beitragsrechnung an ihre Kontaktperson.")

Das Modul **Haushalte** verbindet Mitglieder, die zusammenleben, damit der Beitragslauf **eine
Rechnung an die Kontaktperson des Haushalts** stellt.

1. Auf der Seite eines Mitglieds oder unter *Mitglieder → Haushalte* auf *Haushalt erfassen*
   klicken.
2. Auf der Seite des Haushalts die anderen Mitglieder hinzufügen und die Kontaktperson wählen.
3. Auf Wunsch eine Kategorie als **pro Haushalt** markieren (*Einstellungen → Mitgliederkategorien
   & Beiträge*), zum Beispiel eine Familienmitgliedschaft; ihr Beitrag zählt dann einmal pro
   Haushalt.

Die anderen Mitglieder sehen die Rechnungen an den Haushalt nur zum Lesen. Wer ein Mitglied aus dem
Haushalt löst, behält die Geschichte.

Details: [Haushalte](../backend/src/zaeme/modules/households/README.md)

### Inventar

![Inventar](screenshots/de/38-inventory.png "Die Gegenstände des Vereins mit Kategorie, Wert und wer sie ausgeliehen hat.")

Das Modul **Inventar** führt Instrumente, Kostüme und Material unter *Mitglieder → Inventar*.

* **Gegenstand erfassen** mit Name, Kategorie, Seriennummer, Wert und Standort.
* **Ausleihen** auf seiner Seite: Mitglied und Datum wählen. *Rückgabe erfassen*, wenn er
  zurückkommt; frühere Ausleihen bleiben aufgelistet.
* **Ausmustern**, was verkauft oder verloren ist, statt es zu löschen.

Mitglieder sehen ihre eigenen Ausleihen unter *Meine Daten*. Das Inventar ist keine Buchhaltung:
Einen Kauf buchst du wie gewohnt.

Details: [Inventar](../backend/src/zaeme/modules/inventory/README.md)

## Buchhaltung

![Buchhaltung](screenshots/de/07-finance.png "Kontostände aller Konten im Geschäftsjahr und die letzten Buchungen.")

Die Bücher sind echte doppelte Buchhaltung im offenen Format [beancount](https://beancount.github.io/),
aber im Alltag erfasst du nur **Einnahmen** oder **Ausgaben**. Die meisten Vereine brauchen nur
eine einfache Buchhaltung (Art. 957 Abs. 2 OR); Bilanz und Erfolgsrechnung ergeben sich von selbst.

Details: [Core](../backend/src/zaeme/core/README.md)

### Buchung erfassen

![Ausgabe erfassen](screenshots/de/08-book-expense.png "Eine Ausgabe: Datum, Betrag, Text, das Konto, das bezahlt hat, und die Art der Ausgabe, mit Beleg.")

| Formular | Fragt nach | Typisch für |
|---|---|---|
| **Einnahme** | Geldkonto + Art der Einnahme | Spenden, Einnahmen aus Anlässen, Beiträge der Gemeinde |
| **Ausgabe** | Geldkonto + Art der Ausgabe | Miete, Material, Bankspesen |
| **Umbuchung** | Soll- und Habenkonto | Eröffnungsbilanz, Kasse auf die Bank |

* Beträge tippst du schweizerisch: `1'234.50` oder `12,30`.
* Hänge den **Beleg** an: ein PDF oder ein Handyfoto (bis 15 MB). Fotos werden verkleinert und ihre
  Standortdaten entfernt. HEIC-Dateien vom iPhone werden abgelehnt: JPG oder PDF hochladen.
* **Buchen & nächste** speichert und öffnet ein leeres Formular. Im Journal markiert 📎 die
  Buchungen mit Beleg.

### Belege, Storno und Kontoblatt

![Beleg](screenshots/de/10-voucher.png "Jede Buchung ist ein nummerierter Beleg mit Soll, Haben und der Person, die sie erfasst hat.")

* Jede Buchung bekommt eine **Belegnummer** (`2026-0001`, `2026-0002` …).
* Buchungen werden **nie geändert oder gelöscht**. Einen Fehler korrigierst du mit **Stornieren**
  (mit Grund und Datum) und buchst dann richtig neu. So bleiben die Bücher nachprüfbar (Art. 957a
  OR).
* Eine Buchung, die die Bücher verletzen würde (nicht ausgeglichen, unbekanntes Konto,
  abgeschlossene Periode), wird abgelehnt.

![Kontoblatt](screenshots/de/09-account-ledger.png "Kontoblatt mit Anfangsbestand und laufendem Saldo.")

Das **Journal** zeigt die Buchungen eines Jahres; wähl ein Konto für sein Kontoblatt mit laufendem
Saldo. Beides gibt es als CSV.

### Kontenplan

Der Standard-Kontenplan folgt dem Schweizer **Kontenrahmen KMU** (1xxx Aktiven, 2xxx Passiven und
Eigenkapital, 3xxx Ertrag, 4xxx–6xxx Aufwand). Neue Konten eröffnest du unter **Kontenplan**.
Forderungen werden automatisch pro Mitglied geführt. *Kasse* (1000) und *Bank* (1020) sind die
Geldkonten in den Formularen für Einnahmen und Ausgaben.

### Projekte (Kostenstellen)

![Projekte](screenshots/de/33-projects.png "Ertrag, Aufwand und Ergebnis pro Projekt im Geschäftsjahr.")

Ein Projekt ist alles, dessen Ergebnis du für sich sehen willst: das Sommerfest, die Jugendabteilung,
ein Fonds.

1. Unter *Buchhaltung → Projekte* anlegen.
2. Beim Buchen, beim Bankimport oder beim Genehmigen von Spesen im Feld **Projekt** wählen.
3. *Buchhaltung → Projekte* und die Jahresrechnung zeigen Ertrag, Aufwand und Ergebnis pro Projekt.

Ein falsches Projekt korrigierst du auf dem Beleg mit **Projekt ändern**. Ein fertiges Projekt
schliesst du ab (Häkchen bei *aktiv* entfernen); es bleibt in den Berichten.

## Rechnungen und QR-Rechnung

![Rechnungen](screenshots/de/11-invoices.png "Offene oder alle Rechnungen und der jährliche Beitragslauf.")

Das Modul **Mitgliederbeiträge** stellt Mitgliedern Rechnungen mit Schweizer QR-Rechnung und
verfolgt die Zahlungen. Der Status einer Rechnung ergibt sich aus der Buchhaltung: **offen**,
**überfällig**, **teilbezahlt**, **bezahlt** oder **storniert**.

Details: [Mitgliederbeiträge](../backend/src/zaeme/modules/invoices/README.md)

### Mitgliederbeiträge mit einem Klick

1. Auf **Mitgliederbeiträge verrechnen** klicken.
2. Periode (`2026` oder `2025/26`), Rechnungsdatum, Fälligkeit und Kategorien wählen.
3. Zäme stellt jedem aktuellen Mitglied dieser Kategorien den Beitrag seiner Kategorie in
   Rechnung. Ein zweiter Lauf für dieselbe Periode überspringt, wer schon eine Rechnung hat.

Eine Kategorie mit Beitrag 0 (Ehrenmitglieder) bekommt keine Rechnung. Für eine einzelne Rechnung
(eine Reise, ein Kurs) nimmst du *Einzelrechnung* auf der Seite des Mitglieds. Mit dem Modul
Haushalte bekommt ein Haushalt eine Rechnung an seine Kontaktperson.

**Stornieren:** Eine Rechnung wird nie gelöscht. Öffne ihre Buchung und klick **Stornieren** mit
einem Grund; die Rechnung ist dann *storniert*.

### QR-Zahlteil

![Rechnung mit QR-Rechnung](screenshots/de/12-invoice-qr.png "Rechnung mit Schweizer QR-Zahlteil. Mitglieder sehen für ihre eigenen Rechnungen dieselbe Seite.")

* Der Zahlteil folgt dem Standard der Schweizer QR-Rechnung, in CHF oder EUR, mit IBAN oder
  QR-IBAN.
* Er braucht die Adresse und die IBAN des Vereins in den **Einstellungen**; bis dahin warnt die
  Rechnungsliste.
* Mitglieder öffnen ihre eigenen Rechnungen unter **Meine Daten** und zahlen, indem sie den Code
  scannen.
* **Zahlung erfassen** auf der Rechnung bucht einen Zahlungseingang; für eine Teilzahlung den Betrag
  ändern. Mit dem Bankimport geht das von selbst.

### PDF-Briefe und Sammeldruck

![PDF-Brief](screenshots/de/21-invoice-pdf.png "PDF-Brief für ein Fenstercouvert, unten der QR-Zahlteil.")

* **PDF** auf einer Rechnung gibt einen A4-Brief für ein Schweizer Fenstercouvert, mit dem
  QR-Zahlteil zum Abtrennen, in der Sprache des Mitglieds.
* **Offene Rechnungen drucken (PDF)** legt alle offenen Rechnungen in ein PDF, nach PLZ sortiert.
  Ist E-Mail eingeschaltet, enthält es nur die Briefe für Mitglieder ohne E-Mail-Adresse.
* Jede Rechnung wird zudem einmal so archiviert, wie sie gestellt wurde: **Original** öffnet diese
  Fassung.

### Mahnungen

![Mahnungen](screenshots/de/20-reminders.png "Überfällige Rechnungen mit ihrer nächsten Stufe und Gebühr.")

Das Modul **Mahnwesen** listet die überfälligen Rechnungen unter **Rechnungen → Mahnungen**.

1. Die Rechnungen ankreuzen und das Datum wählen.
2. **Mahnungen erstellen** klicken: Zäme rechnet allfällige Gebühren zur Rechnung, setzt eine neue
   Zahlungsfrist und gibt dir die Briefe als ein PDF (oder schickt sie per E-Mail, wo eine Adresse
   bekannt ist).

Stufen, Tage und Gebühren stehen in den **Einstellungen** (standardmässig eine kostenlose
Zahlungserinnerung, dann Gebühren von 5.00 und 10.00). Mitglieder mit *Keine Mahnungen* werden
übersprungen. Verlange Gebühren nur, wenn die Statuten oder das Beitragsreglement sie vorsehen.

Details: [Mahnwesen](../backend/src/zaeme/modules/reminders/README.md)

### Bankimport

![Bankimport](screenshots/de/30-bank.png "Eine camt-Datei aus jedem Schweizer E-Banking hochladen und die Vorschläge vor dem Buchen prüfen.")

Mit dem Modul **Bankimport** bucht die Kassierin den Kontoauszug, statt ihn abzutippen.

1. Den Kontoauszug (camt.053, camt.054 oder camt.052 als XML) aus dem E-Banking herunterladen.
2. Unter *Buchhaltung → Bankdatei importieren* hochladen.
3. Den Vorschlag für jede Zeile prüfen: eine **Rechnungszahlung** (erkannt an QR-Referenz, Nummer
   oder Betrag und Name), die **Auszahlung** von Spesen oder eines Lohns oder eine **andere
   Buchung** auf das Konto, das du wählst. Schon importierte Zeilen werden übersprungen.
4. Die Zeilen ankreuzen und buchen. Die Datei bleibt als Beleg.

Hinweise zeigen Teilzahlungen, Überzahlungen und schon bezahlte Rechnungen an.

Details: [Bankimport](../backend/src/zaeme/modules/bank/README.md)

### Versand per E-Mail

Ist auf dem Server ein Mailserver eingerichtet, verschickt das Modul **E-Mail**, was Zäme sonst
druckt: Rechnungen (*Offene Rechnungen per E-Mail senden*), Mahnungen, Login-Einladungen und
Passwort-Links, Gruppennachrichten, Einladungen zur GV, Bestätigungen von Anlässen, Meldungen zu
Spesen und Rundschreiben. Jede Mail ist in der Sprache des Mitglieds. Die **Einstellungen** zeigen
den Mailstatus und haben *Test-E-Mail senden*. Ohne E-Mail geht alles über den Druck.

Details: [E-Mail](../backend/src/zaeme/modules/mail/README.md)

### Rundschreiben an eine Auswahl von Mitgliedern

![Rundschreiben](screenshots/de/34-circular.png "Empfänger nach Status, Kategorie und Gruppe wählen, sehen, wer keine Adresse hat, und senden.")

1. Unter **Mitglieder** auf **E-Mail an diese Auswahl** klicken.
2. Status, Kategorie und mit dem Modul Gruppen eine Gruppe wählen. Zäme zeigt, wer die Mail
   bekommt, wer keine Adresse hat (ihnen einen Brief schicken) und wer abbestellt hat.
3. Betreff und Text schreiben und senden.

Mitglieder bestellen ab mit *Keine Rundschreiben per E-Mail* unter *Meine Daten*; jedes
Rundschreiben sagt, wie.

## Online-Mitgliedschaftsantrag

![Anmeldeformular](screenshots/de/22-apply.png "Das öffentliche Anmeldeformular mit Links zu Statuten und Datenschutzerklärung.")

Mit dem Modul **Online-Anmeldung** kann sich jede Person über ein öffentliches Formular anmelden
(die Einstellungen zeigen seine Adresse für deine Website). Spam bleibt draussen, ohne fremden
Dienst.

1. Die Anmeldung erscheint als Mitglied mit Status *Beitritt beantragt*.
2. Auf ihrer Seite **nimmt** der Vorstand sie mit dem Eintrittsdatum **an**; die Kassierin kann
   gleichzeitig den Beitrag in Rechnung stellen.
3. Oder er **lehnt** sie **ab**: Der Eintrag wird gelöscht, da die Person nie Mitglied wurde.

![Offene Anmeldung](screenshots/de/23-application.png "Der Vorstand nimmt eine Anmeldung an, auf Wunsch mit Beitragsrechnung, oder lehnt sie ab.")

Details: [Online-Anmeldung](../backend/src/zaeme/modules/applications/README.md)

## Gruppen und Termine

![Gruppen](screenshots/de/24-groups.png "Selbst angelegte Gruppen und die automatischen Gruppen für alle Mitglieder, den Vorstand und jede Kategorie.")

Mit dem Modul **Gruppen & Termine** bekommen Arbeitsgruppen und Kommissionen ihren eigenen Bereich.
Der Vorstand legt eine Gruppe an und wählt ihre **Leitung**; die Leitung schreibt der Gruppe, plant
Termine und wählt die Mitglieder. **Automatische Gruppen** (alle Mitglieder, der Vorstand, jede
Kategorie) bilden sich von selbst; ihnen schreibt nur der Vorstand.

![Eine Gruppe](screenshots/de/25-group.png "Eine Gruppe aus Sicht ihrer Leitung: Nachricht schreiben, Termin oder Terminumfrage planen.")

* **Nachrichten** bleiben in Zäme, auch für spätere Mitglieder; ist E-Mail eingeschaltet, gehen sie
  auch in die Postfächer der Gruppe.
* **Termine**: Mitglieder antworten mit *ja*, *nein* oder *vielleicht*. Die ganze Gruppe sieht die
  Antworten und Bemerkungen. Präsenzliste drucken; den Termin in einen Kalender übernehmen. Ein
  Termin kann sich wiederholen (wöchentlich, monatlich …).
* **Terminumfragen**: Mitglieder kreuzen die Daten an, die ihnen passen; die Leitung legt das beste
  fest, und die Gruppe wird eingeladen.

![Ein Termin](screenshots/de/26-meeting.png "Ein Termin aus Sicht eines Mitglieds: Angaben, meine Antwort, die Antworten aller.")

![Terminumfrage](screenshots/de/27-poll.png "Jedes Mitglied kreuzt die Daten an, die ihm passen; die Leitung legt den Termin fest.")

**Termine** listet die kommenden Termine aller deiner Gruppen. Dort erstellst du ein persönliches
**Kalender-Abo** fürs Handy oder für Outlook. Es wird einmal angezeigt: Behandle es wie ein
Passwort.

![Termine](screenshots/de/28-dates.png "Die kommenden Termine aller meiner Gruppen und das persönliche Kalender-Abo.")

Details: [Gruppen & Termine](../backend/src/zaeme/modules/groups/README.md)

## Anlässe

![Anlässe](screenshots/de/40-events.png "Kommende Anlässe mit freien Plätzen und das Formular für einen neuen Anlass.")

Mit dem Modul **Anlässe** (braucht Gruppen) schreiben der Vorstand oder die Leitung einer Gruppe
Anlässe aus: ein Konzert, einen Kurs, das Sommerfest.

1. Den Anlass unter **Anlässe** erfassen: Datum, Ort, Beschreibung, Anzahl Plätze, auf Wunsch eine
   Warteliste und ein Anmeldeschluss.
2. Mitglieder melden sich angemeldet an. Bei einem **öffentlichen** Anlass gibst du den
   Anmeldelink weiter: Gäste melden sich ohne Login an.
3. Wer organisiert, sieht die Liste und exportiert sie als CSV.

![Ein Anlass](screenshots/de/41-event.png "Anmeldungen mit CSV-Export, der öffentliche Anmeldelink, den Anlass absagen.")

![Öffentliche Anmeldung](screenshots/de/42-signup.png "Gäste melden sich ohne Login an und stimmen der Datenschutzerklärung zu.")

Sagt jemand ab, rückt die Warteliste nach. Die Anmeldungen von Gästen werden einige Tage nach dem
Anlass gelöscht (standardmässig 30), wie es der Datenschutz verlangt.

Details: [Anlässe](../backend/src/zaeme/modules/events/README.md)

## Adressbücher

![Adressbücher](screenshots/de/43-address-books.png "Ein Adressbuch pro Gruppe zum Herunterladen und wer deine eigenen Kontaktdaten sieht.")

Mit dem Modul **Adressbücher** (braucht Gruppen) hat jede Gruppe ein Adressbuch (vCard) fürs Handy
oder das Mailprogramm.

* Der Vorstand sieht alle Mitglieder. Andere sehen nur die Mitglieder, die ihre Daten teilen.
* Jedes Mitglied bestimmt auf der Seite *Adressbücher*, wer seine Daten sieht (*nur der Vorstand*,
  *meine Gruppen* oder *alle Mitglieder*) und welche (E-Mail, Telefon, Adresse).
* Auf Wunsch verbindet eine Administratorin unter *Verwaltung → Kalender und Adressbücher* einen
  **CalDAV/CardDAV-Server** (Nextcloud, Radicale …); die Handys holen die Adressbücher und Kalender
  der Gruppen dann dort. Nimm ein App-Passwort. Zäme schreibt nur in eine Richtung: Korrigiere
  Dinge in Zäme.

![Kalender und Adressbücher](screenshots/de/44-dav.png "Die Verbindung zu einem CalDAV/CardDAV-Server; das Passwort wird verschlüsselt gespeichert.")

Details: [Adressbücher](../backend/src/zaeme/modules/addressbooks/README.md)

## Generalversammlung

![Generalversammlung](screenshots/de/35-assembly.png "Traktanden, Präsenz, Abstimmungen und Wahlen und das Protokoll.")

Die Generalversammlung ist das oberste Organ des Vereins (Art. 64 ZGB). Mit dem Modul
**Generalversammlung** bereitet der Vorstand sie unter **Verein → GV** vor:

1. **Planen**: Datum, Ort und Traktanden (Information, Abstimmung, Wahl). Eine neue Versammlung kann
   mit den üblichen Traktanden beginnen.
2. **Einladen**: den Musterbrief prüfen, dann alle Mitglieder einladen, per E-Mail oder Brief. Zäme
   verweigert eine Einladung nach Ablauf der Frist (20 Tage, wenn die Einstellungen nichts anderes
   sagen).
3. **Antworten**: Mitglieder antworten mit *Ich komme* oder *Entschuldigt*.
4. **Am Tag**: die Präsenzliste zum Unterschreiben drucken, die Anwesenden ankreuzen.
5. **Beschlüsse**: Ja, Nein und Enthaltungen eintragen; Zäme zeigt das Ergebnis nach dem Mehr
   (standardmässig die Mehrheit der anwesenden Mitglieder, Art. 67 ZGB). Beschliessen lässt sich
   nur über Traktanden, die in der Einladung standen.
6. **Protokoll**: Zäme entwirft es mit Präsenz und Beschlüssen; ergänze die Diskussion und
   genehmige es. Die Versammlung ist dann abgeschlossen.

Mitglieder sehen Einladungen, Traktanden, Beschlüsse und genehmigte Protokolle.

Details: [Generalversammlung](../backend/src/zaeme/modules/assembly/README.md)

## Spesen

![Spesen](screenshots/de/36-expenses.png "Eingereichte und genehmigte Spesen, bereit für die Zahlungsdatei pain.001.")

Mit dem Modul **Spesen** bekommen Mitglieder ihr Geld ohne Papier zurück.

**Mitglied:** Unter **Spesen** Datum, Betrag, Zweck und ein Foto der Quittung erfassen. Deine IBAN
trägst du einmal unter *Meine Daten* ein. Bis entschieden ist, kannst du eine Abrechnung
zurückziehen.

**Kassier/in** (*Buchhaltung → Spesen*; die Übersicht zeigt neue Spesen):

1. **Genehmigen** mit dem Aufwandkonto (und Projekt) oder **ablehnen** mit einem Grund.
2. Die **Zahlungsdatei** (pain.001) mit allen genehmigten Spesen herunterladen und im E-Banking
   hochladen. Zäme zahlt selbst nichts.
3. Die Zahlungen buchen: den Kontoauszug importieren oder die Spesen ankreuzen und von Hand buchen.

Spesen, die eine Kassierin für sich selbst genehmigt oder auszahlt, sind für die Revision markiert.

Details: [Spesen](../backend/src/zaeme/modules/expenses/README.md)

### Arbeit abrechnen, externe Personen

* Neben Spesen kann ein Mitglied **Arbeit** abrechnen: Stunden × Ansatz oder einen Betrag. Ohne
  eigene Rechnung macht Zäme einen Arbeitsrapport als Beleg. Wer nicht selbständig erwerbend ist,
  bekommt Lohn: Die Kassierin sieht einen Hinweis, und über CHF 2'500 im Jahr gehört er in die
  [Löhne](#anstellungen-und-lohne).
* **Externe Personen** (keine Mitglieder, vom Verein bezahlt) werden mit dem Status *Extern (kein
  Mitglied)* erfasst und bekommen ein Login, um Spesen und Arbeit abzurechnen. Sie bekommen keine
  Beitragsrechnung, keine Einladung zur GV und keine Rundschreiben.

## Spenden

![Spenden](screenshots/de/37-donations.png "Jahressummen pro Spender/in, Buchungsformular und Spendenbestätigungen als PDF.")

Mit dem Modul **Spenden** zeigt *Buchhaltung → Spenden* die Spenden eines Jahres pro Spender/in.

1. **Spende buchen**: Spender/in (ein Mitglied oder eine externe Person), Datum, Betrag, Konto.
2. Am Jahresende **Bestätigungen ausstellen**: Jede Spenderin bekommt eine nummerierte Bestätigung
   mit den Spenden des Jahres und dem Text zur Steuerbefreiung aus den Einstellungen (ohne diesen
   Text ist es ein Dankesbrief). Ein Mindestbetrag lässt kleine Spenden weg.
3. Alle in einem PDF drucken, nach PLZ sortiert.

Ändert sich eine Spende nach dem Ausstellen, ist die Bestätigung *veraltet*: Stell sie neu aus.
Mitglieder finden ihre eigenen Bestätigungen unter *Meine Daten*.

Details: [Spenden](../backend/src/zaeme/modules/donations/README.md)

### Unterstützer/innen

Unter *Spenden → Unterstützer/innen* legt die Kassierin Stufen fest (zum Beispiel: mindestens
CHF 100 in 12 Monaten). Zäme berechnet aus den Spenden die Stufe jeder Spenderin und bis wann sie
gilt. Andere Systeme können die Liste mit einem [API-Token](#api-tokens) lesen.

## TWINT

Mit dem Modul **TWINT** zeigt der Verein seine TWINT-Codes dort, wo bezahlt wird, und bucht die
Auszahlungen. Zäme macht keine TWINT-Codes: Du bekommst sie gratis im Portal von TWINT, am besten
einen pro Zweck.

1. Den Code unter *Buchhaltung → TWINT* erfassen: Name, Zahlungslink oder Bild, Ertragskonto, auf
   Wunsch eine Gruppe, ein Anlass oder ein Projekt. Gruppenleitungen und wer einen Anlass
   organisiert, erfassen ihre eigenen.
2. Das Plakat (*Zum Ausdrucken (PDF)*) für den Stand drucken.
3. Wenn TWINT auszahlt, pro Code den Bruttobetrag und die Gebühr aus der Abrechnung von TWINT
   erfassen, mit der Abrechnung als Beleg. Der Bankimport ordnet die Gutschrift von TWINT dann zu.

Details: [TWINT](../backend/src/zaeme/modules/twint/README.md)

## Anstellungen und Löhne

![Anstellungen & Löhne](screenshots/de/45-employment.png "Anstellungen, offene Entwürfe und Auszahlungen und die Fristen.")

Viele Vereine bezahlen einigen Personen ein wenig: der Dirigentin, einem Trainer, der Reinigung.
Das Modul **Anstellungen & Löhne** (*Finanzen → Löhne*) rechnet ihren Lohn nach den Schweizer
Regeln ab, die in einer Tabelle am häufigsten schiefgehen: AHV/IV/EO, ALV, Unfallversicherung,
geringfügige Löhne bis CHF 2'500 im Jahr, Kulturvereine.

1. **Einstellungen und Sätze**: Art des Vereins, Ausgleichskasse, Unfallversicherer, die Sätze, die
   sie festlegen.
2. **Anstellung erfassen** für ein Mitglied oder eine externe Person: Lohn pro Monat, Stunde,
   Einsatz oder Jahr, AHV-Nummer, IBAN.
3. **Stunden und Einsätze** erfassen, wenn sie anfallen.
4. **Lohnlauf**: den Monat wählen; Zäme macht pro Anstellung einen Entwurf der Lohnabrechnung mit
   Berechnung und Warnungen. Prüfen, dann buchen.
5. **Auszahlung**: die pain.001-Datei fürs E-Banking herunterladen; der Bankimport bucht die
   Auszahlungen.
6. **Das Jahr**: die AHV-Lohnmeldung (bis 30. Januar) und die Angaben für die Lohnausweise.

![Eine Lohnabrechnung](screenshots/de/46-payslip.png "Bruttolohn, Abzüge, Nettolohn und die Beiträge des Vereins.")

![Das Lohnjahr](screenshots/de/47-employment-year.png "Zahlen pro Person für die Lohnmeldung und die Lohnausweise.")

Eine gebuchte Lohnabrechnung wird nie geändert: Korrigiere sie mit *Korrigieren*. Angestellte mit
Login sehen ihre Lohnabrechnungen unter *Meine Daten*. Für mehr als einige Angestellte ist ein
Lohnprogramm oder eine Treuhänderin die bessere Wahl.

Details: [Anstellungen & Löhne](../backend/src/zaeme/modules/employment/README.md)

## Dokumente

![Dokumente](screenshots/de/39-documents.png "Statuten, Reglemente und Protokolle mit ihren Fassungen, für den Vorstand oder für alle Mitglieder.")

Mit dem Modul **Dokumente** liegen Statuten, Reglemente, Protokolle und Jahresberichte an einem Ort.

1. Ein Dokument **hochladen** mit Titel, Art, Datum und Sichtbarkeit: *nur Vorstand* oder *alle
   Mitglieder*.
2. Für eine überarbeitete Fassung *Neue Fassung hochladen*: Die alten bleiben.
3. Ein Dokument, das nicht mehr gilt, **archivieren**, statt es zu löschen.

Unter *Einstellungen → Statuten & Recht* kann der Link zu den Statuten auf die gültigen Statuten
zeigen; das Anmeldeformular verlinkt sie auch. Mit dem Modul Generalversammlung stehen Einladungen
und Protokolle ebenfalls hier.

Details: [Dokumente](../backend/src/zaeme/modules/documents/README.md)

## API-Tokens

![API-Tokens](screenshots/de/48-tokens.png "Lesezugriff für ein anderes Programm, beschränkt auf gewählte Bereiche und ein Ablaufdatum.")

Mit dem Modul **API-Tokens** kann ein anderes Programm (eine Tabelle, ein Skript, die Website) die
Mitgliederliste oder die Bücher ohne Passwort lesen.

1. Unter **Verwaltung → API-Tokens** einen Namen, was es lesen darf, und ein Ablaufdatum angeben.
2. Das Token kopieren: Es wird einmal angezeigt.
3. *Widerrufen* beendet es jederzeit; die Liste zeigt, wann es zuletzt benutzt wurde.

Ein Token liest nur und nie mehr als dein eigenes Login. Es endet, wenn sich dein Passwort ändert.

Details: [API-Tokens](../backend/src/zaeme/modules/tokens/README.md)

## Jahresrechnung und Jahresabschluss

![Jahresrechnung](screenshots/de/13-annual-accounts.png "Erfolgsrechnung und Bilanz mit Vorjahreszahlen und Unterschriftszeilen.")

**Jahresrechnung** zeigt Erfolgsrechnung und Bilanz jedes Geschäftsjahrs mit dem Vorjahr, das
Ergebnis pro [Projekt](#projekte-kostenstellen) und Unterschriftszeilen. **Drucken / PDF** für die
Revision und die Generalversammlung. Ein laufendes Jahr ist als *provisorisch* markiert.

![Jahresabschluss](screenshots/de/14-year-close.png "Der Jahresabschluss prüft die Bücher, bevor er die Periode sperrt.")

**Jahresabschluss**, ein Jahr nach dem anderen, das älteste zuerst:

1. Zäme prüft, dass die Bücher stimmen, das Jahr vorbei ist und die Bilanz aufgeht.
2. Mit der Eingabe des Jahres bestätigen.
3. Das Jahr ist gesperrt: Korrekturen gehen ins nächste Jahr, und ein git-Tag markiert die
   abgeschlossenen Bücher, sodass jede Änderung erkennbar ist (GeBüV).

Abschlussbuchungen braucht es keine: Das Ergebnis wird von selbst vorgetragen. Wenn du mit Zäme
beginnst, buchst du die Eröffnungsbilanz einmal mit einer *Umbuchung*.

Details: [Core](../backend/src/zaeme/core/README.md)

### Budget

![Budget](screenshots/de/29-budget.png "Geplante Erträge und Aufwände pro Konto neben dem Budget und den Ist-Zahlen des Vorjahrs.")

Mit dem Modul **Budget** hält *Buchhaltung → Budget* einen Betrag pro Ertrags- und Aufwandkonto
für ein Geschäftsjahr, auch das kommende.

1. Als Start *Budget des Vorjahrs übernehmen* oder die Beträge eintippen.
2. Speichern.

Die Jahresrechnung zeigt dann die Spalten *Budget* und *Abweichung*.

Details: [Budget](../backend/src/zaeme/modules/budget/README.md)

## Module

![Module](screenshots/de/31-modules.png "Optionale Module ein- und ausschalten; Ausschalten löscht keine Daten.")

Mitglieder und Buchhaltung sind immer da. Die anderen Module schaltet eine Administratorin unter
**Verwaltung → Module** ein, sodass ein kleiner Verein nur sieht, was er braucht. Der
[Überblick](#uberblick) listet sie auf.

* **Ausschalten löscht nichts**: Die Daten sind wieder da, wenn du das Modul wieder einschaltest,
  und seine Buchungen bleiben in den Büchern. Der Datenexport eines Mitglieds enthält weiterhin
  alles.
* Ein Modul, das ein anderes braucht (Mahnwesen und Haushalte brauchen Mitgliederbeiträge; Anlässe
  und Adressbücher brauchen Gruppen), wird zusammen mit diesem eingeschaltet.
* Die Seite **Hilfe** hat eine Karte für jedes eingeschaltete Modul. *Hilfe → Über Zäme* zeigt die
  Version und den Quellcode.

### Erweiterungen

Ein Verein kann ein Modul eigens für sich schreiben lassen, als **Erweiterung**. Wer Zäme betreibt,
installiert sie; sie erscheint dann auf der Seite *Module*, markiert als *Erweiterung*, und bleibt
aus, bis du sie einschaltest. Eine Erweiterung sieht alle Daten: Schalte sie nur ein, wenn du ihrer
Herkunft vertraust. Für Entwickler/innen: [MODULES-AUTHORS.md](MODULES-AUTHORS.md).

## Einstellungen

![Einstellungen](screenshots/de/16-settings.png "Angaben zum Verein, IBAN für QR-Rechnungen, gesetzliche Optionen und Mitgliederkategorien mit ihren Beiträgen.")

Administratorinnen ändern die Einstellungen unter **Verwaltung → Einstellungen**:

* Name, Adresse, E-Mail und **IBAN** des Vereins (nötig für QR-Rechnungen);
* Standardsprache, Beginn des Geschäftsjahrs, Austrittsfrist, Aufbewahrungsfrist;
* **Mitgliederkategorien** und ihre Beiträge;
* Zusatzfelder für Mitglieder, Couvertfenster, Links zu Statuten und Datenschutzerklärung;
* die Einstellungen der eingeschalteten Module (Mahnstufen, Einladungsfrist und Mehr der GV, Text
  der Spendenbestätigung, Mailstatus …).

*Logins & Rollen*, *Module*, *Anmeldung mit OpenID Connect*, *Kalender und Adressbücher* und
*Löhne → Einstellungen und Sätze* haben eigene Seiten.

## Daten, Backup und Teilen

![Daten und Backup](screenshots/de/17-data-backup.png "Backup mit einem Klick, Integritätsprüfung, privates git-Remote und das Änderungsprotokoll.")

Alle Daten sind ein Ordner mit einfachen Textdateien, der zugleich ein git-Repository ist. **Jede
Änderung ist ein Commit** mit Autorin und Zeit; so ist die Geschichte vollständig und
manipulationssicher nachweisbar.

Unter **Verwaltung → Daten & Backup** (Kassier/in und Administrator/in):

* **Komplett-Backup herunterladen**: eine Datei mit der ganzen Geschichte. Wiederherstellen mit
  `git clone`.
* **Integrität prüfen**: prüft die git-Daten und die Bücher. Regelmässig ausführen (GeBüV).
* **Privates git-Remote** (trägt die Administratorin ein): Zäme pusht nach jedem Speichern; Push
  und Pull gehen auch von Hand. Nimm einen SSH-Deploy-Key, nie ein Passwort in der Adresse.
* Das Änderungsprotokoll, die abgeschlossenen Jahre und allfällige fehlgeschlagene
  Hintergrundaufgaben.

Die Bücher öffnen sich in anderen beancount-Werkzeugen (Fava); Mitglieder und Einstellungen sind
YAML-Dateien, die du in jedem Editor lesen kannst.

Einiges bleibt auf dem Server und ist **nicht im Backup**: Zwei-Faktor-Einrichtungen, API-Tokens,
Kalender-Links, die Verbindungen zum Kalenderserver und zu OpenID Connect. Nach dem
Wiederherstellen aus der Backup-Datei richtest du diese neu ein; Mitglieder, Bücher und Dokumente
sind vollständig.

> Die Daten enthalten Personendaten. Speichere sie nur in **privaten** Repositories und gib nur
> dem Vorstand Zugriff.
{: .warn }

Details: [Core](../backend/src/zaeme/core/README.md) und [ARCHITECTURE.md](ARCHITECTURE.md)

### Was im Hintergrund läuft

Ein zweites Programm, der **Worker**, läuft neben der App (Docker startet ihn): Er verschickt
E-Mails, archiviert PDFs als Belege, pusht ins git-Remote, gleicht den Kalenderserver ab und lässt
einmal pro Stunde Austritte wirksam werden und räumt auf. Eine fehlgeschlagene Aufgabe wird
wiederholt und unter *Daten & Backup* angezeigt.

### Kommandozeile (für den Betrieb des Servers)

Die meiste Arbeit geschieht in der App. `zaeme --help` listet die Befehle auf dem Server auf, zum
Beispiel `zaeme init` (ein neuer Verein), `zaeme reset-password` (wenn die einzige Administratorin
ausgesperrt ist), `zaeme import-members`, `zaeme check` und `zaeme demo`. Siehe
[HOSTING.md](HOSTING.md).

## Zäme betreiben

Jeder Verein hat sein eigenes Zäme: eigene Daten, eigene Logins, eigener Server. Nichts wird
geteilt.

* **Selbst gehostet:** `docker compose up -d` startet die App, den Server und den Worker.
* **Mit einem Hosting-Dienst:** Der Dienst richtet den Verein ein und schickt der ersten
  Administratorin einen Einladungslink.

Installation, Konfiguration und E-Mail-Einrichtung: [HOSTING.md](HOSTING.md).

## Rechtlicher Hintergrund in Kürze

| Thema | Regel | In Zäme |
|---|---|---|
| Wer führt die Bücher | Der Vorstand, nach den Buchführungsregeln des OR (Art. 69a ZGB) | Rolle Kassier/in |
| Umfang | Nicht eintragungspflichtige Vereine: Einnahmen, Ausgaben und Vermögenslage (Art. 957 Abs. 2 OR) | Formulare für Einnahmen und Ausgaben, doppelte Buchhaltung im Hintergrund |
| Grundsätze | Vollständig, wahrheitsgetreu, jede Buchung mit Beleg, nachprüfbar (Art. 957a OR) | Nummerierte Belege, angehängte Quittungen, Storno statt Löschen |
| Aufbewahrung | Bücher und Belege 10 Jahre (Art. 958f OR), unveränderbar nachweisbar (GeBüV) | git-Geschichte, Abschluss-Tags, Integritätsprüfung |
| Revision | Ordentliche Revision nur für grosse Vereine (Art. 69b ZGB), sonst nach Statuten | Rolle Revisor/in mit Lesezugriff, druckbare Jahresrechnung |
| Austritt | 6 Monate auf Jahresende; Statuten dürfen verkürzen (Art. 70 ZGB) | Online-Austritt mit dem Datum |
| Beiträge | Nur wenn die Statuten sie vorsehen (Art. 71 ZGB) | Kategorien mit Beiträgen |
| Generalversammlung | Oberstes Organ; Mehrheit der anwesenden Mitglieder, nur angekündigte Traktanden (Art. 64, 67 ZGB) | Einladungsfrist, Mehr, Protokoll |
| Mitgliederverzeichnis | Eingetragene Vereine bewahren es 5 Jahre nach dem Austritt auf (Art. 61a ZGB) | Löschen erst nach der Aufbewahrungsfrist |
| Lohn | Schriftliche Lohnabrechnung (Art. 323b OR), schriftliche Angaben (Art. 330b OR), Sozialversicherungen | Lohnabrechnung als PDF, als Beleg aufbewahrt |
| Datenschutz | Auskunftsrecht (Art. 25 DSG), Datenminimierung | Datenexport in Selbstbedienung, nur eigene Daten, Anmeldungen von Gästen gelöscht |

Details und Quellen: [RESEARCH.md](RESEARCH.md). Dies ist keine Rechtsberatung; massgebend sind die
Statuten und das geltende Recht.

## Dieses Dokument bearbeiten

Diese Übersicht ist Markdown auf Englisch (`FEATURES.md`), Deutsch (`FEATURES.de.md`) und
Französisch (`FEATURES.fr.md`). Nach dem Bearbeiten HTML und PDF neu erstellen:

```
.venv/bin/python docs/build_docs.py --no-shots   # nur HTML + PDF
.venv/bin/python docs/build_docs.py              # auch die Bildschirmfotos neu (braucht Chromium)
```

Bilder verwenden ihren Markdown-Titel als Bildunterschrift:
`![Alternativtext](screenshots/de/datei.png "Bildunterschrift")`. Die Bildschirmfotos stammen aus
einem frischen Demo-Verein in der Sprache der Übersicht. Die Texte der Oberfläche stehen in
`frontend/src/locale/`, die Meldungen des Servers in `backend/src/zaeme/locale/`.
