---
title: Vereinsverwaltung für Schweizer Vereine
menu: Start
description: Mitglieder, QR-Rechnungen, Buchhaltung und Generalversammlung in einer freien Software. Alle Daten als Dateien in einem git-Repository.
order: 1
---

Zäme nimmt dem Vorstand die Büroarbeit ab, ob Musikgesellschaft, Sportclub, Chor oder gemeinnütziger Verein. Mitglieder melden sich selbst an, die Kassierin bucht in einfachen Formularen, und alles liegt als Klartext in einem git-Repository: nachvollziehbar, sicher aufbewahrt und ohne Abhängigkeit von einem Anbieter.

![Die Übersicht des Vorstands](/docs/screenshots/de/02-dashboard-admin.png)

## Was Zäme kann

* **Mitglieder** mit eigenem Login: Adressen, Kategorien, eigene Felder, Austritt nach Art. 70 ZGB, Datenauszug nach Art. 25 DSG.
* **Buchhaltung** mit doppelter Buchführung (beancount) und KMU-Kontenrahmen. Buchungen werden nie geändert, sondern storniert.
* **QR-Rechnungen**, Mahnungen und der Import von Bankdateien (camt), der Zahlungen den Rechnungen zuordnet.
* **Generalversammlung** mit Einladung, Traktanden, Abstimmungen und Protokoll nach den Mehrheitsregeln des ZGB.
* **Optionale Module**: Spesen, Spenden mit Spendenbestätigung, Haushalte, Budget, Gruppen und Termine, Anlässe mit Anmeldung, Inventar, Dokumente, Löhne, Anmeldung mit OpenID Connect und mehr.
* **Vier Sprachen**: Deutsch, Französisch, Italienisch und Englisch.

Alle Funktionen mit Bildern zeigt der [Funktionsüberblick](/docs/FEATURES.de.html). Wie sich Zäme von anderen Lösungen unterscheidet, steht im [Vergleich](/docs/COMPARISON.de.html).

## Für wen?

* [Für den Vorstand](/board.html): Mitglieder, Logins, Generalversammlung, Gruppen und Datenschutz.
* [Für die Kasse](/treasurer.html): Buchungen, Rechnungen, Bankimport, Spesen und Jahresrechnung.
* [Für Mitglieder](/members.html): das eigene Login, Rechnungen bezahlen, Termine und die eigenen Daten.

Antworten auf weitere Fragen stehen in den [häufigen Fragen](/faq.html).

## Warum git?

Jede Änderung ist ein eigener Commit mit Name und Zeitpunkt. So bleibt die Geschichte des Vereins fälschungssicher und lückenlos (GeBüV, Art. 958f OR). Ein Backup ist ein `git clone`, und der Verein kann seine Daten jederzeit mitnehmen.

## Freie Software

Zäme steht unter der AGPL-3.0-or-later. Du kannst es selbst betreiben oder von einem Hostinganbieter betreiben lassen. Wie das geht, steht unter [Installieren](/install.html).
