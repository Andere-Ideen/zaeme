---
title: Häufige Fragen
menu: FAQ
description: Antworten auf häufige Fragen zu Zäme, zu Kosten, Daten, Datenschutz, Buchhaltung und Betrieb.
order: 3
hidden: false
---

## Allgemein

### Für wen ist Zäme?

Für Schweizer Vereine, ob Musikgesellschaft, Sportclub, Chor oder gemeinnütziger Verein. Zäme ist für Vorstände und Kassier/innen gemacht, die das ehrenamtlich tun und keine Buchhalter oder Informatikerinnen sind.

### Was kostet Zäme?

Zäme ist freie Software unter der AGPL-3.0-or-later und kostet nichts. Ihr bezahlt nur euren Server oder einen Hosting-Dienst, der Zäme für euch betreibt.

### Welche Sprachen gibt es?

Deutsch, Französisch, Italienisch und Englisch. Jede Person wählt die Sprache in der Menüleiste, und Rechnungen, Mahnungen und E-Mails kommen in der Sprache, die das Mitglied für Briefe und E-Mails gewählt hat, sonst in der des Vereins.

### Funktioniert Zäme auf dem Handy?

Ja. Die Oberfläche passt sich dem Bildschirm an, das Menü liegt hinter der ☰-Schaltfläche.

![Zäme auf dem Handy](/docs/screenshots/de/18-mobile.png)

### Wie weit ist Zäme?

Zäme ist jung und wird aktiv weiterentwickelt. Was heute schon geht, zeigt der [Funktionsüberblick](/docs/FEATURES.de.html).

### Gibt es Support?

Zäme ist freie Software. Den Quellcode, Fragen und Fehlerberichte findest du im [GitLab-Projekt](https://gitlab.com/andere-ideen/zaeme). Betreibt ein Hosting-Dienst euer Zäme, ist er eure erste Anlaufstelle.

## Daten & Sicherheit

### Wo liegen unsere Daten?

In einem einzigen Verzeichnis mit Textdateien auf eurem Server oder dem des Hosting-Diensts. Das Verzeichnis ist zugleich ein git-Repository: jede Änderung ist ein Commit mit Person und Zeitpunkt.

### Was ist git, und muss ich das verstehen?

git ist ein Programm, das jede Fassung von Dateien aufbewahrt. Ihr müsst es nicht verstehen: Zäme schreibt jede Änderung selbst. Nur wer den Server betreibt, hat damit zu tun.

### Wie funktioniert das Backup?

Unter *Verwaltung → Daten & Backup* lädt die Kassierin oder eine Administratorin mit einem Klick eine einzige Datei mit der ganzen Geschichte herunter. Dort kann eine Administratorin auch ein privates git-Remote eintragen, auf das Zäme jede Änderung überträgt. Mehr dazu unter [Daten, Backup und Teilen](/docs/FEATURES.de.html#daten-backup-und-teilen).

### Können wir unsere Daten mitnehmen?

Ja, jederzeit. Die Bücher sind im offenen beancount-Format, Mitglieder und Einstellungen sind einfache YAML-Dateien. Ihr seid an keinen Anbieter gebunden.

### Wer sieht die Daten der Mitglieder?

Ein einfaches Mitglied sieht und ändert nur die eigenen Daten. Vorstand, Kassier/in, Revisor/in und Administrator/in sehen, was ihre Rolle braucht: die Revisorin etwa alle Bücher, aber nicht die Mitgliederliste. Die Rechte prüft der Server bei jeder Anfrage, nicht nur die Oberfläche.

### Wie hält Zäme den Datenschutz (DSG) ein?

Jedes Mitglied lädt unter *Meine Daten* alles herunter, was über die Person gespeichert ist (Art. 25 DSG). Passwörter sind nur gehasht gespeichert, das Ereignisprotokoll enthält nur Mitgliedernummern, und mit dem Modul Anlässe werden die Anmeldungen von Gästen einige Tage nach dem Anlass automatisch gelöscht. Eine Zwei-Faktor-Anmeldung gibt es auf Wunsch.

## Buchhaltung

### Brauchen wir eine Buchhalterin?

Nein. Die Kassierin erfasst Einnahmen und Ausgaben in einfachen Formularen, Zäme bucht im Hintergrund doppelt. Die Jahresrechnung lässt sich drucken, und die Revisorin bekommt Lesezugriff auf alle Bücher.

### Erfüllt Zäme die Schweizer Buchführungsregeln?

Zäme ist danach gebaut: jede Buchung mit nummeriertem Beleg (Art. 957a OR), Storno statt Löschen, Aufbewahrung über 10 Jahre (Art. 958f OR) und eine unveränderbare Geschichte in git (GeBüV). Details stehen im [rechtlichen Hintergrund](/docs/FEATURES.de.html#rechtlicher-hintergrund-in-kurze). Das ist keine Rechtsberatung.

### Können Mitglieder mit TWINT bezahlen?

Ja, mit dem Modul TWINT. Den QR-Code oder Zahlungslink erstellt der Verein kostenlos im TWINT-Portal oder mit dem TWINT-Angebot für Vereine, am besten einen pro Gruppe, Anlass oder Zweck. TWINT verlangt pro Zahlung eine Gebühr. Zäme zeigt den Code auf der Seite der Gruppe oder des Anlasses und als Plakat. Die Kasse bucht die Auszahlungen von TWINT pro Code mit Gebühr und Projekt. Selbst erzeugen kann Zäme keine TWINT-Codes.

## Betrieb

### Können wir unsere Mitgliederliste aus Excel übernehmen?

Ja. Speichert die Liste als *CSV UTF-8* mit den Spalten des CSV-Exports. Wer den Server betreibt, liest sie mit dem Befehl `zaeme import-members` ein. In der Web-App gibt es keinen Import. Siehe [Mitglieder verwalten](/docs/FEATURES.de.html#mitglieder-verwalten).

### Müssen wir E-Mail einrichten?

Nein, E-Mail ist ein optionales Modul und braucht einen Mailserver (SMTP). Ohne E-Mail funktioniert alles per Druck: QR-Rechnungen und Mahnungen als PDF-Briefe.

### Können wir Funktionen ausschalten?

Ja. Mitglieder und Buchhaltung sind immer dabei, alles andere sind optionale Module unter *Verwaltung → Module*. Ausschalten löscht nichts: die Daten sind wieder da, sobald das Modul eingeschaltet wird. Siehe [Module](/docs/FEATURES.de.html#module).

### Können mehrere Vereine ein Zäme teilen?

Nein. Jeder Verein hat sein eigenes Zäme mit eigenen Daten und Logins. Ein Hosting-Dienst kann aber viele Vereine nebeneinander betreiben. Wie ihr Zäme selbst betreibt, steht unter [Installieren](/install.html).
