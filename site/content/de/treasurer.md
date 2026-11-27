---
title: Für die Kasse
menu: Für die Kasse
description: Was Zäme der Kassierin, dem Kassier und der Revision bietet, von der einfachen Buchung bis zum Jahresabschluss.
order: 21
hidden: true
---

Du führst die Kasse des Vereins, oder du prüfst sie als Revisorin oder Revisor. Zäme hält den Alltag einfach und die Bücher trotzdem sauber und nachprüfbar.

![Eine Ausgabe erfassen](/docs/screenshots/de/08-book-expense.png)

## Buchen in einfachen Formularen

Im Alltag erfasst du nur eine **Einnahme** oder eine **Ausgabe**: Datum, Betrag, Text, das Geldkonto und die Art. Dahinter steht eine echte doppelte Buchhaltung im offenen Format beancount, mit einem Kontenplan nach dem Schweizer **Kontenrahmen KMU**. Bilanz und Erfolgsrechnung ergeben sich von selbst. Für Eröffnungsbilanz oder Übertrag gibt es die **Umbuchung** mit Soll und Haben.

* Jede Buchung bekommt eine fortlaufende Belegnummer. Ein PDF oder ein Handyfoto der Quittung hängst du direkt an.
* Buchungen werden **nie geändert oder gelöscht**. Einen Fehler korrigierst du mit **Stornieren** und einem Grund, dann buchst du richtig neu (Art. 957a OR).
* Mit **Projekten** (Kostenstellen) siehst du Ertrag, Aufwand und Ergebnis etwa für das Sommerfest oder die Jugendabteilung.

Mehr dazu im Funktionsüberblick unter [Buchhaltung](/docs/FEATURES.de.html#buchhaltung).

## Beiträge, QR-Rechnungen und Mahnungen

Mit dem Modul **Mitgliederbeiträge** verrechnest du die Jahresbeiträge mit einem Klick: Periode, Datum und Kategorien wählen, Zäme erstellt jede Rechnung mit Schweizer **QR-Zahlteil**. Ein zweiter Durchgang überspringt, wer schon verrechnet ist. Offene Rechnungen druckst du als ein PDF fürs Fenstercouvert, oder du schickst sie mit dem Modul E-Mail. Der Status jeder Rechnung ergibt sich aus den Buchungen.

Das optionale Modul **Mahnwesen** zeigt die überfälligen Rechnungen mit der nächsten Stufe. Stufen, Fristen und Gebühren stellst du selbst ein. Siehe [Rechnungen und QR-Rechnung](/docs/FEATURES.de.html#rechnungen-und-qr-rechnung).

## Bankimport

Mit dem optionalen Modul **Bankimport** lädst du den Kontoauszug (camt.053) oder die Gutschriftsanzeige (camt.054) aus dem E-Banking hoch. Zäme ordnet Zahlungen den Rechnungen zu, an der Referenz, der Rechnungsnummer oder an Betrag und Name. Du prüfst jede Zeile, bevor gebucht wird, und jede Bankzeile wird nur einmal gebucht. Siehe [Bankimport](/docs/FEATURES.de.html#bankimport).

## Spesen, Spenden und Budget

* **TWINT** (optionales Modul): Die Codes aus dem TWINT-Portal, einen pro Gruppe, Anlass oder Zweck, erscheinen auf der Seite der Gruppe oder des Anlasses und als Plakat. Die wöchentliche Auszahlung trägst du pro Code mit Gebühr ein, und Zäme bucht Ertrag, Gebühr und Projekt richtig.
* **Spesen** (optionales Modul): Mitglieder reichen Spesen mit Quittung ein, und Mitglieder wie externe Personen (Status *Extern*, mit eigenem Login) rechnen auch Arbeit ab: Stunden × Ansatz oder ein Betrag. Zäme weist dich darauf hin, wenn die Person nicht selbständig erwerbend ist, denn dann ist es Lohn (AHV). Du genehmigst sie und lädst eine **pain.001**-Zahlungsdatei für das E-Banking herunter. Die Zahlungen gibst du dort frei; Zäme zahlt selbst nichts.
* **Spenden** (optionales Modul): Spenden pro Spender/in und jährliche **Spendenbestätigungen** als PDF, nummeriert und einmal archiviert.
* **Budget** (optionales Modul): ein Budget pro Geschäftsjahr, mit *Budget* und *Abweichung* in der Jahresrechnung.

## Löhne

Bezahlt der Verein einige Personen, etwa die Dirigentin oder einen Trainer, hilft das optionale Modul **Anstellungen & Löhne**: Lohnabrechnungen mit AHV/IV/EO und ALV, die Regeln für geringfügige Löhne, Auszahlung per pain.001 und die Angaben für Lohnmeldung und Lohnausweis. Es ist für wenige Angestellte gedacht. Was es nicht kann, steht unter [Anstellungen und Löhne](/docs/FEATURES.de.html#anstellungen-und-lohne). Für mehr Angestellte ist ein Lohnprogramm oder eine Treuhand die bessere Wahl.

## Jahresrechnung und Jahresabschluss

Die **Jahresrechnung** zeigt Erfolgsrechnung und Bilanz mit Vorjahr und Unterschriftslinien für Kasse und Revision, bereit zum Drucken. Der **Jahresabschluss** prüft zuerst die Bücher und die git-Daten. Danach ist das Jahr gesperrt, und ein git-Tag hält den Stand fest. Siehe [Jahresrechnung und Jahresabschluss](/docs/FEATURES.de.html#jahresrechnung-und-jahresabschluss).

## Für die Revision

Die Rolle **Revisor/in** liest alle Bücher und Berichte, kann aber nichts ändern und sieht die Mitgliederliste nicht. Die Namen auf Buchungen, Spesen und Spenden bleiben sichtbar, weil die Revision sie braucht.

* Jede Änderung ist ein git-Commit mit Person und Zeitpunkt. So bleibt nachvollziehbar, wer wann was gebucht hat.
* Bücher und Belege werden zehn Jahre aufbewahrt (Art. 958f OR). Die git-Geschichte und die Abschluss-Tags machen spätere Änderungen nachweisbar (GeBüV).

## Weiter

* [Für den Vorstand](/board.html)
* [Für Mitglieder](/members.html)
