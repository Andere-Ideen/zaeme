# Vereinsdaten (Zäme)

Dieses Verzeichnis enthält **alle Daten** des Vereins als einfache Textdateien.
Es ist ein git-Repository: jede Änderung in der Applikation ist ein Commit.

| Pfad | Inhalt |
|------|--------|
| `settings.yaml` | Einstellungen des Vereins |
| `members/` | Mitgliederdaten (eine YAML-Datei pro Mitglied) |
| `access/users.yaml` | Logins (nur Passwort-Hashes) und Rollen |
| `ledger/` | Buchhaltung im [beancount](https://beancount.github.io/)-Format |
| `documents/` | Belege (Quittungen, Rechnungen); unter `documents/association/` Statuten, Reglemente, Protokolle mit allen Fassungen (Modul «Dokumente», optional) |
| `groups/` | Gruppen mit Nachrichten und Terminen (Modul «Gruppen & Termine», optional) |
| `budget/` | Budget pro Geschäftsjahr (Modul «Budget», optional) |
| `expenses/` | Spesenabrechnungen (Modul «Spesen», optional) |
| `assembly/` | Generalversammlungen; Einladung und Protokoll unter `documents/<Jahr>/assembly/` (Modul «Generalversammlung», optional) |
| `employment/` | Anstellungen, Lohnabrechnungen und die Sätze pro Jahr; Lohndaten, nur für Kasse und Revision (Modul «Anstellungen & Löhne», optional) |
| `log/` | Ereignisprotokoll: Mahnungen, E-Mails, Anträge (nur Mitgliedernummern) |

Die Dateien sind YAML und lassen sich von Hand bearbeiten; Kommentare (`# …`) bleiben erhalten, wenn
die App die Datei später speichert. Texte, die wie Zahlen, Daten oder ja/nein aussehen, in
Anführungszeichen setzen (`plz: '0123'`).

* Backup: `git clone <remote>` oder einfach dieses Verzeichnis kopieren.
* Buchhaltung prüfen: `bean-check ledger/main.beancount`
* Buchhaltung ansehen: `fava ledger/main.beancount` (optional)

Achtung: Enthält Personendaten (Datenschutzgesetz DSG). Nur in **privaten**
Repositories speichern und Zugriff auf den Vorstand beschränken.
Aufbewahrungspflicht für Bücher und Belege: 10 Jahre (Art. 958f OR).
