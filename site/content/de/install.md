---
title: Installieren
menu: Installieren
description: Zäme mit Docker Compose selbst betreiben oder von einem Hostinganbieter betreiben lassen.
order: 2
---

Zäme läuft auf jedem Server mit Docker, auch auf einem kleinen virtuellen Server. Eine Instanz gehört genau einem Verein.

## Mit Docker Compose

```bash
git clone https://gitlab.com/andere-ideen/zaeme.git && cd zaeme
cp .env.example .env          # Adresse und erstes Admin-Login eintragen
docker compose up -d --build  # Zäme auf http://localhost:8080
docker compose logs backend   # zeigt den Einladungslink für das erste Admin-Login
```

Danach richtest du unter *Verwaltung → Einstellungen* den Verein ein und schaltest unter *Verwaltung → Module* die Funktionen ein, die ihr braucht.

## Backup

Die Daten des Vereins sind ein git-Repository. Unter *Verwaltung → Daten & Backup* lädst du ein `git bundle` herunter oder verbindest ein entferntes Repository, auf das Zäme jede Änderung überträgt.

## Ausprobieren

`zaeme demo` legt einen Demo-Verein mit Beispieldaten an. Die Logins sind `anna`, `beat`, `carla`, `dario` und `erika` mit dem Passwort `demo-passwort-1`.

## Mehr dazu

* [README mit allen Befehlen](https://gitlab.com/andere-ideen/zaeme/-/blob/main/README.md)
* [Betrieb für viele Vereine (Hosting)](https://gitlab.com/andere-ideen/zaeme/-/blob/main/docs/HOSTING.md)
* [Architektur](https://gitlab.com/andere-ideen/zaeme/-/blob/main/docs/ARCHITECTURE.md)
