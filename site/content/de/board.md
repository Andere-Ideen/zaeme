---
title: Für den Vorstand
menu: Für den Vorstand
description: Was Zäme dem Vereinsvorstand abnimmt, von der Mitgliederliste über die Generalversammlung bis zum Datenschutz.
order: 20
hidden: true
---

Präsidentin, Aktuar, Administratorin: Zäme hilft euch, den Verein zu führen, ohne Listen in Excel und Ordner im Keller. Jede Änderung wird mit Name und Zeitpunkt gespeichert, so weiss der Vorstand auch nach Jahren, wer was gemacht hat.

## Die Übersicht

Nach dem Anmelden zeigt die **Übersicht**, was gerade wichtig ist: aktuelle Mitglieder, neue Beitrittsgesuche, erklärte Austritte mit ihrem Datum und die Mitglieder pro Kategorie. Mit den Modulen kommen die nächste Generalversammlung, die neuesten Dokumente und das ausgeliehene Inventar dazu.

## Mitglieder und Anträge

Unter **Mitglieder** sucht und filtert ihr die Mitgliederliste und ladet sie als CSV für Excel herunter. Der Vorstand erfasst und bearbeitet Mitglieder, ihre Kategorie, ihren Status und eigene Zusatzfelder wie das Instrument. Jeder Eintrag zeigt die letzten Änderungen mit Person und Zeitpunkt.

Mit dem optionalen Modul **Online-Anmeldung** bewirbt man sich über ein öffentliches Formular. Der Vorstand nimmt den Antrag an oder lehnt ihn ab. Bei einer Ablehnung werden die Angaben der Person gelöscht.

## Rollen und Logins: wer sieht was

Jedes Login gehört zu einem Mitglied. Zusätzliche Rollen geben mehr Rechte: Vorstand, Kassier/in, Revisor/in und Administrator/in. Ein einfaches Mitglied sieht und ändert nur seine eigenen Daten. Unter **Verwaltung → Logins** vergibt eine Administratorin die Rollen per Kontrollkästchen. Ein deaktiviertes Login ist sofort gesperrt, und die letzte aktive Administratorin lässt sich nicht entfernen. Wer möchte, schaltet die Zwei-Faktor-Anmeldung ein.

## Generalversammlung

Mit dem optionalen Modul **Generalversammlung** bereitet ihr die GV unter **Verein → GV** vor:

* Traktanden erfassen, auf Wunsch mit den üblichen Traktanden einer ordentlichen GV.
* Einladen per E-Mail oder Brief. Zäme prüft die Einladungsfrist aus den Einstellungen.
* Anmeldungen sehen, eine Präsenzliste zum Unterschreiben drucken, die Präsenz erfassen.
* Abstimmungen und Wahlen eintragen. Zäme zeigt das Ergebnis nach dem gewählten Mehr und lässt Beschlüsse nur über angekündigte Traktanden zu (Art. 67 ZGB).
* Das Protokoll aus einem Entwurf mit Präsenz und Beschlüssen schreiben und genehmigen.

![Die Generalversammlung](/docs/screenshots/de/35-assembly.png)

## Gruppen, Termine und Anlässe

Mit dem optionalen Modul **Gruppen & Termine** haben Arbeitsgruppen, Kommissionen oder der Chor ihren eigenen Bereich mit Nachrichten, Terminen, Terminumfragen und Präsenzlisten. Jedes Mitglied kann seine Termine in der Kalender-App abonnieren. Mit dem Modul **Anlässe** schreibt ihr Konzerte, Kurse oder Feste aus, mit Plätzen, Warteliste und Anmeldung auch für Gäste ohne Login.

## Dokumente und Statuten

Das optionale Modul **Dokumente** hält Statuten, Reglemente, Protokolle und Jahresberichte mit allen Fassungen an einem Ort, nur für den Vorstand oder für alle Mitglieder. Alte Dokumente werden archiviert statt gelöscht. Die gültigen Statuten lassen sich auch von der Website des Vereins aus verlinken.

## Rundschreiben per E-Mail

Mit dem optionalen Modul **E-Mail** schreibt ihr unter **Mitglieder → E-Mail an diese Auswahl** an Mitglieder nach Status, Kategorie oder Gruppe. Vor dem Versand zeigt Zäme, wer keine E-Mail-Adresse hat und einen Brief braucht. Mitglieder können Rundschreiben selbst abbestellen.

## Module nach Bedarf

Mitglieder und Buchhaltung sind immer dabei. Alles andere schaltet eine Administratorin unter **Verwaltung → Module** ein, wenn ihr es braucht. Ausschalten löscht keine Daten: Sie sind wieder da, sobald das Modul wieder eingeschaltet ist.

## Daten und Backup

Alle Daten liegen als Textdateien in einem git-Repository. Unter **Verwaltung → Daten & Backup** ladet ihr ein Komplett-Backup als eine Datei herunter, prüft die Integrität oder tragt ein privates git-Remote ein, auf das Zäme auf Wunsch jede Änderung automatisch überträgt.

## Datenschutz

* Mitglieder sehen nur ihre eigenen Daten. Diese Prüfung macht der Server, nicht nur die Oberfläche.
* Jedes Mitglied exportiert unter **Meine Daten** alles, was über es gespeichert ist (Art. 25 DSG), auch aus ausgeschalteten Modulen. Das gilt auch für die internen Notizen des Vorstands: Schreibt dort nur, was ihr dem Mitglied zeigen könntet.
* Daten ehemaliger Mitglieder lassen sich erst nach der Aufbewahrungsfrist löschen, standardmässig 5 Jahre nach dem Austritt (Art. 61a ZGB). Buchungen und Belege bleiben 10 Jahre (Art. 958f OR).
* Die Anmeldungen von Gästen an Anlässen werden einige Tage nach dem Anlass automatisch gelöscht (einstellbar, Standard 30 Tage).

## Weiter

* [Für die Kasse](/treasurer.html)
* [Für Mitglieder](/members.html)
* [Alle Funktionen im Funktionsüberblick](/docs/FEATURES.de.html), zum Beispiel [Rollen und Berechtigungen](/docs/FEATURES.de.html#rollen-und-berechtigungen) und [Generalversammlung](/docs/FEATURES.de.html#generalversammlung)
