# Zäme – Funktionsübersicht

Moderne Open-Source-Vereinsverwaltung für Schweizer Vereine: Mitglieder, Selbstbedienung, doppelte Buchhaltung, Schweizer QR-Rechnungen, Generalversammlungen, Spesen, Spenden und Jahresrechnung – alles als einfache Textdateien in einem privaten git-Repository.

**AGPL-3.0** `DE · FR · IT · EN` `Beancount + git` `19 optionale Module` `Docker-ready`
{: .badges }

[English](FEATURES.md) · **Deutsch** · [Français](FEATURES.fr.md) · [Software-Vergleich](COMPARISON.de.md)
{: .lang }

[TOC]

## Überblick

Zäme nimmt ehrenamtlichen Vorständen und Kassier/innen die Routinearbeit ab – einfache Formulare an der Oberfläche, offene Standards und Schweizer Vereinsrecht im Hintergrund.

* **Für Ehrenamtliche gemacht, für die Revision gebaut** — Im Alltag einfache Einnahmen- und Ausgaben-Formulare, darunter echte doppelte Buchhaltung ([beancount](https://beancount.github.io/)) mit nummerierten Belegen, angehängten Quittungen und Storno statt Löschen.
* **Schweizer Recht eingebaut** — Gesetzliche Austrittsfrist (Art. 70 ZGB), 5-jährige Aufbewahrung ehemaliger Mitglieder (Art. 61a ZGB), Einladungsfrist und Mehrheiten der GV (Art. 64–68 ZGB), Selbstbedienungs-Datenexport (Art. 25 DSG) und unveränderbare git-Historie (GeBüV).
* **Das Ketten-Z als Logo (*Kette*)** — Das Logo ist ein **Z aus einer Kette** von vier verbundenen Punkten: Jede Änderung in Zäme ist ein git-Commit, der an den vorherigen anschliesst, und aus der Kette wird nie etwas herausgenommen.
* **Modular und ohne Anbieterbindung** — Mitglieder und Buchhaltung sind immer aktiv; neunzehn optionale Module (und eigene Erweiterungen) schaltest du bei Bedarf ein (siehe [Module](#module)). Selbst gehostet mit Docker, Komplett-Backup mit einem Klick.
{: .highlights }

Auf einen Blick deckt Zäme die laufende Administration eines Schweizer Vereins ab:

| Bereich | Was Zäme bietet |
|---|---|
| **Mitglieder** | Mitgliederverzeichnis mit Kategorien, Status, Ein- und Austrittsdatum, Zusatzfeldern, CSV-Export, Löschen nach Ablauf der Aufbewahrungsfrist |
| **Selbstbedienung** | Jedes Mitglied kann ein Login bekommen, hält seine Adresse selbst aktuell, sieht seine Rechnungen, exportiert seine Daten und kann den Austritt online erklären |
| **Berechtigungen** | Rollen für Vorstand, Kassier/in, Revisor/in und Administrator/in. Ein einfaches Mitglieder-Login sieht und ändert **nur die eigenen Daten**. Zwei-Faktor-Anmeldung auf Wunsch |
| **Anmeldung mit OpenID Connect** | Anmelden auf Wunsch mit dem Konto eines Anmeldediensts (Keycloak, Authentik, Nextcloud, Microsoft, Google oder der Hosting-Dienst), verknüpft mit dem Zäme-Login; Rollen und Zwei-Faktor-Anmeldung bleiben in Zäme |
| **Buchhaltung** | Einfache Erfassung von Einnahmen und Ausgaben, darunter echte doppelte Buchhaltung ([beancount](https://beancount.github.io/)), Belege direkt an der Buchung, Storno statt Löschen |
| **Rechnungen** | Mitgliederbeiträge mit einem Klick, Zahlteil als Schweizer **QR-Rechnung**, PDF-Briefe, Zahlungsüberwachung, Mahnungen mit Gebühren |
| **Bankimport** | camt-Dateien aus jedem Schweizer E-Banking: Zahlungen werden ihren Rechnungen zugeordnet, Auszahlungen ihren Spesen und Lohnabrechnungen, der Rest auf das gewählte Konto gebucht |
| **E-Mail** | Rechnungen, Mahnungen, Login-Einladungen, Gruppennachrichten, Einladungen zur GV und Bestätigungen von Anlässen per E-Mail, dazu Rundschreiben an eine gefilterte Mitgliederliste (auf Wunsch, braucht einen Mailserver) |
| **Online-Anmeldung** | Ein öffentliches Formular unter `/apply`; der Vorstand nimmt jedes Gesuch an oder lehnt es ab |
| **Gruppen** | Arbeitsgruppen mit Leitung, Nachrichten (gespeichert und per E-Mail), Termine mit Zu- und Absagen, Terminumfragen, Präsenzlisten und ein persönliches Kalender-Abo |
| **Generalversammlung** | Traktanden, Einladung per Brief oder E-Mail innert Frist, Anmeldungen, Präsenz, Abstimmungen und Wahlen, Protokoll in git |
| **Jahresrechnung** | Erfolgsrechnung und Bilanz mit Vorjahreszahlen, druckfertig für Revision und Vereinsversammlung. Der Jahresabschluss sperrt die Periode |
| **Projekte** | Kostenstellen (ein Anlass, eine Sektion, ein Fonds), beim Buchen gewählt; Ertrag, Aufwand und Ergebnis pro Projekt in der Jahresrechnung und als CSV |
| **Budget** | Budget pro Geschäftsjahr und Konto, auf Wunsch vom Vorjahr übernommen; Budget und Abweichung in der Jahresrechnung |
| **Spesen** | Mitglieder und externe Personen reichen Spesen mit einem Foto der Quittung und Abrechnungen für Arbeit ein; Kassier/in genehmigt, bucht und zahlt sie mit einer pain.001-Datei fürs E-Banking aus |
| **Haushalte** | Mitglieder, die zusammenleben (eine Familie, ein Paar), erhalten eine gemeinsame Beitragsrechnung an eine Kontaktperson; eine Familienkategorie zählt einmal pro Haushalt |
| **Spenden** | Spenden pro Spender/in (Mitglieder und externe Spender/innen), das Jahr auf einen Blick, jährliche Spendenbestätigung als PDF für steuerbefreite Vereine, alle Bestätigungen in einem Druckauftrag |
| **TWINT** | TWINT-Codes aus dem TWINT-Portal pro Gruppe, Anlass oder Zweck: QR-Code auf der Seite und als Plakat, Auszahlungen pro Code mit Gebühr und Projekt gebucht |
| **Anstellungen & Löhne** | Für Vereine, die einige Personen bezahlen (Dirigentin, Trainer, Reinigung): Anstellungen, Stunden und Einsätze, Lohnabrechnungen mit AHV/IV/EO, ALV, Unfallversicherung und den Regeln für geringfügige Löhne, Buchung, Auszahlung mit einer pain.001-Datei, die AHV-Lohnmeldung und die Angaben für den Lohnausweis |
| **Inventar** | Instrumente, Kostüme und Material mit Seriennummer, Wert und Standort; wer was seit wann ausgeliehen hat, mit der Geschichte früherer Ausleihen |
| **Dokumente** | Statuten, Reglemente, Protokolle und Jahresberichte mit allen Fassungen, nur für den Vorstand oder für alle Mitglieder; die Einstellungen können auf die gültigen Statuten verlinken |
| **Adressbücher** | Ein Adressbuch pro Gruppe zum Herunterladen (vCard) für Telefon und Mailprogramm, oder auf einem CalDAV/CardDAV-Server zusammen mit den Kalendern der Gruppen; jedes Mitglied bestimmt, wer ausser dem Vorstand seine Kontaktdaten sieht |
| **Anlässe** | Öffentliche Anlässe (Konzert, Kurs, Sommerfest) mit Anmeldung auch für Nichtmitglieder, begrenzten Plätzen und Warteliste, die Liste als CSV; die Daten der Gäste werden nach dem Anlass gelöscht |
| **API-Tokens** | Zugriff nur zum Lesen für andere Programme (Tabelle, Skript, Website), beschränkt auf gewählte Berechtigungen und ein Ablaufdatum, jederzeit widerrufbar |
| **Daten & Backup** | Jede Änderung ist ein git-Commit mit Autor und Zeitstempel. Sicherung per `git clone` oder Download einer einzigen Datei. Teilen über ein beliebiges privates git-Remote. Ein Hintergrunddienst (Worker) versendet, archiviert und räumt auf |
| **Betrieb** | Eine Instanz pro Verein: selbst gehostet mit Docker oder betrieben von einem Hosting-Dienst |

Die Oberfläche spricht **Deutsch, Französisch, Italienisch und Englisch**. Jede Person wählt ihre
Sprache mit dem Umschalter in der Menüleiste (DE · FR · IT · EN), der Browser merkt sich die Wahl.
Die italienischen Texte sind noch nicht von einer Muttersprachlerin oder einem Muttersprachler
geprüft. Ohne Wahl richtet sich Zäme nach der Sprache des Browsers, sonst nach der Standardsprache
des Vereins. Die Bildschirmfotos stammen aus dem eingebauten Demo-Verein (`zaeme demo`). Alle Namen
sind erfunden.

> **Selbst ausprobieren:** `zaeme demo ~/zaeme-demo && zaeme serve ~/zaeme-demo` startet den
> Server des Demo-Vereins; `npm run dev` im Ordner `frontend/` stellt dann die App unter
> http://localhost:5173 bereit. Anmelden mit `anna` (Administratorin und Vorstand), `beat`
> (Kassier), `carla` (Revisorin), `dario` oder `erika` (Mitglieder; sie bilden einen Haushalt,
> dessen Beitragsrechnung an dario geht), Passwort `demo-passwort-1`.

## Anmelden

![Anmeldeseite](screenshots/de/01-login.png "Anmeldeseite. Mitglieder melden sich mit Benutzername oder E-Mail-Adresse an.")

* Mitglieder melden sich mit **Benutzername oder E-Mail-Adresse** an.
* Eine Selbstregistrierung gibt es nicht. Eine **Administratorin** erstellt das Login auf der Seite
  des Mitglieds, in der Karte **Login**: ein Benutzername (aus dem Namen vorgeschlagen; 2–40
  Zeichen, nur a–z, 0–9, Punkt, Bindestrich und Unterstrich) und allfällige **zusätzliche Rollen**.
  Ist E-Mail eingerichtet und eine Adresse erfasst, kreuzt sie *Einladung per E-Mail senden* an;
  sonst zeigt die Seite den **persönlichen Einladungslink** ein einziges Mal, zum Weitergeben von
  Hand. Der Link ist 14 Tage gültig und nur einmal verwendbar. Bis das Mitglied ein Passwort gewählt
  hat, ist das Login als *Einladung offen* markiert. Für ein bestehendes Login bietet dieselbe Karte
  *Neuen Einladungs-/Rücksetzlink erstellen* (per E-Mail oder angezeigt) und *Rollen bearbeiten*.
* Ein Passwort braucht **mindestens 10 Zeichen** und darf nicht nur aus Kleinbuchstaben bestehen:
  eine Ziffer oder ein Grossbuchstabe dazu.
* **Passwort vergessen?** auf der Anmeldeseite schickt einen einmaligen Link per E-Mail, zwei
  Stunden gültig. Die Seite verrät nicht, ob es ein Login gibt: die Antwort und die Schritte
  dahinter sind für ein bekanntes und ein unbekanntes Login dieselben (der Link kommt wenige
  Sekunden später). Höchstens fünf Anfragen pro Stunde werden verschickt; weitere bekommen dieselbe
  Antwort, aber es geht nichts hinaus. Ein selbst angeforderter Link hebt eine Einladung des
  Vorstands nicht auf; sobald mit einem der beiden ein Passwort gesetzt ist, gelten beide nicht
  mehr. Ohne E-Mail bittet die Seite, sich an den Vorstand zu wenden; eine Administratorin erstellt
  dann einen neuen Rücksetzlink. Die Anmeldeseite zeigt *Passwort vergessen?* nur, wo der Link auch
  verschickt werden kann (E-Mail an und eine öffentliche Adresse).
* Links in E-Mails (Rücksetzlink, Einladungen, Rundschreiben, Gruppennachrichten, Spesen) nehmen
  immer die öffentliche Adresse der Instanz `ZAEME_BASE_URL`, nie die Adresse, die eine Anfrage
  nennt; ohne sie nur auf dem Server selbst (`localhost`), sonst wird die Anfrage mit einem Hinweis
  darauf abgelehnt.
* **Zwei-Faktor-Anmeldung** (angeboten, nie Pflicht): Unter *Passwort ändern* kann jede Person
  zusätzlich einen Code aus einer Authenticator-App verlangen (Aegis, FreeOTP, Google oder
  Microsoft Authenticator …). Die Einrichtung zeigt einen QR-Code und acht einmalige
  **Ersatzcodes**, und zwar **nur ein einziges Mal**: ausdrucken oder speichern. Danach zeigt die
  Seite, wie viele noch übrig sind; für neue die Zwei-Faktor-Anmeldung aus- und wieder einschalten.
  Ausschalten verlangt dein Passwort und einen aktuellen Code (oder einen Ersatzcode). Solange sie eingeschaltet ist, fragt das Speichern heikler
  Einstellungen zusätzlich nach dem aktuellen Code (zum Beispiel *Anmeldung mit OpenID Connect*
  oder *Kalender und Adressbücher*). Die Schlüssel bleiben auf dem Server, nie in git oder im
  Backup: nach dem Wiederherstellen auf einem anderen Server melden sich alle nur mit dem Passwort
  an und richten die App neu ein. Ein- und Ausschalten steht im Ereignisprotokoll. Wer Handy und
  Ersatzcodes verliert, lässt sich von einer Administratorin unter **Verwaltung → Logins** zurücksetzen
  (Seite *Logins & Rollen*, *2FA zurücksetzen*); die eigene nicht, die geht nur wie oben aus.
* Nach mehreren Fehlversuchen ist die Anmeldung für 15 Minuten gesperrt.
* Eine Anmeldung gilt etwa **8 Stunden**; danach zeigt Zäme wieder die Anmeldeseite (der Betreiber
  kann das mit `ZAEME_SESSION_MAX_AGE` ändern, in Sekunden).
* Wer das Passwort ändert, auch mit einem Einladungs- oder Rücksetzlink, beendet alle anderen
  offenen Sitzungen dieses Logins; ein noch offener Einladungs- oder Rücksetzlink gilt nicht mehr,
  und die API-Tokens des Logins enden.

### Anmeldung mit OpenID Connect

Mit dem Modul **Anmeldung mit OpenID Connect** (aus, bis jemand es einschaltet) melden sich
Mitglieder mit dem Konto eines Anmeldediensts an, der OpenID Connect spricht: Keycloak, Authentik,
Zitadel, Nextcloud, Microsoft Entra, Google oder das Konto beim Hosting-Dienst, der die Instanz
betreibt. Zäme ist dabei ein gewöhnlicher, allgemeiner Client; nichts ist auf ein Produkt
zugeschnitten.

![Anmeldung mit OpenID Connect](screenshots/de/49-oidc.png "«Anmeldung mit OpenID Connect»: Adresse des Anmeldedienstes, Client-ID und Secret, rechts die Adressen, die du beim Dienst einträgst.")

* Die Anmeldeseite zeigt **Anmelden mit <Name>** (die Beschriftung der Schaltfläche aus der
  Einstellungsseite, sonst der Name des Diensts). Zäme legt dabei nie ein Login an: ein Login wird
  mit einem Konto beim Dienst *verknüpft*. Ein Mitglied verknüpft es einmal unter **Meine Daten →
  Anmeldung mit …** (zuerst das eigene Passwort und, falls eingeschaltet, der Code aus der App,
  dann die Anmeldeseite des Diensts) und kann die Verknüpfung dort wieder lösen. Ein Hosting-Dienst
  verknüpft die Logins seiner Instanzen selbst.
* Rollen, Berechtigungen und die Mitgliederdaten bleiben in Zäme. Mit Zwei-Faktor-Anmeldung fragt
  Zäme nach dem Dienst trotzdem nach dem Code. Ein inaktives Login oder ein ausgetretenes Mitglied
  kommt auch so nicht hinein; ein unbekanntes Konto bekommt eine neutrale Antwort.
* Auf Wunsch (**über die E-Mail-Adresse verknüpfen**, aus) verknüpft die erste Anmeldung das Login
  selbst, aber nur wenn der Dienst die E-Mail-Adresse als bestätigt meldet und genau ein aktives
  Login sie hat.
* Auf Wunsch **keine Passwort-Anmeldung für verknüpfte Logins**: sie melden sich dann nur noch über
  den Dienst an, und das Passwortfeld ist auf der Anmeldeseite eingeklappt. Logins ohne Verknüpfung
  behalten ihr Passwort, damit sich niemand aussperrt.
* Wer sich in Zäme abmeldet, wird auch beim Dienst abgemeldet, wenn er das anbietet (RP-initiated
  logout); ein Dienst mit Back-Channel-Logout beendet die Sitzung in Zäme, wenn sich jemand dort
  abmeldet.
* Eingerichtet von einer Administratorin unter **Verwaltung → Anmeldung mit OpenID Connect** (Speichern
  braucht das eigene Passwort und den zweiten Faktor), vom Betreiber in der Konfiguration der
  Instanz (`ZAEME_OIDC__ISSUER`, `__CLIENT_ID`, `__CLIENT_SECRET` …) oder von einem Hosting-Dienst
  über `PUT /api/instance/oidc` ([HOSTING.md](HOSTING.md)); die beiden letzten sind nur zu sehen, und
  das Modul lässt sich dann auf der Seite *Module* nicht ausschalten.
* Die Seite fragt nach der Adresse des Diensts (**Issuer**), der **Client-ID** und dem
  **Client-Secret**; für einen **öffentlichen Client** das Secret leer lassen (nur PKCE,
  Client-Anmeldung *keine*). Dazu kommen die **Beschriftung der Schaltfläche**, die Scopes
  (Standard `openid email profile`) und wie sich Zäme am Token-Endpunkt anmeldet
  (`client_secret_basic`, `client_secret_post` oder keine). Wer zu einem anderen Dienst oder Client
  wechselt, gibt das Secret neu ein. Das Secret liegt verschlüsselt auf dem Server und wird nie mehr
  angezeigt.
* **Verbindung testen** prüft, ob der Dienst antwortet, ob sich seine Signaturschlüssel lesen
  lassen und ob sich das gespeicherte Secret noch entschlüsseln lässt. Die Seite zeigt auch, wie
  viele Logins verknüpft sind.
* **Anmeldedienst entfernen**: alle melden sich wieder mit Benutzername und Passwort an. Die
  Verknüpfungen bleiben gespeichert, falls der Dienst später wieder eingerichtet wird.
* Ein Login ohne Passwort (eines, das ein Hosting-Dienst angelegt hat) kann sich unter *Meine Daten*
  weder verknüpfen noch die Verknüpfung lösen, denn beides verlangt das Passwort; eine
  Administratorin erstellt einen Rücksetzlink, damit es eines bekommt.
* Verknüpfen und Lösen stehen im Ereignisprotokoll; die Datenauskunft zeigt das verknüpfte Konto.

**Zäme beim Dienst eintragen** (die Einstellungsseite zeigt diese Adressen): ein Client mit
*Authorization Code* und PKCE (S256), normalerweise vertraulich (mit Client-Secret) oder öffentlich
ohne; Scopes `openid email profile`,

* Weiterleitungs-URI (Redirect URI) `https://<instanz>/login/oidc`,
* nach dem Abmelden (Post Logout Redirect URI) `https://<instanz>/`,
* freiwillig die Back-Channel-Logout-URI `https://<instanz>/api/auth/oidc/backchannel-logout`.

Die Instanz braucht ihre öffentliche Adresse (`ZAEME_BASE_URL`). Den Issuer genau so eingeben, wie
ihn der Dienst in `/.well-known/openid-configuration` nennt (in Keycloak die Adresse des Realms).
Zäme nimmt nur ID-Tokens an, die mit RS256, PS256 oder ES256 signiert sind, und erreicht den Dienst
nur über https und nie in einem privaten Netz (ausser der Betreiber erlaubt es). Einzelheiten:
[ARCHITECTURE.md](ARCHITECTURE.md) und, für einen Hosting-Dienst, [HOSTING.md](HOSTING.md).

### Die Übersicht

![Übersicht für ein Vorstandsmitglied](screenshots/de/02-dashboard-admin.png "Die Übersicht passt sich den Rollen an. Vorstand und Kassier/in sehen Mitglieder- und Finanzzahlen.")

Die Startseite («Übersicht») zeigt, was für die angemeldete Person wichtig ist:

* **Alle:** die eigene Mitgliedschaft (mit einem erklärten Austrittsdatum) und offene Rechnungen;
  mit dem Modul Gruppen auch die nächsten Termine und offenen Terminumfragen der eigenen Gruppen.
* **Vorstand, Kassier/in, Administrator/in** (alle, die die Mitgliederliste sehen): aktuelle
  Mitglieder, Beitrittsgesuche und erklärte Austritte, Mitglieder pro Kategorie und die hängigen
  Austritte mit ihrem Datum.
* **Kassier/in, Vorstand, Revisor/in:** Kassen- und Bankbestand, Ergebnis des laufenden Jahres
  und offene Forderungen. Wurde die Buchhaltung von Hand bearbeitet und ist fehlerhaft, erscheint
  hier eine Warnung.
* **Mit dem Modul Generalversammlung:** die nächste Versammlung, zu der du eingeladen bist, mit
  Datum, Ort und deiner Antwort (oder der Bitte, dich an- oder abzumelden) und einem Link zu
  Einladung und Traktanden.
* **Mit dem Modul Haushalte:** die offenen Haushaltsrechnungen, die dich decken, mit dem Vermerk,
  dass sie an die Kontaktperson des Haushalts gehen (nur zum Lesen).
* **Mit dem Modul Spesen** (Kassier/in, Administrator/in): *Offene Spesen*, die ältesten noch zu
  prüfenden Spesen mit Anzahl und Betrag, und die genehmigten, noch nicht ausbezahlten.
* **Mit dem Modul Anstellungen & Löhne:** für Kassier/in, Revisor/in und Administrator/in eine
  Karte *Löhne* mit den wichtigsten Warnungen, den Entwürfen und den noch nicht ausbezahlten
  Löhnen; Angestellte mit Login sehen ihre neueste Lohnabrechnung.
* **Mit dem Modul Inventar:** was du ausgeliehen hast; wer die Mitgliederliste liest, sieht, was
  gerade ausgeliehen ist (das am längsten Ausgeliehene zuerst) mit Links zu den Gegenständen.
* **Mit dem Modul Dokumente:** die neuesten Dokumente, die du sehen darfst, mit Link zur Datei.

## Selbstbedienung für Mitglieder

Jedes Mitglied, auch ohne zusätzliche Rolle, kann unter **Meine Daten**:

![Meine Daten](screenshots/de/03-me.png "«Meine Daten»: Mitglieder halten ihre Kontaktdaten aktuell und sehen ihre Rechnungen.")

* **Kontaktdaten ändern**: Name, Adresse (das Land als Kürzel mit zwei Buchstaben wie CH), E-Mail,
  Telefon, Geburtsdatum, die **Sprache für Briefe und E-Mails** (Rechnungen, Mahnungen und
  Einladungen kommen dann in dieser Sprache, sonst in der des Vereins), mit dem Modul Spesen die
  **IBAN für Spesen-Rückzahlungen** (Zäme prüft sie) und die Zusatzfelder, die der Vorstand für
  Mitglieder änderbar gemacht hat (zum Beispiel das Instrument).
* **Die eigene Mitgliedschaft sehen**: Nummer, Kategorie, Status, Ein- und Austrittsdatum,
  Funktion, die Zusatzfelder, die nur sichtbar sind, den **Haushalt** (und wer seine Rechnungen
  erhält) und das Login mit seinen Rollen. Diese Felder sind für Mitglieder **nur lesbar**; nur der
  Vorstand ändert sie, und das prüft der Server, nicht nur das Formular. Die internen Notizen des
  Vorstands und das Häkchen *Keine Mahnungen* zeigt die App nicht an (sie gehören aber zum
  Datenexport, siehe unten).
* **Eigene Rechnungen ansehen** und jede mit ihrem QR-Zahlteil öffnen, zum Drucken oder Scannen im
  E-Banking; mit dem Modul Haushalte auch die Rechnungen an den eigenen Haushalt, die das Mitglied
  decken, nur zum Lesen.
* **Das Passwort ändern** und die **Zwei-Faktor-Anmeldung** einschalten.
* **Rundschreiben abbestellen** (*Keine Rundschreiben per E-Mail*), also die E-Mails des Vorstands
  an viele Mitglieder.
* **Mit den Modulen:** *Meine Gruppen* mit Links zu *Meine Termine* und zu *Adressbücher und wer
  meine Kontaktdaten sieht*; die eigenen Spesen (siehe *Spesen*); *Bei mir ausgeliehen* (Inventar);
  die Dokumente des Vereins für alle Mitglieder (Dokumente); *Meine Spenden* pro Jahr mit der
  Spendenbestätigung als PDF für die Steuererklärung (Spenden); die eigenen Lohnabrechnungen und
  Jahresangaben (Anstellungen & Löhne); das Login mit dem Anmeldedienst verknüpfen (Anmeldung mit
  OpenID Connect).
* **Alle eigenen Daten exportieren** (*Meine Daten exportieren*) als JSON-Datei. Sie enthält den
  vollständigen Mitgliederdatensatz, das Login (Rollen und Erstellungsdatum, nie das Passwort), alle
  Buchungen, die das Mitglied betreffen, die Einträge des Ereignisprotokolls über es (Mahnungen,
  E-Mails, Zwei-Faktor ein/aus …), die erhaltenen Rundschreiben und alles, was jedes Modul über das
  Mitglied speichert, auch ausgeschaltete Module: Gruppen mit ihren Nachrichten, Antworten und
  Stimmen in Umfragen, das Kalender-Abo, Einladungen zur GV mit Antwort und Präsenz, Anmeldungen zu
  Anlässen, Spesen, Haushalt, Ausleihen, Spenden und Bestätigungen, API-Tokens, das verknüpfte
  OpenID-Konto und die Lohndaten. Lässt sich der Teil eines Moduls nicht lesen, kommt der Export
  trotzdem und nennt das fehlende Modul. Damit ist das Auskunftsrecht nach Art. 25 DSG umgesetzt.
  **Hinweis für den Vorstand:** Der Export enthält alles aus der Mitgliederdatei, auch die
  *internen Notizen* und die Zusatzfelder nur für den Vorstand. Schreibe dort nur, was du dem
  Mitglied auch zeigen könntest.
* **Den Austritt** online **erklären**, solange die Mitgliedschaft aktiv ist; das Austrittsdatum
  steht dann unter *Mitgliedschaft* und auf der Übersicht.

### Austritt nach Art. 70 ZGB

![Austritt erklären](screenshots/de/04-resign.png "Vor dem Bestätigen sieht das Mitglied genau, wann der Austritt wirksam wird.")

Von Gesetzes wegen kann ein Mitglied immer austreten, mit einer **Frist von sechs Monaten auf
das Ende des Kalenderjahres** oder der Verwaltungsperiode (Art. 70 Abs. 2 ZGB). Die Statuten
dürfen diese Frist verkürzen, aber nicht verlängern. Zäme berechnet das Austrittsdatum
automatisch und zeigt es vor dem Bestätigen an. Beispiele:

| Erklärt am | Frist | Wirksam per |
|---|---|---|
| 30. Juni 2026 | 6 Monate | 31.12.2026 |
| 1. Juli 2026 | 6 Monate | 31.12.2027 |
| beliebiger Tag | 0 Monate (Statuten erlauben Austritt jederzeit) | am selben Tag |

Frist und Geschäftsjahr werden unter **Einstellungen** festgelegt. Der Vorstand sieht hängige
Austritte in der Übersicht. Ist das Datum erreicht, wechselt der Status automatisch auf
«Ausgetreten».

### Was ein Mitglied nicht sieht

![Kein Zugriff](screenshots/de/19-forbidden.png "Ein einfaches Mitglied, das die Mitgliederliste öffnen will, erhält «Kein Zugriff».")

Seiten ohne Berechtigung erscheinen nicht in der Navigation. Wer sie trotzdem per URL aufruft,
erhält **«Kein Zugriff»**. Dieselbe Prüfung gilt für jede Aktion, auch für Rechnungen und
QR-Zahlteile anderer Mitglieder.

Die Menüleiste oben zeigt allen **Übersicht**, **Meine Daten** und, mit dem Modul, **Spesen**. Wer
keine Rolle im Vorstand hat, findet gleich daneben die Seiten des Vereins: *GV*, *Dokumente*,
*Gruppen*, *Termine*, *Anlässe* und *Adressbücher* (jede nur mit ihrem Modul). Vorstand, Kassier/in,
Revisor/innen und Administrator/innen bekommen stattdessen Bereiche zum Aufklappen:

* **Verein**: GV, Dokumente, Gruppen, Termine, Anlässe, Adressbücher
* **Mitglieder**: Mitglieder, Inventar
* **Finanzen**: Buchhaltung, Rechnungen, Jahresrechnung, Löhne
* **Verwaltung**: Logins, Einstellungen, Module, Kalender und Adressbücher, Anmeldung mit OpenID
  Connect, Daten & Backup, API-Tokens

Du siehst nur, was du öffnen darfst; ein Bereich mit nur einem Eintrag ist ein einfacher Link. Es
ist immer nur ein Bereich offen; er schliesst sich, wenn du eine Seite wählst, daneben klickst oder
Escape drückst. Auf dem Handy liegt alles hinter der ☰-Schaltfläche, die Bereiche klappen dort an
Ort und Stelle auf.

![Ansicht auf dem Handy](screenshots/de/18-mobile.png "Die Oberfläche funktioniert auf dem Handy. Das Menü klappt hinter die ☰-Schaltfläche.")

## Rollen und Berechtigungen

Jedes Login gehört zu genau einem Mitglied und hat immer die Rolle **Mitglied**. Weitere Rollen
geben zusätzliche Rechte:

| Berechtigung | Mitglied | Vorstand | Kassier/in | Revisor/in | Administrator/in |
|---|:-:|:-:|:-:|:-:|:-:|
| Eigene Daten, eigene Rechnungen, Datenexport, Austritt | ✓ | ✓ | ✓ | ✓ | ✓ |
| Mitgliederliste sehen | | ✓ | ✓ | | ✓ |
| Mitglieder erfassen und bearbeiten | | ✓ | | | ✓ |
| Buchhaltung und Berichte einsehen | | ✓ | ✓ | ✓ | ✓ |
| Buchen, Rechnungen stellen, Zahlungen erfassen, Jahresabschluss | | | ✓ | | ✓ |
| Datensicherung und git-Synchronisation | | | ✓ | | ✓ |
| Gruppen anlegen, ihre Leitung wählen, den automatischen Gruppen schreiben (Modul *Gruppen*) | | ✓ | | | ✓ |
| Rundschreiben per E-Mail senden (Modul *E-Mail*) | | ✓ | | | ✓ |
| Generalversammlungen vorbereiten, einladen, Präsenz, Beschlüsse und Protokoll erfassen (Modul *Generalversammlung*) | | ✓ | | | ✓ |
| Inventar führen und ausleihen (Modul *Inventar*) | | ✓ | | | ✓ |
| Vereinsdokumente ablegen und Vorstandsdokumente lesen (Modul *Dokumente*) | | ✓ | | | ✓ |
| Adressbuch aller Mitglieder herunterladen (Modul *Adressbücher*) | | ✓ | ✓ | | ✓ |
| API-Tokens für andere Programme erstellen, nur lesen (Modul *API-Tokens*) | | ✓ | ✓ | | ✓ |
| Anlässe ausschreiben und alle Anmeldelisten sehen (Modul *Anlässe*; Gruppenleitungen für die Anlässe ihrer Gruppe) | | ✓ | | | ✓ |
| Anstellungen und Lohnabrechnungen sehen (Modul *Anstellungen & Löhne*; Angestellte ihre eigenen) | | | ✓ | ✓ | ✓ |
| Anstellungen erfassen, Löhne abrechnen und buchen (Modul *Anstellungen & Löhne*) | | | ✓ | | ✓ |
| Logins und Rollen verwalten, Einstellungen ändern | | | | | ✓ |

![Logins und Rollen](screenshots/de/15-logins-roles.png "«Logins & Rollen»: Administratoren vergeben Rollen per Kontrollkästchen. Die Tabelle darunter erklärt jede Rolle.")

* *Logins und Rollen verwalten, Einstellungen ändern* umfasst auch das Ein- und Ausschalten der
  Module, die Seiten *Anmeldung mit OpenID Connect* und *Kalender und Adressbücher* und das
  Eintragen des git-Remotes.
* Die **Revisorin** bzw. der **Revisor** kann alle Bücher und Berichte lesen, aber nichts ändern,
  und sieht die Mitgliederliste nicht. Was die Revision braucht, bleibt sichtbar: die Namen auf
  Buchungen, Spesen und Spenden und mit dem Modul Anstellungen & Löhne die Angaben der Angestellten
  (Adresse, Geburtsdatum, AHV-Nummer, IBAN).
* Die Tabelle *Was dürfen die Rollen?* auf *Logins & Rollen* zeigt nur die Berechtigungen der
  eingeschalteten Module. Das Abzeichen *2FA* markiert Logins mit Zwei-Faktor-Anmeldung, *Einladung
  offen* jene, deren Passwort noch nicht gesetzt ist.
* Die letzte aktive Administratorin kann nicht entfernt werden. So sperrt man sich nicht aus.
* Ein deaktiviertes Login (Häkchen bei *Aktiv* entfernen) ist sofort gesperrt, auch in bereits
  offenen Sitzungen. Sein persönlicher Kalender-Link gilt nicht mehr, und seine API-Tokens enden für
  immer.

## Mitglieder verwalten

![Mitgliederliste](screenshots/de/05-members.png "Mitgliederliste mit Suche, Filter nach Status und Kategorie sowie CSV-Export.")

Die Mitgliederliste (**Mitglieder**) zeigt die **aktuellen Mitglieder** (Status *Mitglied* und
*Austritt erklärt*), ausser du wählst einen anderen Status oder *Alle*, und lässt sich nach
Kategorie filtern. Die Suche durchsucht Nummer, Name, Ort, E-Mail, Telefon und die Werte der
Zusatzfelder (zum Beispiel alle mit *Trompete*). Jede Zeile zeigt Kategorie, Status (mit dem
Austrittsdatum), Funktion und den Login-Namen, falls es einen gibt. Mit dem Modul E-Mail öffnet
**E-Mail an diese Auswahl** ein Rundschreiben an die Mitglieder des gewählten Status und der
gewählten Kategorie.

**CSV exportieren** lädt **alle** Mitglieder jedes Status herunter (nicht nur die gefilterte
Liste), mit allen Feldern ausser den internen Notizen und mit den Zusatzfeldern als Spalten
`custom.<schlüssel>`. Die Datei öffnet sich direkt in Excel; dort nach der Spalte Status filtern,
etwa für die Einladung zur Vereinsversammlung oder für Präsenz- und Stimmlisten.

**+ Mitglied erfassen** (Vorstand, Administrator/in) öffnet ein leeres Formular. Nur Vor- und
Nachname sind Pflicht; ein neues Mitglied beginnt als *Mitglied* in der ersten Kategorie, mit dem
heutigen Eintrittsdatum und dem Land CH, und bekommt die nächste freie Nummer (`M0001`, `M0002` …).
Eine E-Mail-Adresse kann nur zu einem Mitglied gehören, auch innerhalb einer Familie, denn sie
dient auch zum Anmelden.

![Mitgliederseite](screenshots/de/06-member-detail.png "Mitgliederseite: Personalien, Mitgliedschaft, Login, Rechnungen und vollständiges Änderungsprotokoll.")

Auf der Seite eines Mitglieds:

* bearbeitet der **Vorstand** Personalien und Mitgliedschaft (Kategorie, Status, Ein- und Austritt,
  Funktion wie «Präsident/in», interne Notizen, *Keine Mahnungen*) sowie die **Zusatzfelder**,
* erstellt eine **Administratorin** das **Login** (siehe *Anmelden*): ein vorgeschlagener
  Benutzername, auf Wunsch zusätzliche Rollen und die Einladung per E-Mail oder als Link, der nur
  einmal angezeigt wird; für ein bestehendes Login *Neuen Einladungs-/Rücksetzlink erstellen* und
  *Rollen bearbeiten*,
* stellt die **Kassierin** (oder eine Administratorin) mit dem Modul Mitgliederbeiträge eine
  **Einzelrechnung** (Text, Betrag, Datum, Zahlungsfrist), zum Beispiel für die Anmeldung zur
  Vereinsreise. Sie bekommt einen QR-Zahlteil, wird archiviert und gemahnt wie eine
  Beitragsrechnung; ihr Ertrag wird auf *Mitgliederbeiträge* gebucht (mit einer Umbuchung lässt er
  sich anderswo zeigen),
* sehen alle, die die Mitgliederliste sehen, das **Änderungsprotokoll**: die letzten 20 Änderungen
  an diesem Eintrag, mit Person und Zeitpunkt, direkt aus git (die ganze Geschichte bleibt im
  Datenverzeichnis).

**Status:** Beitritt beantragt · Mitglied · Austritt erklärt · Ausgetreten · Ausgeschlossen ·
Verstorben · Extern (kein Mitglied, siehe *Spesen*).

**Aufbewahrung:** Daten ehemaliger Mitglieder lassen sich erst nach Ablauf der
Aufbewahrungsfrist löschen. Standard sind 5 Jahre nach dem Austritt, entsprechend Art. 61a ZGB
für eingetragene Vereine. Die Frist zählt ab dem **Austrittsdatum**: bei einem ausgeschlossenen
oder verstorbenen Mitglied trägst du es auf der Mitgliederseite ein, sonst beginnt sie nie. Ist sie
abgelaufen, zeigt die Seite des Mitglieds **Personendaten löschen** (Vorstand, Administrator/in).
In einem Commit entfernt das die Mitgliederdatei, das Login mit seiner Zwei-Faktor-Einrichtung und
seinen API-Tokens und was die Module über die Person speichern (Gruppenmitgliedschaften,
Haushaltsverbindungen, zurückgegebene Ausleihen, Kalender-Link, Verknüpfung mit OpenID Connect).
Das Löschen wird mit dem Grund abgelehnt, solange die Person noch einen Gegenstand des Vereins hat
(Modul *Inventar*: die Ausleihe hält fest, wer ihn hat), eine laufende Anstellung oder
Lohnabrechnungen hat, die 10 Jahre aufzubewahren sind (Modul *Anstellungen & Löhne*), oder solange
ein Modul fehlt, das Daten über sie hat. Buchungen und Belege bleiben bestehen, auch die
archivierten Rechnungs-PDFs mit Name und Adresse, weil Bücher und Belege 10 Jahre aufzubewahren
sind (Art. 958f OR); die Buchungen behalten die Mitgliedernummer. Frühere Fassungen des Eintrags
bleiben in der git-Geschichte, dem unveränderbaren Nachweis der Bücher, und in bestehenden Backups;
darum muss der Zugang zum Repository auf den Vorstand beschränkt bleiben.

**Mitglieder übernehmen** in grosser Zahl macht einmal, wer den Server betreibt, auf der
Kommandozeile: `zaeme import-members <Datenverzeichnis> mitglieder.csv`. Die Datei ist UTF-8 (wie
Excel *CSV UTF-8* speichert), getrennt mit Strichpunkt, Komma oder Tabulator, mit einer
Kopfzeile mit den Spaltennamen des CSV-Exports (`first_name`, `last_name`, `street`, `postcode`,
`city`, `email`, `category`, `joined` … und `custom.<schlüssel>`). Unbekannte Spalten und `id`
werden übergangen: jedes Mitglied bekommt eine neue Nummer. Daten dürfen als `2026-03-01` oder
`01.03.2026` geschrieben sein. Der Import gilt ganz oder gar nicht: ist eine Zeile ungültig (eine
unbekannte Kategorie, ein falsches Datum, eine schon verwendete E-Mail-Adresse), wird nichts
übernommen, und die Fehlermeldung nennt das Problem. In der Web-App gibt es keinen Import.

### Zusatzfelder für Mitglieder

Unter **Einstellungen → Zusatzfelder für Mitglieder** legt die Administratorin die Felder an, die
der Verein braucht, zum Beispiel *Instrument*, *Lizenznummer* oder *T-Shirt-Grösse*. Jedes Feld hat
eine Bezeichnung, einen Typ (Text, Zahl, Datum oder eine Auswahl aus einer Liste, durch Komma
getrennt) und legt fest, was das Mitglied davon hat:

| Für das Mitglied | Vorstand | Mitglied |
|---|---|---|
| nur Vorstand | sieht und ändert | sieht es in der App nicht |
| sichtbar | sieht und ändert | sieht es unter *Mitgliedschaft* |
| sichtbar und änderbar | sieht und ändert | ändert es unter *Meine Daten* |

Die Felder erscheinen auf der Mitgliederseite und als Spalten `custom.<schlüssel>` im
**CSV-Export**; `zaeme import-members` liest dieselben Spalten. Der Datenexport eines Mitglieds
(Art. 25 DSG) enthält immer alle Werte, auch die der Felder nur für den Vorstand. Zum Entfernen
eines Feldes die Bezeichnung leeren: Die schon erfassten Werte bleiben in den Mitgliederdaten, im
CSV-Export und im Datenexport, und die Mitgliederseite zeigt sie als Werte entfernter Felder.
Ändern sich die Auswahlmöglichkeiten oder der Typ eines Feldes, bleibt ein früher erfasster Wert,
bis jemand ihn ändert.

### Haushalte

![Haushalte](screenshots/de/32-households.png "«Haushalte»: Mitglieder, die zusammenleben, erhalten eine gemeinsame Beitragsrechnung an ihre Kontaktperson.")

Mit dem Modul **Haushalte** verbindet der Vorstand Mitglieder, die zusammenleben, etwa eine Familie
oder ein Paar, zu einem **Haushalt** (*Mitglieder → Haushalte*). Jeder Haushalt hat einen Namen und
eine **Kontaktperson**, die die Rechnung des Haushalts erhält; beides lässt sich jederzeit ändern.

* Ein Mitglied gehört **zu einem Haushalt aufs Mal**. *Haushalt erfassen* auf der Seite eines
  Mitglieds oder auf der Haushaltsseite legt einen Haushalt mit diesem Mitglied als Kontaktperson
  an; weitere Mitglieder fügst du auf der Seite des Haushalts hinzu.
* **Lösen** nimmt ein Mitglied aus dem Haushalt, die Verbindung bleibt mit einem Enddatum: Die Seite
  des Haushalts zeigt frühere Mitglieder mit *seit* und *bis*, das Änderungsprotokoll jeden
  Schritt. Geht die Kontaktperson, wird das nächste Mitglied Kontaktperson.
* Die Mitgliederseite zeigt den Haushalt mit seinen Mitgliedern und die Rechnungen, die für dieses
  Mitglied an den Haushalt gingen. Das Mitglied sieht seinen Haushalt unter *Mitgliedschaft* und in
  der Datenauskunft. Wer nicht Kontaktperson ist, sieht auch die Haushaltsrechnungen, die ihn
  decken, unter *Meine Rechnungen* und, solange sie offen sind, auf der Übersicht: nur zum Lesen,
  mit der Kontaktperson als Empfängerin (die Rechnung selbst, ihr QR-Code und PDF bleiben bei der
  Kontaktperson, die sie bezahlt).
* Unter **Einstellungen → Mitgliederkategorien & Beiträge** lässt sich eine Kategorie als **pro
  Haushalt** markieren (z.B. *Familienmitgliedschaft*): Ihr Beitrag wird einmal pro Haushalt
  verrechnet statt pro Mitglied (wie sich die Haushaltsrechnung zusammensetzt: siehe
  *Mitgliederbeiträge mit einem Klick*).
* Die Seite des Haushalts zeigt die **Rechnungen an den Haushalt** (für alle, die die Buchhaltung
  sehen) und seine letzten 20 Änderungen. Haushalte, zu denen niemand mehr gehört, stehen getrennt
  unter *Aufgelöste Haushalte*.
* Werden die Daten eines ehemaligen Mitglieds nach Ablauf der Aufbewahrungsfrist gelöscht,
  verschwinden auch seine Verbindungen; ein Haushalt, der dann leer ist, wird entfernt.

### Inventar

Mit dem Modul **Inventar** führt der Vorstand eine Liste dessen, was dem Verein gehört
(*Mitglieder → Inventar* im Menü): Instrumente, Kostüme, Uniformen, Material. Jeder Gegenstand hat eine
Nummer (`I0001`), eine Bezeichnung, eine Kategorie, eine Seriennummer, einen Wert (z.B. für die
Versicherung), einen Standort und Bemerkungen. Die Liste lässt sich durchsuchen und nach Kategorie
sowie nach *ausgeliehen*, *verfügbar* oder *ausgemustert* filtern; sie zeigt den Gesamtwert und
lässt sich als CSV exportieren.

![Inventar](screenshots/de/38-inventory.png "«Inventar»: die Gegenstände des Vereins mit Kategorie, Wert und wer sie ausgeliehen hat.")

* **Ausleihen**: Auf der Seite des Gegenstands das Mitglied und das Datum wählen (und eine
  Bemerkung wie *mit Koffer*). Ein Gegenstand ist jeweils an ein Mitglied ausgeliehen, nur an
  aktuelle Mitglieder und nie mit einem Datum in der Zukunft.
* **Zurücknehmen**: *Rückgabe erfassen* mit dem Datum. Die Ausleihe bleibt mit *seit* und *bis* auf
  der Seite des Gegenstands, so sieht man, wer ihn vorher hatte; jeder Schritt ist auch ein Commit.
* **Ausmustern** statt löschen: Was verkauft, kaputt oder verloren ist, wird *ausgemustert* (erst
  nach der Rückgabe). Der Gegenstand behält Seite und Geschichte und lässt sich wieder ins Inventar
  aufnehmen.
* Die **Mitgliederseite** zeigt, was das Mitglied ausgeliehen hat und hatte. Das Mitglied sieht
  seine eigenen Ausleihen unter **Meine Daten** (Gegenstand, Seriennummer, seit, bis; nicht den Wert
  oder die Bemerkungen des Vorstands) und in der Datenauskunft, auch wenn das Modul ausgeschaltet ist.
* Das Inventar sehen alle, die die Mitgliederliste sehen (Vorstand, Kassier/in); ändern braucht die
  Berechtigung *Inventar führen und ausleihen* (Vorstand, Administrator/in). Das Inventar gehört
  nicht zur Buchhaltung: Ein Kauf wird wie gewohnt gebucht, der Wert hier dient der Übersicht.

## Buchhaltung

![Buchhaltung](screenshots/de/07-finance.png "«Buchhaltung»: Saldi aller Konten im gewählten Geschäftsjahr und die letzten Buchungen.")

Die Buchhaltung ist eine **echte doppelte Buchhaltung** im offenen Format
[beancount](https://beancount.github.io/). Die meisten Vereine brauchen nur eine einfache
Buchhaltung (Art. 957 Abs. 2 OR). Deshalb erfasst man im Alltag nur **Einnahme** oder
**Ausgabe**. Bilanz und Erfolgsrechnung ergeben sich automatisch.

### Buchung erfassen

![Ausgabe erfassen](screenshots/de/08-book-expense.png "Ausgabe erfassen: Datum, Betrag, Text, bezahlt von welchem Konto und Art der Ausgabe. Ein Beleg kann angehängt werden.")

| Formular | Fragt nach | Typische Verwendung |
|---|---|---|
| **Einnahme** | Geldkonto, auf das eingegangen ist, + Art der Einnahme | Spenden, Erträge aus Anlässen, Beiträge der Gemeinde |
| **Ausgabe** | Geldkonto, von dem bezahlt wurde, + Art der Ausgabe | Miete, Material, Bankspesen |
| **Umbuchung (Soll/Haben)** | Soll-Konto + Haben-Konto | Eröffnungsbilanz, Bareinzahlung auf die Bank, Abgrenzungen |

* Beträge können schweizerisch eingegeben werden, etwa `1'234.50` oder `12,30`.
* Einen **Beleg** anhängen: ein PDF, ein Foto (JPEG, PNG, WebP) oder eine Textdatei (TXT, XML,
  CSV), bis 15 MB. Er wird bei der Buchung unter `documents/<Jahr>/` abgelegt und in git
  versioniert. Fotos (JPEG, PNG, WebP) werden dabei aufrecht gedreht und auf höchstens 2000 Pixel
  verkleinert, damit die zehn Jahre Aufbewahrung das Archiv nicht aufblähen; PDFs bleiben, wie sie
  hochgeladen wurden. Standort, Kamera und andere Metadaten werden entfernt. HEIC-Fotos (das eigene
  Format des iPhones) werden mit dem Hinweis abgelehnt, sie als JPG oder PDF hochzuladen: Zäme
  könnte sie weder verkleinern noch den Standort entfernen. Ein im Browser ausgewähltes Foto
  schickt das iPhone ohnehin als JPEG.
* **Partner (optional)** nennt die Gegenpartei (die Gemeinde, einen Lieferanten); das Journal zeigt
  sie neben dem Text.
* **Buchen & nächste** speichert und öffnet gleich ein leeres Formular für die nächste Buchung.
* Die Seite des Belegs zeigt ein Foto direkt an und hat für jeden Beleg **Öffnen** und
  **Herunterladen**. Im Journal markiert 📎 die Buchungen mit Beleg.

### Belege, Storno und Kontoblatt

![Beleg](screenshots/de/10-voucher.png "Jede Buchung ist ein nummerierter Beleg mit Soll und Haben, der erfassenden Person und dem Speicherort im Journal.")

* Jede Buchung erhält eine **fortlaufende Belegnummer** (`2026-0001`, `2026-0002`, …).
* Buchungen werden **nie geändert oder gelöscht**. Ein Fehler wird mit **Stornieren** korrigiert:
  Zäme bucht die genaue Gegenbuchung, danach wird richtig neu gebucht. So bleibt die Buchhaltung
  nachprüfbar, wie es die Grundsätze ordnungsmässiger Buchführung verlangen (Art. 957a OR).
* **Stornieren** fragt nach einem **Grund** (er wird Teil des Buchungstexts des Stornos) und einem
  **Datum** (vorgegeben heute; es muss in einer offenen Periode liegen). Beleg und Storno verweisen
  aufeinander, und das Journal zeigt stornierte Buchungen durchgestrichen. Ein Storno selbst lässt
  sich nicht stornieren: dann die Buchung neu erfassen. Manche Buchungen eines Moduls lassen sich
  nicht stornieren, solange etwas von ihnen abhängt, zum Beispiel die Genehmigung von Spesen oder
  eine schon ausbezahlte Lohnabrechnung (zuerst die Auszahlung stornieren).
* Vor jedem Speichern prüft beancount die Buchhaltung. Würde eine Buchung sie ungültig machen
  (nicht ausgeglichen, unbekanntes Konto, Periode bereits abgeschlossen), wird sie abgelehnt und
  nichts gespeichert.

![Kontoblatt](screenshots/de/09-account-ledger.png "Kontoblatt des Bankkontos mit Saldovortrag und laufendem Saldo.")

Das **Journal** zeigt alle Buchungen eines Geschäftsjahres. Wählt man ein Konto, erscheint sein
Kontoblatt mit Saldovortrag und laufendem Saldo. Beides lässt sich als CSV exportieren. Ist
zusätzlich ein Projekt gewählt, zeigt das Kontoblatt nur dessen Buchungen und darum keinen Saldo.

### Kontenplan

Der Standard-Kontenplan folgt der Nummerierung des Schweizer **Kontenrahmens KMU**, den
Kassiere und Revisorinnen kennen: 1xxx Aktiven, 2xxx Fremdkapital und Vereinsvermögen,
3xxx Ertrag, 4xxx–6xxx Aufwand (ausser 6950 *Finanzertrag*, der wie im Kontenrahmen KMU ein Ertrag
ist), 8xxx Steuern und ausserordentliche Posten. Neue Konten (eine Nummer mit 3 bis 6 Ziffern, die
noch frei ist) lassen sich jederzeit unter **Kontenplan** eröffnen; umbenennen oder schliessen
lässt sich ein Konto in der App nicht. Forderungen werden automatisch pro Mitglied geführt.

Die Felder *Eingang auf* / *Bezahlt von*, das Erfassen einer Zahlung, der Bankimport und
die Auszahlung von Spesen bieten nur die **Geldkonten** des Vereins an: 1000 *Kasse* und 1020
*Bank* im Standard-Kontenplan. Ein zweites Bank- oder Sparkonto, das unter *Kontenplan* eröffnet
wurde, steht im Formular **Umbuchung** zur Verfügung, ist aber kein Geldkonto. Damit es eines wird,
ergänzt, wer das Datenverzeichnis betreut, in `ledger/accounts.beancount` unter seinem
`open`-Eintrag die Zeile `role: "money"`.

### Projekte (Kostenstellen)

![Projekte](screenshots/de/33-projects.png "«Projekte»: Ertrag, Aufwand und Ergebnis pro Projekt oder Kostenstelle im Geschäftsjahr, inklusive CSV-Export.")

Ein Projekt ist alles, dessen Ergebnis der Vorstand für sich sehen will: das Sommerfest, das
Jahreskonzert, die Jugendabteilung, ein Fonds für neue Uniformen. Der Kassier erfasst sie unter
*Buchhaltung → Projekte* (eine Bezeichnung; der Schlüssel, z.B. `sommerfest`, entsteht daraus)
und wählt dann beim Erfassen einer Einnahme oder Ausgabe, beim Buchen einer Zeile des Bankimports
oder beim Genehmigen von Spesen im Feld **Projekt** eines aus. Das Feld erscheint erst, wenn es
Projekte gibt.

* Das Projekt steht in der Buchhaltung als beancount-Tag **`#projekt-<Schlüssel>`** an der Buchung;
  auch andere beancount-Werkzeuge (Fava, `bean-query`) können danach filtern.
* *Buchhaltung → Projekte* und die **Jahresrechnung** zeigen **Ertrag, Aufwand und Ergebnis pro
  Projekt** im Geschäftsjahr, dann die Zeile *Ohne Projekt* und das Total, das der Erfolgsrechnung
  entspricht. **CSV** exportiert dieselbe Tabelle; ein Klick auf ein Projekt öffnet seine Buchungen
  im Journal, das sich auch nach Projekt filtern lässt (sein CSV-Export hat eine Spalte Projekt).
* Buchungen werden nie geändert, also auch ihr Projekt nicht. Ein falsches Projekt korrigierst du
  auf dem Beleg mit **Projekt ändern**: die Buchung wird storniert (das Storno behält das alte
  Projekt, dort ergibt sich null) und mit dem neuen Projekt neu gebucht, in einem Commit. In einer
  offenen Periode tragen beide das Datum der ursprünglichen Buchung, in einer abgeschlossenen das
  heutige. Rechnungen, Zahlungen und andere Buchungen eines Moduls korrigierst du mit Storno und
  neuer Buchung von Hand.
* Ein Projekt, das vorbei ist, wird **abgeschlossen** (Haken bei *aktiv* entfernen): es wird beim Buchen
  nicht mehr angeboten, bleibt aber in den Berichten der Jahre, in denen es Buchungen hat. Ein
  Projekt mit Buchungen lässt sich nicht entfernen.
* Vorstand und Revision sehen die Ergebnisse; nur der Kassier (und die Administratorin) ändert die
  Liste und bucht.

## Rechnungen und QR-Rechnung

![Rechnungen](screenshots/de/11-invoices.png "«Rechnungen»: offene oder alle Rechnungen und die Verrechnung der Jahresbeiträge.")

### Mitgliederbeiträge mit einem Klick

Unter **Mitgliederbeiträge verrechnen** wählt die Kassierin Periode, Rechnungsdatum,
Zahlungsfrist und Mitgliederkategorien. Zäme erstellt dann für jedes Mitglied dieser Kategorien,
das am **Rechnungsdatum** aktuelles Mitglied ist, eine Rechnung mit dem Beitrag der jeweiligen
Kategorie. Wird die Verrechnung für dieselbe Periode ein zweites Mal ausgeführt, werden bereits
verrechnete Mitglieder übersprungen.

* Die **Periode** ist freier Text (`2026`, oder `2025/26` für ein Geschäftsjahr, das nicht dem
  Kalenderjahr folgt); auf sie bezieht sich *bereits verrechnet*.
* Die Kategorien mit einem Beitrag sind schon angekreuzt. Eine Kategorie mit Beitrag 0 (zum
  Beispiel Ehrenmitglieder) bekommt nie eine Rechnung.
* Der Text lautet *Mitgliederbeitrag <Periode>*, ausser du schreibst einen eigenen. Ohne
  Zahlungsfrist zählen die Mahnungen ab 30 Tagen nach dem Rechnungsdatum.
* Einzelne Rechnungen entstehen anderswo: als **Einzelrechnung** auf der Mitgliederseite oder als
  Beitragsrechnung beim Annehmen eines Online-Antrags.

Mit dem Modul **Haushalte** erhalten die Mitglieder eines Haushalts **eine Rechnung an die
Kontaktperson**, mit ihren Namen im Text. Eine Kategorie *pro Haushalt* zählt einmal (der höchste
solche Beitrag, wenn Mitglieder in verschiedenen Haushaltskategorien sind), jede andere Kategorie
einmal pro Mitglied, alles auf derselben Rechnung. Wer im Lauf des Jahres in einer Kategorie *pro
Haushalt* zu einem Haushalt dazukommt, ist schon gedeckt. Mitglieder ohne Haushalt erhalten wie
bisher ihre eigene Rechnung.

Jede Rechnung ist eine Buchung (Forderung an das Mitglied, Ertrag «Mitgliederbeiträge»). Ihr
Status ergibt sich immer aus der Buchhaltung: **offen** · **überfällig** · **teilbezahlt** ·
**bezahlt** · **storniert**.

**Eine Rechnung stornieren:** Eine Rechnung wird nie gelöscht. Öffne ihre Buchung (die Belegnummer
auf der Rechnungsseite) und klicke **Stornieren**, mit einem Grund. Die Rechnung ist dann
*storniert*, und allfällige Mahngebühren darauf werden im selben Schritt storniert. Eine stornierte
Rechnung steht nicht mehr in der Liste der offenen, im Sammeldruck oder bei den Mahnungen, und der
Bankimport ordnet ihre Referenz nicht mehr zu. Die nächste Verrechnung für dieselbe Periode stellt
dem Mitglied wieder eine Rechnung.

### QR-Zahlteil

![Rechnung mit QR-Zahlteil](screenshots/de/12-invoice-qr.png "Rechnung mit Schweizer QR-Zahlteil. Mitglieder sehen dieselbe Seite für ihre eigenen Rechnungen und können sie drucken oder im E-Banking scannen.")

* Der Zahlteil entspricht dem Standard der Schweizer QR-Rechnung und ist in der Sprache der Leserin
  beschriftet. Mit einer normalen IBAN trägt
  er eine **Creditor Reference (RF, ISO 11649)**, mit einer **QR-IBAN** eine **QR-Referenz**.
* Mitglieder öffnen ihre Rechnungen unter **Meine Daten** und können durch Scannen des Codes
  bezahlen.
* **PDF** auf der Rechnung ergibt den A4-Brief mit dem Zahlteil unten, **Original** die Fassung,
  die beim Ausstellen archiviert wurde, und **Drucken** druckt die Seite, wie sie angezeigt ist.
* QR-Rechnungen brauchen die Adresse des Vereins und eine gültige IBAN oder QR-IBAN in den
  *Einstellungen* und gehen in CHF oder EUR. Bis dahin zeigt die Rechnungsliste eine Warnung mit
  einem Link zu den Einstellungen, und Rechnungen werden nicht archiviert.
* Neben dem Brief zeigt die Rechnungsseite die Referenz, die Buchung, die versandten Mahnungen
  (jede mit ihrem *Original*), die versandten E-Mails und die Zahlungen, jede mit ihrem Beleg
  verlinkt.
* Die Kassierin erfasst eingehende Zahlungen auf der Rechnung: **Zahlung erfassen** schlägt den
  offenen Betrag und das Konto *Bank* vor; für eine Teilzahlung den Betrag ändern.

### PDF-Briefe und Sammeldruck

* **PDF** auf einer Rechnung ergibt einen A4-Brief: Absender, die Adresse passend für ein Schweizer
  Fenstercouvert (Fenster rechts oder links, siehe *Einstellungen*), die Beträge und unten der
  QR-Zahlteil zum Abtrennen. Der Brief nutzt die Schrift DejaVu Sans, damit Namen wie *Čapek*
  oder *Łukasz* richtig gedruckt werden; der Zahlteil Liberation Sans, wie es die Vorgaben zur
  QR-Rechnung verlangen. Lange Adressen werden kleiner gesetzt, damit sie im Fenster bleiben.
* **Offene Rechnungen drucken (PDF)** in der Rechnungsliste fasst alle offenen Rechnungen in einem
  PDF zusammen, sortiert nach Postleitzahl und Name, mit einem Deckblatt mit Anzahl und Total. Ist
  E-Mail eingerichtet, druckt der Knopf nur die Briefe für Mitglieder ohne E-Mail-Adresse.
* Jeder Brief ist in der Sprache des Mitglieds (*Sprache für Briefe und E-Mails* auf der
  Mitgliederseite), sonst in der Vereinssprache.
* Drucken und E-Mail erzeugen den Brief immer frisch aus der Buchhaltung (mit allfälligen
  Mahngebühren und Zahlungen). Zusätzlich wird jede neue Rechnung **einmal so archiviert, wie sie
  ausgestellt wurde**: Der Worker legt ihr PDF als Beleg unter `documents/<Jahr>/invoices/` ab
  (versioniert, 10 Jahre aufbewahrt wie alle Belege). **Original** auf der Rechnung öffnet es, und
  die Rechnungsbuchung zeigt es als Beleg. Für Rechnungen von vor dieser Funktion erstellt
  `zaeme archive-invoices <Datenverzeichnis>` die fehlenden PDFs, auf der Seite als nachträglich
  archiviert vermerkt (auch Mahnbriefe). Fehlen IBAN oder Vereinsadresse noch, wartet der Worker, damit das Original
  immer den QR-Zahlteil hat.

![PDF-Brief](screenshots/de/21-invoice-pdf.png "PDF-Brief fürs Fenstercouvert, unten der QR-Zahlteil.")

### Mahnungen

**Rechnungen → Mahnungen** zeigt die offenen Rechnungen, deren nächste Mahnstufe fällig ist.
Voreingestellt sind eine *Zahlungserinnerung* 10 Tage nach Fälligkeit (gratis), dann eine *1.* und
*2. Mahnung* jeweils 20 Tage nach der letzten Frist, mit Gebühren von 5.00 und 10.00. Stufen, Tage
und Gebühren stellst du unter *Einstellungen* ein.

* Rechnungen markieren, Datum wählen, **Mahnungen erstellen**. Zäme hält jede Mahnung fest, bucht
  eine allfällige Gebühr auf die Rechnung (sie gehört zum offenen Betrag und wird mit derselben
  QR-Referenz bezahlt; der Ertrag geht auf *Übriger Ertrag*), setzt eine neue Frist und bietet die
  Briefe als ein PDF an (**Mahnbriefe öffnen**).
* Die Rechnungsseite zeigt die versandten Mahnungen; eine Stufe wird nie zweimal versandt. Jeder
  Mahnbrief wird so archiviert, wie er versandt wurde (`documents/<Jahr>/reminders/`, daneben
  **Original**), und die Buchung einer Mahngebühr zeigt ihn als Beleg.
* Nach einer Mahnung hat das Mitglied eine **neue Zahlungsfrist**, standardmässig 20 Tage
  (*Einstellungen*, 1–90 Tage); die nächste Stufe zählt ab dieser Frist. Eine Rechnung ohne
  Zahlungsfrist gilt 30 Tage nach dem Rechnungsdatum als fällig.
* Jede Stufe kann in den *Einstellungen* ihre eigene **Bezeichnung** haben, und in der leeren Zeile
  lässt sich eine weitere Stufe anfügen.
* Jeder Brief ist in der Sprache des Mitglieds. Mit dem Häkchen *Per E-Mail senden, wo eine Adresse
  bekannt ist* (Modul E-Mail) bekommen Mitglieder mit Adresse ihn per E-Mail, und das PDF enthält
  nur die Briefe für die Post.
* Die Liste **Versandt** auf der Seite der Mahnungen behält die letzten Durchgänge: ein Klick druckt
  einen Durchgang nochmals, mit den Rechnungen, wie sie jetzt stehen (seither eingegangene
  Zahlungen eingerechnet). Das archivierte **Original** auf der Rechnung zeigt den Brief, wie er
  hinausging.
* Mitglieder mit **Keine Mahnungen** (Mitgliederseite) werden übersprungen.
* Das Schweizer Recht kennt keine gesetzlichen Mahnstufen. Mahngebühren nur verlangen, wenn
  Statuten oder Beitragsreglement sie vorsehen.

![Mahnungen](screenshots/de/20-reminders.png "«Mahnungen» listet die überfälligen Rechnungen mit nächster Stufe und Gebühr.")

### Bankimport

![Bankimport](screenshots/de/30-bank.png "«Bankdatei importieren»: camt.052/053/054-Dateien aus jedem Schweizer E-Banking hochladen und erkannte Rechnungszahlungen vor dem Buchen prüfen.")

Ist das Modul **Bankimport** eingeschaltet, lädt die Kassierin den Kontoauszug (camt.053), die
Gutschriftsanzeige (camt.054) oder den untertägigen Auszug (camt.052) als XML-Datei aus dem
E-Banking jeder Schweizer Bank herunter und lädt ihn unter *Buchhaltung → Bankdatei importieren*
hoch. Bevor etwas gebucht wird, zeigt Zäme jede Zeile mit einem Vorschlag:

* **Rechnungszahlung**: erkannt an der QR- oder RF-Referenz, an der Rechnungsnummer im Text oder
  an Betrag und Name; die Seite sagt, woran. Eine Sammelgutschrift mit vielen QR-Zahlungen wird
  zu einer Zeile pro Zahlung.
* **Spesenauszahlung** (mit eingeschaltetem Modul Spesen): ausbezahltes Geld für genehmigte
  Spesen, erkannt an der Spesennummer, die die pain.001-Zahlungsdatei der Bank als Referenz
  mitgegeben hat (oder im Text), oder an Betrag und IBAN des Mitglieds. Gebucht wird es als
  Auszahlung der Spesen, die dann *bezahlt* sind. Ist die Auszahlung schon von Hand gebucht, weist
  Zäme darauf hin, damit die Zeile nicht doppelt gebucht wird. Weicht der Betrag von den genehmigten
  Spesen ab, bleibt die Zeile für eine Buchung von Hand.
* **Lohnauszahlung** (mit eingeschaltetem Modul Anstellungen & Löhne): die Auszahlung einer
  gebuchten Lohnabrechnung, erkannt an der Abrechnungsnummer (`L2026-0001`), die die pain.001-Datei
  als Referenz mitgegeben hat, oder an Betrag und IBAN der angestellten Person. Gebucht wird sie als
  Auszahlung, und die Lohnabrechnung ist dann *bezahlt*.
* **Andere Buchung**: gebucht auf das Konto, das du wählst, ein Ertrags- oder Aufwandkonto oder ein
  Bilanzkonto (etwa ein Übertrag vom Sparkonto), auf Wunsch auf ein Projekt.
* **Bereits importiert**: wird übersprungen. Jede Bankzeile wird nur einmal gebucht, auch wenn sich
  Wochen- und Monatsauszüge überschneiden.
* **Nicht buchbar**: zum Beispiel eine fremde Währung oder ein Datum in einem abgeschlossenen
  Geschäftsjahr.

Hinweise bei einer Zeile sagen, was einen Blick braucht: eine **Teilzahlung** (was offen bleibt),
eine **Überzahlung** (die Differenz wird dem Mitglied gutgeschrieben), eine Rechnung, die **schon
bezahlt** ist (nicht angekreuzt: doppelt bezahlt oder von Hand erfasst?), oder eine **stornierte**
(das Geld als Ertrag buchen oder zurückzahlen).

Für die eigene IBAN des Vereins aus den Einstellungen ist *Bank* (1020) schon gewählt. Kommt eine
Datei zum ersten Mal von einer anderen IBAN, wählst du das Bankkonto in der Buchhaltung und kannst
Zäme die Zuordnung merken lassen. Zeilen ankreuzen und buchen: alles in einem Commit, und die
Bankdatei wird einmal als **Beleg** all dieser Buchungen unter `documents/<Jahr>/bank/` abgelegt,
so öffnet jede Buchung ihren Auszug. Rechnungen werden nur zugeordnet, solange das Modul
Mitgliederbeiträge eingeschaltet ist. **Abbrechen** löscht eine hochgeladene Datei, die du nicht
buchen willst; eine Datei, die nie bestätigt wird, löscht Zäme nach einer Woche, sie wird nie
committet. Die Seite zum Hochladen zeigt die zuletzt importierten Buchungen.

### Versand per E-Mail

Hat die Betreiberin des Servers SMTP eingerichtet (siehe `config/zaeme.example.yaml`), versendet Zäme:

* **Rechnungen**: *Offene Rechnungen per E-Mail senden* schickt jede offene Rechnung als PDF an die Adresse des Mitglieds,
* **Mahnungen**: beim Erstellen *Per E-Mail senden, wo eine Adresse bekannt ist* ankreuzen,
* **Einladungen** für ein neues Login, mit dem Link zum Passwort-Setzen, und die Links von
  *Passwort vergessen?*,
* **Rundschreiben** an eine Auswahl von Mitgliedern (siehe unten),
* **Gruppennachrichten, Termine und Terminumfragen** (siehe *Gruppen und Termine*),
* Einladungen zur **Generalversammlung** mit der Kalenderdatei, und Absagen,
* Bestätigungen von **Anlässen**, Hinweise auf die Warteliste, das Nachrücken und Absagen,
* die Bestätigung an eine Person, die sich **online anmeldet**, und einen Hinweis an die Adresse
  des Vereins,
* einen Hinweis auf neue **Spesen** an Kassier/innen.

Jede E-Mail ist in der Sprache des Mitglieds geschrieben (*Sprache für Briefe und E-Mails*). Der
Hintergrunddienst versendet die Mails und versucht es erneut, wenn der Mailserver nicht
erreichbar ist. Die Einstellungsseite zeigt den Status, fehlgeschlagene Mails und einen Knopf
**Test-E-Mail senden**. Wer welche Mail erhalten hat (ohne Inhalt), steht in der Historie. Ohne
SMTP funktioniert alles per Druck.

### Rundschreiben an eine Auswahl von Mitgliedern

![Rundschreiben](screenshots/de/34-circular.png "«Rundschreiben»: Empfänger nach Status, Kategorie und Gruppe filtern, Vorschau prüfen und versenden.")

**Mitglieder → E-Mail an diese Auswahl** (Vorstand und Administrator/in, mit dem Modul E-Mail)
öffnet die Seite *Rundschreiben* mit dem Filter der Mitgliederliste. Du wählst die Empfänger nach
**Status** (vorgegeben: aktuelle Mitglieder), **Kategorie** und, mit dem Modul Gruppen, nach einer
**Gruppe**. Bevor etwas versandt wird, zeigt die Seite, wie viele Mitglieder die E-Mail erhalten,
wer passt, aber **keine E-Mail-Adresse** hat (diese brauchen einen Brief), und wer Rundschreiben
**abbestellt** hat. Dann Betreff und Text schreiben und senden. Du kannst mehrere Status und
Kategorien ankreuzen; verstorbene Mitglieder bekommen nie eine E-Mail. Der Knopf in der
Mitgliederliste übernimmt deren Filter nach Status und Kategorie (nicht eine Textsuche).

* Jede E-Mail endet mit einem kurzen Hinweis in der Sprache des Mitglieds, wie es Rundschreiben
  unter *Meine Daten* abbestellt. Antworten gehen an die Adresse des Vereins.
* Mitglieder bestellen selbst ab, mit *Keine Rundschreiben per E-Mail* unter *Meine Daten*.
  Dasselbe Häkchen gilt für Nachrichten an die automatischen Gruppen. Die Wahl und die erhaltenen
  Rundschreiben stehen im Datenexport.
* Der Hintergrunddienst versendet die Mails wie Rechnungen. Die Historie hält jedes Rundschreiben
  fest (Absender/in, Betreff, Filter und die Mitgliedernummern der Empfänger, nicht den Text) und
  jede Zustellung; die Seite listet die bisherigen Rundschreiben mit der Zahl der Zustellungen.

## Online-Mitgliedschaftsantrag

Ist das Modul **Online-Anmeldung** eingeschaltet, kann man sich unter `/apply` bewerben (die
Einstellungsseite zeigt die vollständige Adresse für eure Website). Das Formular fragt nach Vor-
und Nachname, Strasse, PLZ, Ort und E-Mail (Pflicht) und auf Wunsch nach Hausnummer, Telefon,
Geburtsdatum und der Sprache für Briefe und E-Mails; jede Kategorie steht mit ihrem Beitrag da, und
es hat Platz für eine Nachricht an den Vorstand. Die Zustimmung zu den Statuten wird nur verlangt,
wenn ein Link zu den Statuten hinterlegt ist, die Zustimmung zur Datenbearbeitung immer (mit
eurer Datenschutzerklärung verlinkt, wenn ihr eine hinterlegt); der Zeitpunkt jeder Zustimmung
bleibt beim Antrag gespeichert. Spam halten ein verstecktes Feld, eine Mindest-Ausfüllzeit und ein
Limit pro Adresse fern, ohne Dienst von Dritten.

![Antragsformular](screenshots/de/22-apply.png "Das öffentliche Antragsformular unter /apply, mit Links zu Statuten und Datenschutzerklärung.")

* Der Antrag erscheint als Mitglied mit Status *Beitritt beantragt* (die Übersicht zählt sie). Ist
  E-Mail eingerichtet, erhält die Person eine Bestätigung und die Vereinsadresse einen Hinweis.
* Auf seiner Seite **nimmt** der Vorstand ihn mit dem Eintrittsdatum **an**. Kassier/in oder eine
  Administratorin kann dabei gleich den Beitrag des laufenden Jahres verrechnen (nur wenn die
  Kategorie einen hat); ein Vorstandsmitglied ohne die Rolle Kassier/in nimmt ohne an, und die
  Kasse stellt die Rechnung später.
* Gehört die E-Mail-Adresse schon einem Mitglied, sagt das öffentliche Formular nichts (es darf
  nicht verraten, wer Mitglied ist), aber der Antrag zeigt eine Warnung und lässt sich erst
  annehmen, wenn das geklärt ist.
* **Ablehnen** löscht die Angaben der Person (sie wurde nie Mitglied, es gibt also nichts
  aufzubewahren); das Ereignisprotokoll hält die Ablehnung nur mit der Nummer fest.

![Offener Antrag](screenshots/de/23-application.png "Ein Antrag auf der Mitgliederseite: Der Vorstand nimmt ihn an, auf Wunsch mit Beitragsrechnung, oder lehnt ihn ab.")

## Gruppen und Termine

Arbeitsgruppen, Teams und Kommissionen (der Chor, die Jugend, das Festkomitee) bekommen unter
**Gruppen** einen eigenen Bereich. Der Vorstand legt eine Gruppe an und wählt eine oder mehrere
**Leiter·innen**; der Vorstand oder die Leitung wählt ihre Mitglieder (Leiter·innen sind immer
Mitglied). Die Leitung schreibt der Gruppe, plant ihre Termine und führt ihre Mitgliederliste; nur
der Vorstand benennt eine Gruppe um, wählt ihre Leitung, trägt ihre Verteileradresse ein und löscht
sie. Die Mitglieder lesen die Nachrichten, sagen zu oder ab und stimmen in Terminumfragen ab. Jedes
Mitglied sieht die Gruppen, zu denen es gehört; die Gruppenseite zeigt die letzten 50 Nachrichten
und die 20 jüngsten vergangenen Termine.

![Gruppen](screenshots/de/24-groups.png "«Gruppen»: die eigenen Gruppen und die automatischen Gruppen für alle Mitglieder, den Vorstand und jede Kategorie.")

Neben den selbst angelegten Gruppen gibt es **automatische Gruppen**, die sich aus der
Mitgliederliste bilden: *alle Mitglieder*, *der Vorstand* und je eine pro Mitgliederkategorie. Nur
der Vorstand schreibt ihnen. *Der Vorstand* umfasst die aktuellen Mitglieder, deren Login die Rolle
**Vorstand** hat; Kassier/in oder Administrator/in ohne diese Rolle gehören nicht dazu. Wer keine
Rundschreiben möchte, setzt unter *Meine Daten* das Häkchen *Keine Rundschreiben per E-Mail*;
Nachrichten der eigenen Arbeitsgruppen kommen immer an.

![Eine Gruppe](screenshots/de/25-group.png "Eine Gruppe aus Sicht der Leiterin: Nachricht schreiben, Termin oder Terminumfrage planen, Mitglieder wählen.")

* **Nachrichten** bleiben in Zäme gespeichert, so lesen sie auch Mitglieder, die später dazukommen.
  Mit dem Modul E-Mail schickt das Häkchen *Auch per E-Mail an die Gruppe senden* (vorgegeben
  angekreuzt) eine Nachricht, einen neuen Termin oder eine Terminumfrage, eine Änderung, das aus
  einer Umfrage festgelegte Datum und eine Absage an alle in der Gruppe mit Adresse ausser der
  Autorin oder dem Autor, mit deren Adresse als *Antwort an*. Ohne Häkchen bleibt die Nachricht nur
  in Zäme. Wer eine Nachricht geschrieben hat, oder der Vorstand, kann sie löschen; das Löschen
  einer Gruppe entfernt ihre Nachrichten und Termine aus der App (die git-Geschichte behält sie).
* Ein **Termin** hat Titel, Datum, Beginn und Ende, Treffpunkt und Traktanden. Die Mitglieder
  antworten mit *ja*, *nein* oder *vielleicht*, auf Wunsch mit einer Bemerkung. **Alle in der
  Gruppe sehen, wer was geantwortet hat, mit den Bemerkungen**; schreib in eine Bemerkung also nur,
  was die Gruppe lesen darf. Alle in der Gruppe können die **Präsenzliste** drucken (*Präsenzliste
  drucken*): Name, Antwort und eine Unterschriftenspalte, mit drei leeren Zeilen für alle, die
  unangemeldet kommen. Jeder Termin lässt sich in eine Kalender-App übernehmen (`.ics`-Datei);
  Einladungen, Änderungen und Absagen per E-Mail enthalten die Kalenderdatei ebenfalls.
* Eine **Terminumfrage** schlägt bis zu 20 Daten vor. Alle kreuzen an, was ihnen passt, das beste
  Datum ist hervorgehoben, und die Leitung legt es mit einem Klick fest: Aus der Umfrage wird ein
  Termin, und die Gruppe wird eingeladen.
* Ein Termin kann eine **Serie** sein: *wöchentlich*, *alle zwei Wochen*, *monatlich am gleichen
  Datum* oder *monatlich am gleichen Wochentag* (der zweite Dienstag, der letzte Freitag) bis zu
  einem Datum, höchstens 104 Termine. Daten, an denen nichts stattfindet (Ferien, Feiertage),
  kommen in *Fällt aus am*. Die Gruppenseite zeigt den nächsten Termin, das Kalender-Abo jeden
  einzelnen, und die Kalenderdatei zum Herunterladen enthält die Serie als Wiederholungsregel.
  Antworten gelten für die ganze Serie; für einen einzelnen verschobenen Termin plant ihr einen
  eigenen.

![Ein Termin](screenshots/de/26-meeting.png "Ein Termin aus Sicht eines Mitglieds: Angaben, in den Kalender, meine Antwort, die Antworten aller.")

![Terminumfrage](screenshots/de/27-poll.png "Eine Terminumfrage: Jedes Mitglied kreuzt die passenden Daten an, die Leitung legt den Termin fest.")

**Termine** zeigt die nächsten Termine und offenen Umfragen aller deiner Gruppen. Dort erstellst du
dein persönliches **Kalender-Abo**: einen privaten Link, den dein Handy, Outlook oder Thunderbird
abonniert. Es zeigt die Termine aller deiner Gruppen (ab drei Monaten zurück; Terminumfragen, sobald
ein Datum festgelegt ist), die **Generalversammlungen**, zu denen du eingeladen bist, und die
**Anlässe**, für die du angemeldet bist, in deiner Sprache, und bleibt von selbst aktuell. Der Link
wird **nur einmal** angezeigt, beim Erstellen: kopiere ihn oder nimm *Im Kalender abonnieren*, und
behandle ihn wie ein Passwort. *Neuen Link erstellen* macht den alten ungültig; der Link gilt auch
nicht mehr, wenn dein Login deaktiviert wird.

![Termine](screenshots/de/28-dates.png "«Termine»: die nächsten Termine aller meiner Gruppen und das persönliche Kalender-Abo.")

Gruppen, Nachrichten und Termine sind einfache YAML-Dateien im Datenverzeichnis (`groups/<key>/`),
und jede Änderung ist ein Commit mit Autor·in, wie alles in Zäme.

## Anlässe

Mit dem Modul **Anlässe** (es braucht *Gruppen*; aus, bis eine Administratorin es einschaltet)
schreibt der Verein seine Anlässe aus: das Jahreskonzert, eine offene Probe, einen Kurs, das
Sommerfest. **Anlässe** in der Menüleiste (für den Vorstand unter *Verein*) zeigt allen Mitgliedern die kommenden Anlässe, auch jene nur für
Mitglieder; wer Anlässe führt, sieht auch die vergangenen.

![Anlässe](screenshots/de/40-events.png "«Anlässe»: die nächsten Anlässe mit freien Plätzen und das Formular für einen neuen Anlass.")

![Ein Anlass](screenshots/de/41-event.png "Ein Anlass: Anmeldungen mit CSV-Export, deine eigene Anmeldung, der Link für die öffentliche Anmeldung, Absagen und Löschen.")

![Öffentliche Anmeldung](screenshots/de/42-signup.png "Die öffentliche Anmeldeseite: Gäste melden sich ohne Login an und stimmen der Datenschutzerklärung zu.")

* Ein Anlass hat Titel, Datum, Beginn und Ende, Ort, Beschreibung und eine Anzahl **Plätze**
  (gezählt in Personen; 0 heisst unbegrenzt). Mit der **Warteliste** kommen weitere Anmeldungen auf
  die Warteliste und rücken der Reihe nach auf, sobald sich jemand abmeldet, weniger Personen anmeldet oder
  der Anlass mehr Plätze bekommt. Ein **Anmeldeschluss** schliesst die Liste auf Wunsch früher als zum Beginn.
* Jeder Anlass wird vom **Verein (Vorstand)** oder von einer **Gruppe** organisiert (*Organisiert
  von*); der Vorstand schreibt Anlässe für den Verein aus, die **Leitung einer Gruppe** für die
  Gruppen, die sie leitet. Beide sehen die **Anmeldeliste** (Name, E-Mail, Personen, Bemerkung,
  Status), entfernen eine Anmeldung und **exportieren die Liste als CSV** (für die Küche oder die
  Kasse).
* Die Seite des Anlasses zeigt den **öffentlichen Anmeldelink** für die Website, einen Flyer oder
  eine E-Mail.
* **Anlass absagen** behält den Anlass und seine Liste und kann die Absage allen Angemeldeten per
  E-Mail schicken; **Anlass löschen** entfernt ihn mit allen Anmeldungen (git behält die Geschichte).
* **Mitglieder** melden sich mit ihrem Login an (mit Anzahl Personen und Bemerkung), ändern die
  Anzahl oder melden sich auf der Seite des Anlasses wieder ab. Eine Anmeldung gilt für 1 bis 10
  Personen; wer mehr Plätze will, während andere auf der Warteliste stehen, wartet ebenfalls, bis er
  an der Reihe ist. Ihre Anmeldungen stehen in ihrem Kalender-Abo und in ihrem Datenexport.
* Ein **öffentlicher** Anlass hat zusätzlich eine Anmeldeseite **ohne Login** unter
  `/signup/<anlass>` (alle öffentlichen Anlässe: `/signup`): Gäste geben Name, E-Mail und Anzahl
  Personen an und bestätigen den Datenschutzhinweis. Sie ist geschützt wie die
  Online-Anmeldung: ein verstecktes Feld, das nur Bots ausfüllen, ein Formular, das einige
  Sekunden alt sein muss, und höchstens 10 Anmeldungen pro Adresse und Stunde. Mitglieder finden
  dort einen Link, um sich stattdessen mit ihrem Login anzumelden.
* Mit **E-Mail** bekommt jede Anmeldung eine Bestätigung (mit dem Anlass als Kalenderdatei) oder
  den Hinweis auf die Warteliste; auch das Nachrücken und eine Absage des Anlasses gehen per E-Mail
  raus. Die E-Mails an Gäste enthalten einen Link, mit dem sie sich selbst **abmelden**.
* **Datenschutz (DSG):** Die Anmeldungen von Nichtmitgliedern werden eine Anzahl Tage nach dem
  Anlass **automatisch gelöscht** (*Einstellungen*, Standard 30). Das erledigt der Worker; der
  Anlass behält nur, wie viele Anmeldungen es waren, und das Ereignisprotokoll hält die Löschung
  fest (ohne Namen). Anmeldungen von Mitgliedern bleiben beim Anlass, wie ihre Antworten auf
  Termine.

## Adressbücher

Mit dem Modul **Adressbücher** (es braucht *Gruppen*) hat jede Gruppe ein **Adressbuch** zum
Herunterladen als vCard-Datei (`.vcf`, vCard 4.0): auf dem Telefon, in Thunderbird oder Outlook
öffnen, und die Kontakte der Gruppe sind da. **Adressbücher** in der Menüleiste (für den Vorstand unter *Verein*) zeigt die Adressbücher, die
du herunterladen darfst; die Seite einer Gruppe verlinkt ihr eigenes.

![Adressbücher](screenshots/de/43-address-books.png "«Adressbücher»: ein vCard-Adressbuch pro Gruppe zum Herunterladen und wer deine eigenen Kontaktdaten sieht.")

![Kalender und Adressbücher](screenshots/de/44-dav.png "«Kalender und Adressbücher»: die Verbindung zu einem CalDAV/CardDAV-Server; das Passwort wird verschlüsselt gespeichert und nie mehr angezeigt.")

* **Wer sieht wen.** Der Vorstand (alle, die die Mitgliederliste sehen) erhält alle Mitglieder
  einer Gruppe mit Name, E-Mail, Telefon und Adresse und ein Adressbuch aller aktuellen
  Mitglieder. Andere Mitglieder einer Gruppe sehen nur, wer teilen will, und nur, was er oder sie
  gewählt hat.
* **Deine Wahl, auf der Seite *Adressbücher*** (*Wer sieht meine Kontaktdaten?*): *nur der
  Vorstand* (Standard), *meine Gruppen* (die Arbeitsgruppen, in denen du bist, und der Vorstand)
  oder *alle Mitglieder* (auch die automatischen Gruppen: alle Mitglieder, Kategorien), und welche
  Angaben: E-Mail, Telefon, Adresse. Wer teilt, hat E-Mail und Telefon schon angekreuzt, die
  Adresse nur, wenn du sie dazunimmst; mindestens eine Angabe muss angekreuzt sein. Nur du kannst
  sie ändern, der Vorstand nicht. Jede Änderung ist ein Commit.
* Adressbücher enthalten nur, was sie brauchen: nie Geburtsdatum, Notizen, IBAN oder Finanzielles.
  Wer austritt, verschwindet sofort aus allen Adressbüchern.
* Die Dateien entstehen aus der Mitgliederliste und sind nur zum Lesen: Korrekturen macht man in
  Zäme, so behält jede Änderung ihren Autor.
* Eine Gruppe kann eine **Verteileradresse** haben (der Teil vor dem @, z.B. `festkomitee`), die
  der Vorstand auf der Seite der Gruppe einträgt. Zäme stellt dorthin selbst keine Post zu: die
  Adresse geht mit den Mitgliedern der Gruppe an den Mailserver.

**Kalender und Adressbücher auf einem Server (CalDAV/CardDAV).** Statt Dateien herunterzuladen,
können die Adressbücher und die Kalender der Gruppen auf einen **CalDAV- und CardDAV-Server**
gehen, den dein Verein schon hat oder mag: Nextcloud, Radicale, Baïkal, Stalwart, mailbox.org oder
jeden anderen Standard-Server. Telefone (iOS, Android mit DAVx⁵) und Mailprogramme (Thunderbird,
Outlook mit Plugin) holen sie dann dort und bleiben aktuell. Eine Administratorin richtet das unter
**Verwaltung → Kalender und Adressbücher** ein (auch von der Seite *Adressbücher* aus verlinkt):

* **Adresse des Servers** (der Server oder dein Konto darauf, z.B.
  `https://cloud.example.ch/remote.php/dav`; eine eigene Adresse für Adressbücher nur, wenn dein
  Server eine hat), **Benutzername** und **Passwort**. Nimm ein **App-Passwort**, das nur für
  Zäme gilt (in Nextcloud: Einstellungen → Sicherheit): dein Hauptpasswort steht dann nie in Zäme,
  und du kannst den Zugang auf dem Server jederzeit widerrufen. Nur `https://`-Adressen.
* Das Passwort lässt sich **nur schreiben**: die Seite zeigt nur *gesetzt am …*, nie das Passwort.
  Zäme speichert es verschlüsselt, ausserhalb von git und der Datensicherung, und schreibt es nie
  ins Ereignisprotokoll oder in eine Fehlermeldung. Speichern oder Entfernen der Verbindung
  verlangt **dein eigenes Zäme-Passwort** (und den Code der Authenticator-App, wenn die
  Zwei-Faktor-Anmeldung eingeschaltet ist). Lässt du das Passwortfeld leer, bleibt das gespeicherte
  (nur bei gleichem Server und Benutzer). Hat sich der Schlüssel des Servers geändert (nach einem
  Umzug), bittet die Seite, das Passwort neu einzugeben.
* **Verbindung testen** läuft im Hintergrund: Zäme findet deine Kalender und Adressbücher selbst
  (die Standard-Suche) und zeigt sie an. Dann wählst du **pro Gruppe** ein bestehendes Adressbuch
  und einen Kalender, **Neu anlegen** oder *nicht abgleichen*; mit *für jede Gruppe anlegen*
  bekommt jede Gruppe ohne eigene Wahl ihre eigenen. Jede Sammlung gehört nur einer Gruppe (zwei
  Gruppen in einem Adressbuch würden sich gegenseitig überschreiben). Das Adressbuch *Alle Mitglieder (Vorstand)*
  hat alles; das einer Gruppe nur die Mitglieder, die ihre Angaben mit der Gruppe teilen (oben).
* Der **Kalender** einer Gruppe enthält ihre Termine ab einem Jahr zurück (Terminumfragen, sobald
  ein Datum festgelegt ist); der Kalender *Alle Mitglieder* enthält zusätzlich die
  Generalversammlungen, zu denen die Mitglieder eingeladen sind, und die Anlässe.
* **Nur in eine Richtung:** Zäme schreibt und hält aktuell, was es schreibt (kurz nach jeder
  Änderung und einmal am Tag vollständig). Was auf dem Server geändert oder gelöscht wird, stellt
  der nächste Abgleich wieder her; Korrekturen gehören in Zäme. Einträge, die Zäme nicht
  geschrieben hat, rührt es nie an, und wer austritt, verschwindet aus den Adressbüchern. Die
  Seite zeigt pro Gruppe, wie viele Einträge geschrieben sind, und allfällige Fehler.
* Zäme schreibt mit **einem Konto**. Wer die Sammlungen sehen darf, stellst du auf dem Server mit
  dessen Freigaben ein: *Alle Mitglieder (Vorstand)* nur für den Vorstand freigeben.
* *Abgleich eingeschaltet* unterbricht den Abgleich und nimmt ihn wieder auf, ohne die Verbindung
  zu entfernen. **Verbindung entfernen**: Zäme gleicht nicht mehr ab und vergisst das Passwort; was
  es geschrieben hat, bleibt auf dem Server. Einrichten und Entfernen der Verbindung stehen im
  Ereignisprotokoll (der Server, nie das Passwort).
* **Gehostet:** Stellt der Hosting-Dienst den Server, ist die Verbindung schon eingerichtet und
  nur zum Lesen sichtbar; die Gruppen wählst du trotzdem selbst.

**Für Betreiber.** Die Netzregeln bestimmst du als Betreiber: nur der Worker verbindet sich; nur https; Server im
privaten Netz oder auf demselben Rechner (ein Radicale im LAN) brauchen `dav.allow_private`,
unverschlüsseltes http `dav.allow_http`; keine Weiterleitungen auf andere Server. Statt über die
Seite setzen `ZAEME_DAV__URL`, `ZAEME_DAV__USERNAME`, `ZAEME_DAV__PASSWORD` oder der Hosting-Aufruf
`PUT /api/instance/dav` die Verbindung ([HOSTING.md](HOSTING.md)). `provider.kind: files` schreibt
denselben Zustand (Gruppen, Konten, Verteileradressen, Adressbücher, Kalender) stattdessen in
einen Ordner, für ein Skript des Betreibers; Administrator·innen sehen den letzten Abgleich auf der
Seite *Adressbücher* und können einen starten. Hintergrund:
[ARCHITECTURE.md](ARCHITECTURE.md).

## Generalversammlung

![Generalversammlung](screenshots/de/35-assembly.png "«Generalversammlung»: Traktanden, Präsenz, Abstimmungen und Wahlen nach Art. 67 ZGB sowie genehmigtes Protokoll in git.")

Die Generalversammlung ist das oberste Organ des Vereins (Art. 64 ZGB). Mit dem Modul
**Generalversammlung** bereitet der Vorstand sie unter **Verein → GV** vor:

* **Planen**: Titel, ordentlich oder ausserordentlich, Datum und Zeit, Ort und Hinweise für die
  Einladung. Eine neue Versammlung kann mit den üblichen Traktanden einer ordentlichen GV beginnen
  (Protokoll, Jahresbericht, Jahresrechnung und Revisionsbericht, Entlastung, Budget und Beiträge,
  Wahlen, Anträge, Verschiedenes). Traktanden (bis 40) sind *Information*, *Abstimmung* oder *Wahl*,
  lassen sich nach oben und unten verschieben und können einen Text haben, etwa den Wortlaut eines
  Antrags oder einer Statutenänderung; jede Abstimmung kann ihr eigenes Mehr haben. Mitglieder sehen
  eine Versammlung erst, wenn sie eingeladen sind; bis dann bleibt sie beim Vorstand.
* **Einladen**: *Muster der Einladung (PDF)* zeigt den Brief zuerst. Ein Klick lädt dann alle
  aktuellen Mitglieder ein (aktiv oder mit erklärtem Austritt: sie haben eine Stimme), per E-Mail an
  alle mit Adresse (mit dem Modul E-Mail, Kalenderdatei im Anhang, in der Sprache des Mitglieds).
  Die Einladung ist kein Rundschreiben: sie erreicht auch Mitglieder, die *Keine Rundschreiben per
  E-Mail* angekreuzt haben. Danach druckst du *Briefe für Mitglieder ohne E-Mail* oder *Briefe für
  alle*, sortiert nach Postleitzahl. Zäme prüft die **Einladungsfrist** (20 Tage, ausser die
  Einstellungen sagen anderes, 0–180) und lehnt eine verspätete Einladung ab. Jede Einladung, auch
  eine wiederholte, wird als eigenes Dokument abgelegt, genau wie versandt. Ändern Datum, Ort oder
  Traktanden danach, bittet Zäme dich, nochmals einzuladen.
* **Anmeldungen**: Mitglieder öffnen die Versammlung, lesen die Traktanden und antworten *Ich komme*
  oder *Entschuldigt*, auf Wunsch mit einer Bemerkung, bis zum Tag der Versammlung. Der Vorstand
  sieht die Antworten und wie viele erwartet werden. Nach der Einladung sehen die Mitglieder die
  nächste Versammlung auf ihrer **Übersicht** und in ihrem persönlichen **Kalender-Abo**; eine
  Absage erscheint dort ebenfalls.
* **Präsenzliste**: Nach der Einladung druckt *Präsenzliste zum Unterschreiben (PDF)* alle
  stimmberechtigten Mitglieder, nummeriert, mit Ort, Antwort und einer leeren **Spalte für die
  Unterschrift**, am Schluss Zeilen für die Zahl der Anwesenden und der Gäste – zum Auflegen am
  Eingang.
* **Präsenz**: Am Tag hakst du an, wer anwesend ist (die Anmeldungen sind vorausgefüllt), und
  zählst die Gäste ohne Stimmrecht.
* **Beschlüsse**: Für jede Abstimmung und Wahl trägst du Ja, Nein und Enthaltungen ein; mehr
  Stimmen als anwesende Stimmberechtigte lehnt Zäme ab. Zäme zeigt das Ergebnis nach dem Mehr:
  *Mehrheit der anwesenden Mitglieder* (Standard, Art. 67 ZGB: mehr als die Hälfte der Anwesenden
  muss Ja sagen, Enthaltungen zählen also wie Nein), *Mehrheit der abgegebenen Stimmen* (mehr Ja als
  Nein, Enthaltungen zählen nicht) oder *Zwei Drittel der abgegebenen Stimmen* (der Ja- und
  Nein-Stimmen). Ein anderes Ergebnis,
  etwa ein Stichentscheid, braucht einen Vermerk. Beschlossen werden kann nur über Traktanden, die
  in der Einladung standen (Art. 67 Abs. 3 ZGB); ein danach umbenanntes Traktandum gilt als neu,
  und nach einer Änderung von Datum oder Zeit lässt sich nichts erfassen, bis wieder eingeladen ist.
  Bis das Protokoll genehmigt ist, lässt sich ein Beschluss **ändern oder entfernen**; sobald
  Beschlüsse erfasst sind, lässt sich das Datum nicht mehr ändern.
* **Versammlung absagen**, solange kein Beschluss erfasst ist; die eingeladenen Mitglieder bekommen
  die Absage auf Wunsch per E-Mail. Eine abgesagte Versammlung bleibt mit ihren Einladungen in der
  Liste.
* **Protokoll**: Zäme bereitet einen Entwurf mit Präsenz und allen Beschlüssen vor; du ergänzt
  Vorsitz, Protokollführung und die Diskussion. Beim Genehmigen trägst du das Datum der Genehmigung
  ein (durch den Vorstand oder die nächste Versammlung, wie es eure Statuten sagen). Sobald das
  Protokoll **genehmigt** ist, ist die Versammlung abgeschlossen und lässt sich nicht mehr ändern.

Mitglieder sehen die Einladungen, die Traktanden, die Beschlüsse und das genehmigte Protokoll (auch
als PDF); der Entwurf bleibt beim Vorstand. Einladung und Protokoll sind Markdown-Dateien unter
`documents/<Jahr>/assembly/`, die Versammlung selbst `assembly/<id>.yaml`, jede Änderung ein Commit.

## Spesen

![Spesen](screenshots/de/36-expenses.png "«Spesen»: eingereichte und genehmigte Spesenabrechnungen mit Belegen, bereit für den Export als ISO-20022-Zahlungsdatei pain.001.")

Mit dem Modul **Spesen** findet jedes Mitglied **Spesen** im Menü: Datum, Betrag, wofür und die
Quittung (ein PDF oder ein Handyfoto, das wie jeder Beleg verkleinert wird). Mitglieder sehen nur
ihre eigenen Spesen, mit dem Stand (*eingereicht*, *genehmigt*, *bezahlt*, *abgelehnt* mit Grund,
*zurückgezogen*). Für die Auszahlung trägt das Mitglied seine **IBAN** unter *Meine Daten* ein; Zäme prüft sie.
Solange die Spesen nicht entschieden sind, kann das Mitglied sie **zurückziehen** (ein Tippfehler,
eine Quittung, die anderswo hingehört); gebucht wird nichts, die Spesenabrechnung behält ihre
Nummer und bleibt als *zurückgezogen* abgelegt.

Neue Spesen erscheinen auf der **Übersicht** von Kassier/in in der Karte *Offene Spesen* (die zu
prüfenden mit Link und die genehmigten, die noch auszuzahlen sind). Mit dem Modul E-Mail bekommen
Kassier/innen zusätzlich eine kurze **E-Mail** mit dem Link zur Spesenabrechnung (in ihrer eigenen
Sprache; hat kein Login mit der Rolle Kassier/in eine E-Mail-Adresse, geht sie an die Adresse des Vereins).

Kassier/in öffnet *Buchhaltung → Spesen* (Vorstand und Revision können mitlesen):

* **Genehmigen**: Aufwandkonto, Buchungsdatum und, wenn es Projekte gibt, das Projekt wählen.
  Zäme bucht *Aufwand an Verbindlichkeiten
  gegenüber dem Mitglied* (`Liabilities:2000-…:<Mitglied-Nr.>`), mit der Quittung als Beleg der
  Buchung. Bis zur Auszahlung steht der Betrag als Verbindlichkeit in der Bilanz.
* **Ablehnen** mit einem Grund, den das Mitglied sieht. Gebucht wird nichts; die Quittung bleibt
  abgelegt.
* **Zahlungsdatei**: ein Klick lädt eine **pain.001**-Datei (ISO 20022, Swiss Payment Standards)
  herunter, mit allen genehmigten, nicht bezahlten Spesen, deren Mitglied eine IBAN hat, belastet
  dem Vereinskonto (nicht der QR-IBAN). Im E-Banking hochladen und die Zahlungen dort freigeben;
  Zäme zahlt selbst nichts. Die Datei verlangt von der Bank eine Buchung pro Spesenabrechnung,
  damit jede Zahlung einzeln im Kontoauszug steht. Du wählst die **Belastung von IBAN** (angeboten:
  die IBAN des Vereins und jene, die sich der Bankimport gemerkt hat; eine QR-IBAN wird abgelehnt,
  denn sie kann nur empfangen) und das **Ausführungsdatum** (heute oder später). Genehmigte Spesen,
  deren Mitglied keine IBAN hat, werden aufgelistet und bleiben ausserhalb der Datei. Die Datei
  braucht die Adresse des Vereins und ein Länderkürzel mit zwei Buchstaben (CH) in den
  *Einstellungen* und geht in CHF oder EUR.
* **Auszahlungen buchen**, sobald die Bank sie ausgeführt hat: mit dem Modul Bankimport einfach
  den Kontoauszug importieren; Zäme erkennt jede Zahlung an der Spesennummer (oder an Betrag und
  IBAN) und bucht sie. Oder von Hand: Spesen ankreuzen, Bankkonto und Datum wählen. Eine Buchung
  pro Spesenabrechnung; sie ist dann *bezahlt*.

Wie bei Rechnungen ergibt sich der Stand aus den Buchungen: ein Storno der Auszahlung macht die
Spesen wieder offen. Ein Storno der Genehmigung storniert sie, aber nur, solange sie nicht bezahlt
sind: bei schon ausbezahlten Spesen zuerst die Auszahlung stornieren. Eigene Spesen darf Kassier/in
selbst genehmigen und auszahlen (oft führt eine Person die Kasse allein); für die Revision sind sie
dann in der Liste und auf der Spesenabrechnung als *selbst genehmigt* bzw. *selbst ausbezahlt*
markiert. Kassier/in kann Spesen auch für ein Mitglied erfassen. Gespeichert werden die Spesen als
`expenses/<Nummer>.yaml`, die Quittungen unter `documents/<Jahr>/expenses/`.

### Arbeit abrechnen, externe Personen

Unter *Spesen* wählt man, was man abrechnet: **Spesen** (Geld ausgelegt, mit Quittung) oder
**Arbeit**: Datum, welche Arbeit, die **Stunden** und ein **Stundenansatz** (der Betrag ist dann
Stunden × Ansatz) oder direkt ein Betrag. Eine eigene Rechnung (PDF oder Foto) kann man anhängen;
ohne sie macht Zäme aus den Angaben einen **Arbeitsrapport** als PDF, der der Beleg der Buchung
ist (Art. 957a OR). Die Abrechnung geht den gleichen Weg wie Spesen: genehmigen (Aufwandkonto
frei wählbar, z. B. Honorare), Zahlungsdatei, Auszahlung. Im Text der Buchung und der Zahlung
steht *Arbeit* statt *Spesen*.

Wer abrechnet, sagt, ob er oder sie **selbständig erwerbend** ist (bei der AHV angemeldet). Ist
das nicht so, zeigt Zäme Kassier/in vor dem Genehmigen einen Hinweis: die Bezahlung ist dann Lohn.
Bis CHF 2'500 im Jahr werden AHV-Beiträge nur auf Wunsch der Person abgerechnet; darüber gehört
sie in die Lohnbuchhaltung (Modul *Anstellungen & Löhne*). Die Grenze gilt nicht für Vereine mit
Tanz- oder Theaterproduktionen, Orchestern oder Schulen im künstlerischen Bereich. Neben dem Hinweis
steht, was die Person im gleichen Jahr schon für Arbeit abgerechnet hat.

**Externe Personen.** Wer für den Verein arbeitet, ihm Geld geliehen hat oder sonst Geld von ihm
bekommt, ohne Mitglied zu sein, erfasst der Vorstand als Mitgliederdatensatz mit dem Status
**Extern (kein Mitglied)** und gibt ihm wie jedem Mitglied ein Login. Externe Personen sehen
*Meine Daten* (mit der IBAN für die Auszahlung) und *Spesen* und rechnen dort Spesen und Arbeit
ab. Sie zählen nicht als Mitglieder: keine Beitragsrechnung, keine Generalversammlung (weder
Einladung noch Traktanden oder Protokoll), keine Dokumente für Mitglieder (nur die geltenden
Statuten), keine Rundschreiben (ausser mit dem Filter *Extern*), nicht in den automatischen Gruppen
*Alle Mitglieder* und der Kategorien. In der Mitgliederliste erscheinen sie mit dem Filter *Extern*
oder *Alle*. In andere Gruppen kann der Vorstand sie aufnehmen, und wer extern ist und die Rolle
Vorstand hat (ein Vorstandsmitglied, das nicht Vereinsmitglied ist), ist in der Gruppe *Vorstand*. Endet die Zusammenarbeit, trägt der Vorstand das **Austrittsdatum** ein; ab dann
zählt die Aufbewahrungsfrist wie bei ehemaligen Mitgliedern.

## Spenden

![Spenden](screenshots/de/37-donations.png "«Spenden»: Jahresübersicht pro Spender/in (Mitglieder und externe Spender/innen), Buchungsformular und Spendenbestätigungen als PDF.")

Mit dem Modul **Spenden** zeigt *Buchhaltung → Spenden* die Spenden eines Kalenderjahres (des
Steuerjahres) pro Spender/in und jede Spende einzeln.

* **Spende buchen**: Spender/in, Datum, Betrag, das Konto, auf dem das Geld eingegangen ist, und
  das Ertragskonto wählen (vorgeschlagen: *3100 Spenden und Gönnerbeiträge*), wenn du willst mit
  Text und Projekt. Jede Spende ist eine gewöhnliche Buchung, als Spende gekennzeichnet; eine
  falsche stornierst du beim Beleg, dann zählt sie nicht mehr.
* **Spender/innen** sind Mitglieder oder **externe Spender/innen**: Personen oder Organisationen,
  die nicht Mitglied sind, erfasst unter *Spender/innen* mit Name und Adresse
  (`donors/D0001.yaml`). Diese Angaben sieht, wer die Mitgliederliste sehen darf (Vorstand,
  Kassier/in, Administrator/in), nicht die Revisor/innen und nicht die Mitglieder; die
  Revisor/innen sehen die Spenden mit Namen und Beträgen und können die ausgestellten Bestätigungen drucken (als Belege, wie Rechnungen). Ist die Aufbewahrungsfrist aus den
  Einstellungen seit der letzten Spende abgelaufen, können die Angaben einer externen Spenderin
  gelöscht werden; die Buchungen behalten den Namen, wie es die Buchführung verlangt.
* **Spendenbestätigung** (in Deutschland *Zuwendungsbestätigung* genannt): ein PDF-Brief pro
  Spender/in und Jahr mit allen Spenden, dem Total, dem Hinweis, dass sie ohne Gegenleistung
  erfolgten, und dem **Text zur Steuerbefreiung** aus den Einstellungen, unterschrieben von der
  dort genannten Person. Ohne diesen Text ist der Brief nur ein Dank: abziehbar sind Spenden nur an
  Vereine, die die kantonale Steuerverwaltung von der Steuerpflicht befreit hat.
* **Ausstellen**: eine Bestätigung geht an die Steuerverwaltung, also steht ihre Nummer immer für
  denselben Brief. *Bestätigungen ausstellen* gibt allen Spender/innen des Jahres ohne Bestätigung
  (oder mit einer veralteten) eine nummerierte Bestätigung (`2026-D0001`) mit dem Datum, das du
  wählst; mit einem Mindestbetrag fallen kleine Spenden weg (viele Kantone lassen den Abzug erst ab
  CHF 100 im Jahr zu). Der Worker legt jedes PDF **einmal** als Beleg unter
  `documents/<Jahr>/donations/` ab, und ein erneuter Druck gibt immer diese Datei. Solange eine
  Bestätigung nicht ausgestellt ist, gibt ihr Link einen **Entwurf**, als solcher gekennzeichnet und
  ohne Nummer. Einzelne Spender/innen stellst du in ihrer Zeile oder auf ihrer Seite aus.
* **Korrekturen**: eine Spende, die nach dem Ausstellen storniert oder dazugebucht wird, macht die
  Bestätigung **veraltet** (gedruckt wird sie weiter so, wie sie hinausging). *Neu ausstellen* gibt
  eine neue Nummer (`2026-D0001-2`), die die alte **ersetzt**; beide bleiben in der Liste der
  ausgestellten Bestätigungen mit ihrem Stand (gültig, veraltet, ersetzt durch …, widerrufen), jede
  mit ihrem PDF. Sind alle Spenden des Jahres storniert, **widerruft** erneutes Ausstellen die
  Bestätigung: sie ist als widerrufen markiert (das archivierte PDF bleibt, wie es hinausging), ihr
  Link bietet sie nicht mehr an, und du gibst der Spenderin Bescheid. Die Seite der Spenderin zeigt
  ein solches Jahr als *alle storniert* mit einer eigenen Schaltfläche **Widerrufen**. Bleibt eine Bestätigung
  veraltet, weil das neue Total unter dem Mindestbetrag liegt, nennt die Meldung sie; widerrufen
  wird sie nicht.
* **Sammeldruck**: nach dem Ausstellen öffnet *Neu ausgestellte Bestätigungen öffnen* diese in
  einem PDF mit Deckblatt, sortiert nach Postleitzahl; *Alle ausgestellten Bestätigungen drucken*
  gibt alle gültigen Bestätigungen des Jahres (veraltete stellst du zuerst neu aus).
* Mitglieder, die gespendet haben, finden ihre **eigenen Bestätigungen** unter *Meine Daten* (die
  ausgestellte, sonst einen Entwurf); die Seite des Mitglieds verlinkt seine Spenden. Die Spenden
  und die ausgestellten Bestätigungen gehören zum Datenexport des Mitglieds.

### Unterstützer/innen

Unter *Spenden → Unterstützer/innen* legt Kassier/in **Stufen** fest: Schlüssel, Bezeichnung,
Mindestbetrag, Zeitraum in Monaten (Standard 12) und wahlweise ein **Projekt**. Eine Stufe hat,
wer im Zeitraum mindestens den Betrag gespendet hat; mit Projekt zählen nur Spenden auf dieses
Projekt, zum Beispiel für eine Arbeitsgruppe. Zäme rechnet die Stufe aus den Spendenbuchungen (eine
stornierte Spende zählt nicht) und zeigt, wer welche Stufe hat und **bis wann** sie gilt, wenn
nicht wieder gespendet wird. Die Stufe steht auch auf der Seite der Spenderin oder des Spenders.

Andere Systeme des Vereins lesen dieselbe Liste mit einem **API-Token** (Bereich *Buchhaltung
lesen*, Modul *API-Tokens*): `GET /api/donations/supporters` gibt pro Spender/in Name,
Organisation, Stufe, gezählten Betrag und den letzten Tag, an dem sie gilt; die E-Mail-Adresse nur,
wenn das Token auch *Mitgliederliste sehen* darf (wie die Adressen der Spender/innen). So kann zum Beispiel die Website
oder Plattform einer Arbeitsgruppe einer Organisation, die gespendet hat, den Status
*Unterstützer/in* und was dazugehört freischalten. Zäme selbst schickt nichts nach aussen.

## TWINT

Mit dem Modul **TWINT** zeigt Zäme die TWINT-Codes des Vereins dort, wo bezahlt wird, und bucht,
was über sie hereinkommt. Zäme erstellt keine TWINT-Codes selbst: TWINT hat dafür keine öffentliche
Schnittstelle. Den **QR-Code (Sticker)** oder **Zahlungslink** erstellt der Verein kostenlos im
TWINT-Portal oder mit dem TWINT-Angebot für Vereine (er zahlt pro Zahlung eine Gebühr, rund 1,3 %),
am besten **einen pro Zweck**: Kuchenverkauf, Sommerfest, Spenden, eine Arbeitsgruppe.

* **Code erfassen** (*Buchhaltung → TWINT*): Name, Zahlungslink (Zäme zeichnet daraus den QR-Code)
  oder das Bild bzw. PDF von TWINT, wahlweise eine **Gruppe** oder ein **Anlass**, das
  **Ertragskonto** (vorgeschlagen: Erträge Anlässe für einen Anlass, sonst Spenden) und ein
  **Projekt**. Konto und Projekt legt Kassier/in fest.
* **Gruppen und Anlässe**: Die Leitung einer Gruppe und wer einen Anlass organisiert, fügt auf
  dessen Seite selbst einen Code hinzu (ohne Konto und Projekt zu wählen). Die Mitglieder der
  Gruppe sehen ihn dort, ein Anlass zeigt ihn allen Logins und, wenn er öffentlich ist, auch auf
  der öffentlichen Anmeldeseite.
* **Plakat**: *Zum Ausdrucken (PDF)* gibt eine A4-Seite mit Vereinsname, Name des Codes und
  grossem QR-Code für den Stand oder die Kasse. Auf dem Handy führt *Mit TWINT bezahlen* direkt
  in die App.
* **Auszahlung buchen** (*TWINT-Auszahlungen*): TWINT zahlt wöchentlich (oder täglich) einen
  Sammelbetrag aus, die Gebühren schon abgezogen; die Aufteilung steht in der Abrechnung im
  TWINT-Portal. Kassier/in trägt pro Code den **Bruttobetrag** und die **Gebühr** ein und lädt die
  Abrechnung als Beleg hoch. Zäme bucht pro Code *1090 TWINT (Durchlaufkonto) und 6900
  Finanzaufwand an Ertragskonto*, mit dem Projekt des Codes; das Durchlaufkonto wird beim ersten Mal
  angelegt. Der **Bankimport** schlägt für die Gutschrift von TWINT dasselbe Durchlaufkonto vor;
  danach steht es wieder auf null (*Noch nicht auf der Bank* zeigt den Rest).
* Ein Code, der nicht mehr gebraucht wird, wird **archiviert**, nicht gelöscht: seine Buchungen
  verweisen auf ihn. Gespeichert sind die Codes als `twint/<Nummer>.yaml`, ihre Bilder unter
  `twint/images/`, die Abrechnungen unter `documents/<Jahr>/twint/`.

## Anstellungen und Löhne

![Anstellungen & Löhne](screenshots/de/45-employment.png "«Anstellungen & Löhne»: die Anstellungen, offene Entwürfe und Auszahlungen und die Fristen für Lohnmeldung und Lohnausweise.")

![Eine Lohnabrechnung](screenshots/de/46-payslip.png "Eine Lohnabrechnung: Bruttolohn, Abzüge AHV/IV/EO und ALV, Nettolohn, die Beiträge des Vereins und das Korrigieren einer ausbezahlten Abrechnung.")

![Das Lohnjahr](screenshots/de/47-employment-year.png "Das Jahr: die Zahlen pro Person für die Lohnmeldung an die Ausgleichskasse (PDF, CSV) und die Lohnausweise.")

Viele Vereine bezahlen einige Personen mit wenig Geld: die Dirigentin, einen Trainer, die Person,
die das Vereinslokal reinigt. Mit dem Modul **Anstellungen & Löhne** (aus, bis eine Administratorin
es einschaltet, auch in älteren Datenverzeichnissen) führt die Kasse diese Löhne in Zäme, mit den
Schweizer Regeln, die in Tabellen am häufigsten schiefgehen. Menü **Finanzen → Löhne** (Kassier/in,
Revisor/in, Administrator/in; der übrige Vorstand sieht nur die Buchungen im Journal, mit Name und
Total):

* **Die Seiten**: *Löhne* hat vier Reiter: **Anstellungen** (die Liste, *Anstellung erfassen*),
  **Lohnlauf und Auszahlung**, **Jahr, Lohnmeldung, Lohnausweise** und **Einstellungen und Sätze**.
  Die Übersicht zeigt auch die offenen Entwürfe, die gebuchten, noch nicht ausbezahlten
  Lohnabrechnungen (mit ihrem Total) und die **Fristen**: die Lohnmeldung an die Ausgleichskasse
  bis 30. Januar, die Lohnausweise an die Angestellten bis 31. Januar. Ein neuer Arbeitgeber meldet
  sich innert 30 Tagen nach der ersten Anstellung bei einer Ausgleichskasse an.
* **Ist das eine Anstellung?** Vor einer neuen Anstellung drei Fragen: nur echte Kosten oder
  Pauschalspesen in den üblichen Grenzen sind Spesen (Spesenabrechnung oder gewöhnliche Buchung);
  eine selbständige Musikerin für ein einzelnes Konzert stellt Rechnung; alles andere, was für die
  Arbeit bezahlt wird, ist AHV-Lohn, auch wenn es «Entschädigung» oder «Honorar» heisst.
* **Einstellungen und Sätze → Verein als Arbeitgeber** (Kassier/in, Administrator/in): die Art des
  Vereins (**Kultur**, **Sport** oder andere: sie entscheidet über die Regeln für geringfügige Löhne
  und das UVG im Sport), das Abrechnungsverfahren (**ordentlich** oder **vereinfacht**), die
  Ausgleichskasse und eure Abrechnungsnummer dort, der Kanton, die Familienausgleichskasse, der
  Unfallversicherer und die Police, die Pensionskasse (leer: niemand im BVG), wer den Lohnausweis
  unterschreibt (Feld I), das Spesenreglement (Feld 15), das **Lohnkonto** (Standard 5000) und ob
  **der Verein die NBU-Prämie bezahlt** (sonst wird sie vom Lohn abgezogen).
* **Sätze pro Jahr** (`employment/rates/<Jahr>.yaml`, auf derselben Seite) starten mit den
  mitgelieferten Werten, jeder mit seiner Quelle (Merkblätter 2.01, 2.04, 2.07, die Beträge des
  Bundesrats für 2027); die Kasse trägt ein, was Ausgleichskasse und Unfallversicherer festlegen
  (FAK, Verwaltungskosten, BU, NBU). Für ein Jahr ohne mitgelieferte Werte gelten die des Vorjahres,
  mit dem Hinweis, sie zu prüfen. *Standard wiederherstellen* holt die mitgelieferten Werte zurück,
  behält aber die der Kasse und des Versicherers. Eine gebuchte Abrechnung behält ihre Sätze.
* **Anstellungen** von Mitgliedern oder externen Personen (`employment/people/P0001.yaml` mit Name,
  Adresse, Geburtsdatum und IBAN): Funktion, Beginn und Ende, Lohn pro Monat, pro Stunde (mit
  Ferienentschädigung auf eigener Zeile, auf Wunsch), pro Einsatz oder als Jahrespauschale, Stunden
  pro Woche, AHV-Nummer, die IBAN für den Lohn (leer: die der Person), BVG-Beträge der Pensionskasse,
  ein Projekt. Weitere Felder: die **erwarteten Stunden oder Einsätze pro Jahr** (mit dem Ansatz
  ergeben sie den erwarteten Jahreslohn, der über die Regeln für geringfügige Löhne und das BVG
  entscheidet), der Tag, an dem das **Referenzalter** erreicht ist, wenn es nicht der 65. Geburtstag
  ist (Frauen der Übergangsjahrgänge mit AHV 21), *Verzichtet ab Referenzalter auf den Freibetrag*,
  *Quellensteuerpflichtig (ordentliches Verfahren)*, die Felder **F** (unentgeltliche Beförderung)
  und **G** (Kantinenverpflegung) des Lohnausweises, **Schriftlich informiert am** (Art. 330b OR)
  und eine interne Notiz. AHV-Nummer und Lohn-IBAN stehen in der Anstellung, nicht in der
  Mitgliederdatei, die der Vorstand liest; die Person einer Anstellung ändert nie. Ändern Funktion,
  Lohn, Stunden oder Beginn und Ende, erinnert Zäme daran, der Person die neuen Bedingungen
  schriftlich zu geben und das Datum einzutragen. **Stunden und Einsätze** werden pro Anstellung und
  Tag erfasst.
* **Lohnlauf** (*Lohnlauf und Auszahlung*): Monat und Auszahlungsdatum wählen (leer: der letzte Tag
  des Monats); *Entwürfe erstellen* macht einen Entwurf pro laufende Anstellung: der Monatslohn, die
  Stunden oder Einsätze des Monats, eine Jahrespauschale im Dezember oder im Monat, in dem die
  Anstellung endet. Eine Anstellung, die für diesen Monat schon eine Abrechnung oder keine Stunden
  oder Einsätze hat, wird übersprungen und genannt. Eine einzelne Abrechnung entsteht auf der Seite
  der Anstellung (*Lohnabrechnung erstellen*). Jeder Entwurf zeigt seine Berechnung und seine
  Warnungen und lässt sich Zeile für Zeile ändern (Zeitraum, Auszahlungsdatum, Lohn,
  Ferienentschädigung, Sitzungsgeld, unregelmässige und andere Leistungen, Spesen, Quellensteuer),
  dann *Speichern und neu rechnen*; *PDF (Entwurf)* zeigt ihn, *Verwerfen* wirft ihn weg. Entwürfe
  einzeln buchen (*Speichern und buchen*) oder zusammen (*Gewählte buchen*; ein Entwurf, der nicht
  gebucht werden darf, ist nicht angekreuzt). Eine Abrechnung bekommt die nächste Nummer
  (`L2026-0001`) erst beim Buchen, die Nummern haben also keine Lücken. Der Zeitraum darf im Vorjahr
  liegen (Dezember im Januar bezahlt): die Abrechnung zählt für das Jahr der Auszahlung, mit dem
  Hinweis, das mit der Ausgleichskasse zu klären.
* **Die Berechnung** folgt den Regeln für Vereine, jeder Betrag auf 5 Rappen gerundet: AHV/IV/EO und
  ALV (ALV bis zum Höchstlohn) ab 1. Januar nach dem 17. Geburtstag; ab dem Monat nach dem
  Referenzalter (dem 65. Geburtstag oder dem Datum in der Anstellung) keine ALV und der Freibetrag
  von CHF 1'400 im Monat, seit Jahresbeginn gezählt (ausser die Person verzichtet); **geringfügige
  Löhne** bis CHF 2'500 im Jahr ohne Beiträge, ausser die Person verlangt sie oder es ist mehr zu
  erwarten, und die Abrechnung, die das Jahr darüber bringt, macht das ganze Jahr beitragspflichtig
  und rechnet die früheren Beiträge nach (ein Häkchen im Entwurf lässt **den Verein den Anteil der
  Person an der Nachzahlung übernehmen**); nie für **Kulturvereine** (Chöre, Orchester, Theater,
  Tanz, Museen): dort sind Beiträge ab dem ersten Franken geschuldet; NBU ab 8 Stunden pro Woche;
  FAK, Verwaltungskosten und BU vom Arbeitgeber; BVG als feste Beträge; 5 % Quellensteuer im
  **vereinfachten Verfahren**. Auf einem geringfügigen Lohn werden keine UVG-Prämien berechnet;
  versichert ist die Person trotzdem.
* **Beiträge auf geringfügigem Lohn**: Verlangt die Person sie, wird das auf der Seite der
  Anstellung mit dem Datum vermerkt (ein formloses Verlangen genügt); die Beiträge gelten ab diesem
  Tag, nicht rückwirkend, und der Vermerk lässt sich nicht rückgängig machen.
* **Warnungen** in jedem Entwurf und jeder Abrechnung (und in der Liste der Entwürfe des
  Lohnlaufs): Jahr über CHF 2'500, BVG-Eintrittsschwelle, Grenzen des vereinfachten Verfahrens,
  UVG-Grenze im Sport, möglicher Anspruch auf Familienzulagen, ordentliche Quellensteuer, keine IBAN
  für die Auszahlung, eine **negative Auszahlung** (die Person schuldet dem Verein den Betrag: die
  Rückzahlung als Zahlung buchen), ein Zeitraum im Vorjahr, Hinweise für Personen unter 18, nach dem
  Referenzalter und in Kulturvereinen, die Angaben nach Art. 330b OR nicht innert eines Monats. Die
  Übersicht und die Startseite zeigen die allgemeinen: kein Unfallversicherer, Kulturverein, Sätze
  fehlen (als 0 gerechnet) oder vom Vorjahr übernommen, ein Geburtsdatum oder eine AHV-Nummer fehlt.
  Ein fehlendes **Geburtsdatum verhindert** das Buchen: die Altersregeln brauchen es.
* **Buchungen**: eine Buchung pro Abrechnung (*Lohn, Sozialversicherungsaufwand / Sozialversicherungen,
  Unfallversicherung, Pensionskasse, Quellensteuer und was der Person geschuldet ist*,
  `Liabilities:2000-…:<Person>`); die Konten 5700, 5800, 2270, 2271, 2272 und 2279 werden beim ersten
  Gebrauch eröffnet. Die Buchungen haben keinen Beleg angehängt, das Journal zeigt also nie die
  Aufschlüsselung. Bezahlst du eine Rechnung der Ausgleichskasse (AHV/IV/EO, ALV, FAK), des
  Unfallversicherers, der Pensionskasse oder die Quellensteuer, buchst du sie unter *Lohnlauf und
  Auszahlung → Rechnung der Ausgleichskasse oder Versicherung bezahlt* (Betrag, Geldkonto, Datum und
  ein Text wie *Akontorechnung 1. Quartal*); sie senkt die passende Verbindlichkeit.
* **Auszahlung** wie bei den Spesen: eine **pain.001**-Datei mit jeder gebuchten, nicht bezahlten
  Abrechnung (die Nummer ist die End-to-End-Referenz); Abrechnungen ohne IBAN stehen separat und
  bleiben ausserhalb der Datei, und das Ausführungsdatum darf nicht in der Vergangenheit liegen. Der
  **Bankimport** erkennt die Auszahlungen an dieser Nummer oder an Betrag und IBAN; oder du buchst
  sie von Hand, auch einzeln auf der Seite der Abrechnung (*Auszahlung buchen*).
* **Korrekturen**: eine gebuchte Abrechnung wird nie geändert. Noch nicht bezahlt: *Korrigieren*
  storniert die Buchung und öffnet einen neuen Entwurf. Schon bezahlt: eine Korrekturabrechnung mit
  den alten Zeilen negativ und den richtigen; ausbezahlt wird die Differenz (die Buchung einer
  bezahlten Abrechnung lässt sich im Journal erst stornieren, wenn ihre Auszahlung storniert ist).
  Eine Korrektur gibt die Beiträge auf dem weggenommenen Betrag zurück (AHV, ALV und UVG nur bis auf
  das, was das Jahr noch schuldet, die Höchstgrenzen eingerechnet) und bucht kein BVG mehr: die
  Monatsbeträge der Pensionskasse sind mit der Abrechnung gebucht. Liegt das Jahr nach abgerechneten
  Beiträgen wieder bei oder unter CHF 2'500, bleibt es beitragspflichtig, mit dem Hinweis, dass die
  Ausgleichskasse entscheidet.
* **Lohnabrechnung als PDF** in der Sprache der Person (die schriftliche Abrechnung nach Art. 323b
  OR), vom Worker einmal als Beleg unter `documents/<Jahr>/employment/` archiviert.
* **Das Jahr**: eine Übersicht pro Person, die **Lohnmeldung** an die Ausgleichskasse (PDF und CSV,
  in der Reihenfolge, die die Kassen verlangen; geringfügige Löhne separat) mit *Als eingereicht
  vermerken*, und die Angaben jedes **Lohnausweises** (Formular 11) in der Reihenfolge der Felder,
  zum Übertragen auf das Formular oder in den ausfüllbaren Lohnausweis der ESTV. Die Angaben gibt es
  auch als PDF pro Anstellung und Jahr (in der Sprache der Person, auch von der Seite der
  Anstellung aus). Wer mehrere Anstellungen hat, bekommt ein Blatt pro Anstellung, vermerkt mit
  *Einer von n Lohnausweisen*; das Spesenreglement kommt in Feld 15; in den Kantonen BS, BE, FR, JU,
  NE, SO, VD und VS erinnert das Blatt daran, dass der Kanton eine Kopie will. Das Blatt ist nicht
  der Lohnausweis selbst.
* **Angestellte mit Login** finden ihre Lohnabrechnungen und Lohnausweis-Angaben unter *Meine Daten*
  und die neueste Abrechnung auf der Übersicht (*Mein Lohn*). Kassier/in, Revisor/in und
  Administrator/in sehen dort eine Karte **Löhne** mit den wichtigsten Warnungen, den Entwürfen und
  den noch nicht ausbezahlten Löhnen. Externe Personen haben kein Login; sie bekommen Papier oder das
  PDF.
* **Datenschutz und Aufbewahrung**: kein API-Token liest Lohndaten. Die Auskunft eines Mitglieds
  (Art. 25 DSG) enthält seine Anstellungen, Abrechnungen und Einträge, auch wenn das Modul aus ist.
  Die Daten einer externen Person sind eine JSON-Datei, die die Kasse nur über die Adresse
  `/api/employment/people/P0001/export` holen kann; einen Knopf dafür hat die App nicht, und die
  Angaben einer externen Person lassen sich in der App nicht ändern oder löschen. Lohndaten
  bleiben bis zum 31. Dezember des zehnten Jahres nach der letzten Abrechnung (Art. 958f OR): bis
  dann, und solange eine Anstellung noch läuft, lässt sich die Person nicht löschen. Die Buchungen
  bleiben ohnehin. Wer *Daten & Backup* darf, lädt das ganze Datenverzeichnis herunter, Lohndaten
  inklusive.

Nicht im Modul: Übermittlung mit ELM/Swissdec, ordentliche Quellensteuer nach kantonalen Tarifen
(nur eine Zeile von Hand mit Warnung), BVG-Berechnung, Krankentaggeld und Auszahlung von
Familienzulagen, das amtliche Layout des Formulars 11. Für mehr als einige Angestellte ist ein
Lohnprogramm oder eine Treuhand die bessere Wahl.

## Dokumente

Mit dem Modul **Dokumente** hat der Verein Statuten, Reglemente, Protokolle, Jahresberichte und
weitere Dokumente an einem Ort (*Dokumente* in der Menüleiste, für den Vorstand unter *Verein*). Jedes Dokument hat eine Nummer (`DOK0001`),
einen Titel, eine Art (Statuten, Reglement, Protokoll, Jahresbericht, Weiteres), ein Datum
(beschlossen, Sitzung) und eine Sichtbarkeit: **nur Vorstand** oder **alle Mitglieder**.

![Dokumente](screenshots/de/39-documents.png "«Dokumente»: Statuten, Reglemente und Protokolle mit ihren Versionen, für den Vorstand oder für alle Mitglieder.")

* **Ablegen**: Der Vorstand legt ein Dokument mit seiner ersten Datei und auf Wunsch einer
  Bemerkung wie *beschlossen an der GV* ab. Angenommen werden PDF, ODT/ODS/ODP, DOCX/XLSX/PPTX,
  DOC/XLS, TXT, Markdown, PNG und JPG, bis 15 MB. PDFs, Bilder und TXT-Dateien öffnen sich im
  Browser, die anderen werden heruntergeladen.
* Die Liste lässt sich nach Titel oder Dateiname durchsuchen und nach Art und nach archiviert oder
  nicht filtern. Titel, Art, Datum und **Sichtbarkeit** eines Dokuments ändert der Vorstand später
  auf seiner Seite (zum Beispiel, um ein genehmigtes Protokoll allen Mitgliedern zu zeigen).
* **Neue Fassungen** behalten die alten: Auf der Seite des Dokuments *Neue Fassung hochladen* (mit
  neuem Datum, etwa für revidierte Statuten). Jede Fassung bleibt mit Datum, Datei, wer sie wann
  hochgeladen hat in der Liste und lässt sich weiterhin öffnen; jedes Hochladen ist auch ein Commit
  im Datenverzeichnis (der Vorstand sieht sie als Änderungsprotokoll auf der Seite).
* **Mitglieder** sehen die Dokumente für alle Mitglieder mit ihren früheren Fassungen.
  Vorstandsdokumente sehen nur Vorstand und Administrator/innen (Berechtigung *Vereinsdokumente
  ablegen und Vorstandsdokumente lesen*); für alle anderen gibt es sie nicht.
* **Archivieren** statt löschen: Ein Reglement, das nicht mehr gilt, wird archiviert. Es behält
  Fassungen und Geschichte und lässt sich wieder aufnehmen; bis dann bekommt es keine neue Fassung.
* **Gültige Statuten**: die neusten Statuten für alle Mitglieder, die nicht archiviert sind. Unter
  **Einstellungen → Statuten & Recht** kann der Link zu den Statuten statt auf eine Webadresse auf
  sie zeigen; dann verlinkt sie auch das öffentliche Formular der Online-Anmeldung, und ein Antrag
  behält den Link auf die Fassung, die die Person bestätigt hat. Solange die Einstellungen sie
  verlinken, funktioniert ihre Adresse ohne Login, so lässt sie sich auch von der Website des
  Vereins aus verlinken.
* Die Dateien gehören zum Datenverzeichnis und sind so in jedem Backup und `git clone` dabei.
* **Generalversammlungen**: Ist das Modul Generalversammlung eingeschaltet, listet die Seite auch
  jede Einladung, wie sie verschickt wurde, und die Protokolle (abgelegt unter
  `documents/<Jahr>/assembly/`), nur zum Lesen: Mitglieder sehen die Einladungen und die genehmigten
  Protokolle, der Vorstand auch Protokolle im Entwurf. Geändert werden sie auf der Seite der
  Versammlung.
* Die Dokumente für alle Mitglieder stehen auch unter **Meine Daten**, die neuesten auf der Übersicht.

## API-Tokens

Mit dem Modul **API-Tokens** (standardmässig aus) liest ein anderes Programm Daten aus Zäme, ohne
Passwort: eine Tabelle, die die Mitgliederliste holt, ein Skript, das das Journal exportiert, die
Website des Vereins mit der Zahl der Mitglieder. Vorstand, Kassier/in und Administrator/innen
finden **API-Tokens** unter **Verwaltung**.

![API-Tokens](screenshots/de/48-tokens.png "«API-Tokens»: Lesezugriff für ein anderes Programm, beschränkt auf die gewählten Bereiche und bis zu einem Ablaufdatum.")

* **Erstellen**: ein Name (*Mitgliederliste für die Website*), was das Token lesen darf
  (*Mitgliederliste sehen*, *Buchhaltung und Berichte einsehen*: nur Leserechte, die dein Login
  selbst hat) und ein Ablaufdatum (vorgeschlagen 90 Tage, höchstens 366). Das Token wird **ein
  einziges Mal** angezeigt, mit einer Beispielabfrage; Zäme speichert nur einen Fingerabdruck
  (SHA-256-Hash) davon, in `.zaeme/tokens.json` auf dem Server, nie in git oder im Backup.
* **Benutzen**: das Programm schickt bei jeder Abfrage `Authorization: Bearer <Token>` mit, z.B.
  `curl -H "Authorization: Bearer zaeme_…" https://verein.example.ch/api/members`. Ein Token
  beantwortet **nur GET-Abfragen**, und nur auf den Seiten seiner Berechtigungen (Mitgliederliste
  und CSV-Export, Journal, Berichte, Rechnungsliste …). Mit *Buchhaltung und Berichte einsehen*
  liest es auch eine Rechnung und ihr PDF; mit *Mitgliederliste sehen* die Dokumente für alle
  Mitglieder, die Generalversammlungen, die die Mitglieder sehen, und die Gruppen des Logins, das es
  erstellt hat. Die Verwaltungsrechte des Vorstands hat ein Token dort nie: keine
  Vorstandsdokumente, keine Versammlung in Planung, keine Gruppe, in der das Login nicht ist. Jede
  Änderung (POST, PUT, DELETE) mit einem Token wird abgelehnt (`403`), ebenso die eigenen Daten,
  die Übersicht und der Datenexport.
* **Nie mehr als das Login**: ein Token liest mit den Berechtigungen seines Bereichs, die das Login,
  das es erstellt hat, *heute noch* hat. Es **endet für immer** (`401`, *beendet* in der Liste),
  wenn das Passwort dieses Logins ändert (auch mit einem Rücksetzlink), wenn die
  Zwei-Faktor-Anmeldung ein- oder ausgeschaltet oder zurückgesetzt wird oder wenn das Login die
  Rolle verliert, die Tokens erstellen darf. Die Tokens eines deaktivierten oder gelöschten Logins
  antworten ebenfalls mit `401` (*Login inaktiv* in der Liste), ebenso abgelaufene und widerrufene.
  Ein Programm, das immer wieder falsche Tokens schickt, wird für 15 Minuten gesperrt (`429`).
  Abgelaufene und beendete Tokens bleiben in der Liste, bis sie widerrufen werden, zählen aber nicht
  mehr zur Höchstzahl von 20 Tokens pro Login.
* **Die Liste** zeigt jedes Token mit dem, was es lesen darf, dem Ablaufdatum und wann es **zuletzt
  benutzt** wurde. *Token widerrufen* beendet es sofort. Administrator/innen sehen und widerrufen
  die Tokens aller Logins (z.B. wenn jemand aus dem Vorstand austritt).
* **Nachvollziehbar**: Erstellen und Widerrufen stehen im Protokoll des Vereins (`token-created`,
  `token-revoked`, mit Nummer und Name des Tokens, nie das Token selbst) und sind Commits im
  Datenrepository. Der Datenexport nach DSG listet deine Tokens mit der letzten Benutzung.
* Wird das Modul ausgeschaltet, funktioniert kein Token mehr; nach dem Einschalten wieder. Nach dem
  Wiederherstellen eines Backups auf einem anderen Server sind die Tokens weg und müssen neu
  erstellt werden.

## Jahresrechnung und Jahresabschluss

![Jahresrechnung](screenshots/de/13-annual-accounts.png "Jahresrechnung: Erfolgsrechnung und Bilanz mit Vorjahreszahlen sowie Unterschriftslinien für Kassier/in und Revisor/in.")

Die **Jahresrechnung** zeigt für jedes Geschäftsjahr:

* die **Erfolgsrechnung** mit Vorjahresvergleich,
* die **Bilanz** mit Vorjahresvergleich und dem Ergebnis des Jahres,
* das **Ergebnis pro Projekt**, sobald es Projekte gibt (siehe [Projekte](#projekte-kostenstellen)),
* Unterschriftslinien für Kassier/in und Revisor/in.

Mit **Drucken / PDF** geht sie an die Revision und an die Vereinsversammlung. Für ein laufendes
Jahr ist der Bericht als *provisorisch* gekennzeichnet.

### Budget

![Budget](screenshots/de/29-budget.png "«Budget»: geplante Erträge und Aufwände pro Konto neben Vorjahresbudget und Ist-Zahlen.")

Mit dem Modul **Budget** zeigt *Buchhaltung → Budget* (auch von der Jahresrechnung aus verlinkt)
das Budget eines Geschäftsjahres pro Ertrags- und Aufwandkonto, daneben das Budget und die
Ist-Zahlen des Vorjahres. Kassier/in trägt die Beträge ein (positiv, auch beim
Aufwand; leere Felder zählen als 0) und speichert; Summen und budgetiertes Ergebnis rechnet Zäme
beim Speichern. Die Auswahl der Geschäftsjahre bietet auch das kommende Jahr an, damit das Budget
für die Vereinsversammlung vorbereitet werden kann.

* **Budget Vorjahr übernehmen**: Hat ein Jahr noch kein Budget, übernimmt ein Klick die Beträge des
  Vorjahres als Ausgangspunkt (seither geschlossene Konten fallen weg). Anpassen und speichern.
* In der **Jahresrechnung** bekommt die Erfolgsrechnung dann zwei Spalten mehr: *Budget* und
  *Abweichung* (Ist minus Budget). Weniger Ertrag oder mehr Aufwand als geplant ist rot. Für ein
  laufendes Jahr gilt weiterhin das Budget für das ganze Jahr.
* Das Budget ist ein Plan, keine Buchung: Es steht als `budget/<jahr>.yaml` (Konto: Betrag) im
  Datenverzeichnis, jede Änderung ist ein Commit, die Buchhaltung bleibt unverändert. Das Budget
  eines abgeschlossenen Geschäftsjahres lässt sich nicht mehr ändern. Vorstand und Revision sehen
  es, Kassier/in bearbeitet es.

![Jahresabschluss](screenshots/de/14-year-close.png "Der Jahresabschluss prüft die Bücher, bevor die Periode gesperrt wird.")

Der **Jahresabschluss** prüft zuerst, ob:

* die Buchhaltung fehlerfrei ist,
* das Geschäftsjahr vorbei ist,
* die Bilanz ausgeglichen ist,
* die git-Daten die Integritätsprüfung bestehen.

Offene Rechnungen sind nur ein Hinweis, denn sie bleiben als Forderungen in der Bilanz. Nachdem
die Kassierin durch Eintippen der Jahreszahl bestätigt hat:

* werden Buchungen im abgeschlossenen Jahr abgelehnt (Korrekturen gehen ins Folgejahr),
* hält ein git-Tag `abschluss-<Jahr>` den Stand der abgeschlossenen Bücher dauerhaft fest. Jede
  spätere Änderung daran ist nachweisbar (Art. 3 GeBüV). Für ein Geschäftsjahr, das nicht dem
  Kalenderjahr folgt, trägt der Tag beide Jahre im Namen, z.B. `abschluss-2025-26`; er hält auch
  das Ergebnis des Jahres fest.

Abgeschlossen wird **ein Jahr nach dem anderen, das älteste zuerst**: die Seite bietet immer das
erste noch nicht abgeschlossene Jahr an und sagt, bis zu welchem Datum die Bücher abgeschlossen
sind. Abschlussbuchungen braucht es keine: die Bilanz trägt das Ergebnis von selbst vor, als
*Ergebnisse Vorjahre* und *Ergebnis <Jahr>* beim Vereinsvermögen. Eine Eröffnungsbilanz wird nur
einmal gebucht, wenn ihr mit Zäme beginnt (eine *Umbuchung* gegen *Vereinsvermögen*).

## Module

![Module](screenshots/de/31-modules.png "«Module»: optionale Module pro Verein ein- und ausschalten; Ausschalten blendet ein Modul aus, ohne Daten zu löschen.")

Mitglieder und Buchhaltung sind immer dabei. Alles andere ist ein **Modul**, das eine
Administratorin oder ein Administrator unter **Verwaltung → Module** einschaltet, wenn der Verein es braucht. So
sieht ein kleiner Verein nur, was er auch nutzt:

| Modul | Was es bringt | Braucht |
|---|---|---|
| Mitgliederbeiträge | Beitragsrechnungen mit QR-Einzahlungsschein, PDF-Briefe, Zahlungen | – |
| Mahnwesen | Mahnstufen, Gebühren und Mahnbriefe | Mitgliederbeiträge |
| Bankimport | camt-Bankdateien, Zuordnung zu Rechnungen, Spesen- und Lohnauszahlungen; jede Zeile wird nur einmal gebucht, auch aus sich überschneidenden Auszügen | – |
| E-Mail | Rechnungen, Mahnungen, Login-Einladungen, Gruppennachrichten, Einladungen zur GV, Bestätigungen von Anlässen und Rundschreiben per E-Mail | SMTP auf dem Server |
| Online-Anmeldung | das öffentliche Formular unter `/apply` | – |
| Gruppen & Termine | Gruppen, Nachrichten, Sitzungen, Terminumfragen, Kalender-Abo | – |
| Budget | Budget pro Geschäftsjahr, Budget und Abweichung in der Jahresrechnung | – |
| Spesen | Spesen mit Quittung, Genehmigung und Buchung, Zahlungsdatei pain.001 | – |
| Generalversammlung | Traktanden, Einladung innert Frist, Präsenz, Abstimmungen und Wahlen, Protokoll | – |
| Haushalte | Mitglieder zu Haushalten verbinden, eine Beitragsrechnung pro Haushalt an die Kontaktperson, Familienbeitrag | Mitgliederbeiträge |
| Spenden | Spenden pro Spender/in (Mitglieder und externe Spender/innen), jährliche Spendenbestätigung als PDF, Sammeldruck, Unterstützer-Stufen | – |
| TWINT | TWINT-Codes aus dem TWINT-Portal pro Gruppe, Anlass oder Zweck, QR-Code auf der Seite und als Plakat, Auszahlungen pro Code mit Gebühr und Projekt gebucht (auch in Datenverzeichnissen von vor den Modulen aus) | – |
| Anstellungen & Löhne | Anstellungen, Stunden und Einsätze, Lohnabrechnungen mit AHV/IV/EO, ALV, UVG, FAK und den Regeln für geringfügige Löhne, Buchungen, Auszahlung per pain.001 und Bankabgleich, Lohnmeldung, Angaben für den Lohnausweis (auch in Datenverzeichnissen von vor den Modulen aus) | – |
| Inventar | Gegenstände mit Seriennummer, Wert und Standort, Ausleihe an Mitglieder mit Geschichte | – |
| Dokumente | Statuten, Reglemente, Protokolle mit Fassungen, für den Vorstand oder alle Mitglieder; Link auf die gültigen Statuten | – |
| Adressbücher | vCard-Adressbuch pro Gruppe, Sichtbarkeit pro Mitglied, Verteileradressen, Adressbücher und Kalender auf einem CalDAV/CardDAV-Server | Gruppen & Termine |
| API-Tokens | Tokens nur zum Lesen für andere Programme, mit Bereich, Ablaufdatum, letzter Benutzung und Widerruf (auch in Datenverzeichnissen von vor den Modulen aus) | – |
| Anlässe | Anlässe mit Anmeldung auch ohne Login, Plätze, Warteliste, Liste als CSV, Bestätigung per E-Mail, Daten der Gäste nach dem Anlass gelöscht (auch in Datenverzeichnissen von vor den Modulen aus) | Gruppen & Termine |
| Anmeldung mit OpenID Connect | Anmelden mit dem Konto eines Anmeldediensts (Keycloak, Authentik, Nextcloud, Microsoft, Google, ein Hosting-Dienst), verknüpft mit dem Zäme-Login; eingerichtet vom Vorstand, vom Betreiber oder von einem Hosting-Dienst (auch in Datenverzeichnissen von vor den Modulen aus) | – |

* **Ausschalten löscht nichts.** Die Daten bleiben im Datenverzeichnis und sind wieder da, sobald
  das Modul eingeschaltet wird. Buchungen eines Moduls (Rechnungen, Zahlungen, Mahngebühren)
  bleiben im Journal und in der Jahresrechnung.
* Ein ausgeschaltetes Modul verschwindet ganz: Menüpunkte, Karten auf der Übersicht, Einstellungen,
  seine Seiten und öffentlichen Links (`/apply`, `/signup`, Kalender-Abo). Wartende E-Mails gehen nicht mehr raus.
* Der **Datenexport** eines Mitglieds enthält weiterhin alles, was über die Person gespeichert ist,
  auch Daten ausgeschalteter Module.
* Ein Modul, das ein anderes braucht, lässt sich nur zusammen mit diesem einschalten; Zäme erklärt
  das, statt still etwas mitzuschalten.
* **Anmeldung mit OpenID Connect** lässt sich hier nicht ausschalten, wenn der Betreiber oder der
  Hosting-Dienst sie eingerichtet hat: manche Personen haben dann vielleicht gar kein Passwort. Eine
  Administratorin kann sie nur ausschalten, wenn sie auf der Seite *Anmeldung mit OpenID Connect*
  eingerichtet wurde.
* Jede Änderung ist ein Commit wie jede andere Einstellung. Ein neuer Verein startet nur mit den
  Mitgliederbeiträgen (`zaeme init --modules invoices,groups` wählt andere).
* Auch die **Hilfe** in der App richtet sich nach den Modulen: neben den Grundlagen hat sie eine
  kurze Karte für jedes eingeschaltete Modul (Gruppen, Budget, Rundschreiben, Spesen,
  Generalversammlung, Haushalte, Inventar, Dokumente, Spenden, Löhne, Adressbücher, API-Tokens, Anlässe, Anmeldung mit OpenID Connect), für Projekte (für alle, die die Buchhaltung sehen) und
  für die Zwei-Faktor-Anmeldung. *Hilfe → Über Zäme* zeigt die Version und verlinkt den Quellcode
  dieser Instanz, wie es die Lizenz AGPL verlangt, und listet die Erweiterungen mit ihrem Quellcode.

### Erweiterungen

Ein Modul, das nur euer Verein braucht (eine Turnierauslosung, ein kantonales Meldeformular),
kann ausserhalb von Zäme als Python-Paket geschrieben werden: eine **Erweiterung**. Wer Zäme
betreibt, installiert sie und gibt sie frei; dann steht sie auf der Seite **Module** wie die anderen,
markiert als *Erweiterung*, mit Paket, Version, einem Link zum Quellcode und den Berechtigungen,
die sie hinzufügt, und bleibt aus, bis ihr sie einschaltet. Erweiterungen sehen alle Daten des
Vereins: Schaltet eine nur ein, wenn ihr der Herkunft vertraut. Eine Erweiterung, die nicht zu
dieser Zäme-Version passt oder eine Regel verletzt, steht mit dem Grund da und lässt sich nicht
einschalten; alles andere läuft weiter. Ihre Daten, ihre Einstellungen und eure Wahl bleiben, wenn
sie deinstalliert wird, und sind wieder da, sobald sie wieder installiert ist.

Ist sie eingeschaltet, kann eine Erweiterung Menüpunkte, Karten auf der Übersicht, eine Karte in der
Hilfe, Abschnitte unter *Meine Daten* und auf der Mitgliederseite und eine Karte in den
*Einstellungen* hinzufügen. Ihre Einstellungen auf dem Server gehören zur Konfiguration der Instanz
(`ZAEME_MODULES__<KEY>__…`), gesetzt vom Betreiber. Wird eine Erweiterung, die Daten
gespeichert hat, deinstalliert oder lässt sie sich nicht laden, kommt der Datenexport eines
Mitglieds trotzdem, mit einem Hinweis auf das Modul, dessen Daten fehlen, und Mitglieder, über die
sie Daten hat, lassen sich erst wieder löschen, wenn sie zurück ist; so wird niemand nur halb
gelöscht. Für Entwickler/innen: [MODULES-AUTHORS.md](MODULES-AUTHORS.md) (englisch).

## Einstellungen

![Einstellungen](screenshots/de/16-settings.png "Vereinsangaben, IBAN für QR-Rechnungen, Optionen aus den Statuten und Mitgliederkategorien mit Beiträgen.")

Nur Administrator/innen ändern die Einstellungen (**Verwaltung → Einstellungen**); jedes Speichern ist
ein Commit von `settings.yaml`.

* Name, Adresse und **E-Mail-Adresse** des Vereins sowie die **IBAN oder QR-IBAN** für
  QR-Rechnungen. Das **Land** ist ein Kürzel mit zwei Buchstaben (CH, DE, FR …), wie es die
  QR-Rechnung und die Zahlungsdatei verlangen. E-Mails gehen von der Adresse des Vereins aus, ausser
  die Konfiguration des Servers nennt einen anderen Absender; Antworten gehen dann trotzdem an sie.
  Sie erhält auch die Hinweise auf neue Online-Anträge und auf Spesen, wenn kein Kassier/keine
  Kassierin eine Adresse hat. Fehlt etwas für QR-Rechnungen (IBAN, Adresse, eine andere Währung als
  CHF/EUR), sagt eine Warnung oben auf der Seite, was.
* Die **Standardsprache** für die Anmeldeseite und neue Besucher.
* **Beginn des Geschäftsjahres**, für Vereine, deren Jahr nicht dem Kalenderjahr folgt.
* **Austrittsfrist** (0–6 Monate, siehe Art. 70 ZGB) und **Aufbewahrungsfrist** für Daten
  ehemaliger Mitglieder.
* Ob der Verein **im Handelsregister eingetragen** ist.
* **Mitgliederkategorien** und ihre Jahresbeiträge, zum Beispiel Aktiv-, Passiv-, Jugend- und
  Ehrenmitglied (mit dem Modul Haushalte: *pro Haushalt*).
* **Zusatzfelder für Mitglieder** (siehe *Mitglieder verwalten*).
* **Mahnstufen** (mit dem Modul Mahnwesen): Bezeichnung, Tage und Gebühr pro Stufe sowie die neue
  Zahlungsfrist nach einer Mahnung.
* **Einladungsfrist und Mehr** der Generalversammlung (mit dem Modul Generalversammlung), wie es
  eure Statuten vorsehen.
* Der **Text zur Steuerbefreiung** und die **Unterschrift** der Spendenbestätigungen (mit dem Modul
  Spenden).
* Nach wie vielen **Tagen** nach einem Anlass die Anmeldungen von Nichtmitgliedern gelöscht werden
  (mit dem Modul Anlässe, Standard 30).
* Das **Adressfenster** deiner Couverts (rechts oder links) für PDF-Briefe.
* Links zu **Statuten** und **Datenschutzerklärung** (erscheinen im Formular der Online-Anmeldung).
  Mit dem Modul Dokumente kann der Link zu den Statuten auf die gültigen Statuten unter *Dokumente*
  zeigen. Mit dem Modul Online-Anmeldung zeigt die Seite die Adresse des öffentlichen Formulars.
* **E-Mail-Versand** (mit dem Modul E-Mail): Server und Absender, wie viele E-Mails warten, die
  letzten Fehlschläge mit ihrem Fehler, die zuletzt versandten und *Test-E-Mail senden*. SMTP selbst
  gehört zur Konfiguration des Servers. Im Testmodus (vom Betreiber eingestellt) schreibt Zäme jede
  Nachricht nur als Datei auf den Server; der Status sagt das.
* Erweiterungen mit Einstellungen fügen unten auf der Seite ihre eigene Karte an.

Einstellungen mit einer eigenen Seite: *Logins & Rollen*, *Module*, *Anmeldung mit OpenID Connect*,
*Kalender und Adressbücher* (Administrator/innen) und, für Kassier/in, *Löhne → Einstellungen und
Sätze*.

## Daten, Backup und Teilen

![Daten und Backup](screenshots/de/17-data-backup.png "«Daten & Backup»: Komplett-Backup mit einem Klick, Integritätsprüfung, privates git-Remote und vollständiges Änderungsprotokoll.")

Alle Daten liegen in einem einzigen Verzeichnis mit Textdateien, das zugleich ein git-Repository
ist:

```
settings.yaml               Einstellungen des Vereins: Projekte, Wahl der Module, Mahnstufen,
                            git-Remote und die eigenen Einstellungen jedes Moduls (z.B. employment:)
members/M0001.yaml          eine Datei pro Mitglied (mit den Zusatzfeldern)
access/users.yaml           Logins (nur Passwort-Hashes) und Rollen
ledger/main.beancount       Buchhaltung (beancount)
ledger/accounts.beancount   Kontenplan
ledger/years/2026.beancount Buchungen des Jahres (das Projekt als Tag #projekt-<Schlüssel>)
documents/2026/…            Belege; invoices/ und reminders/: Briefe wie versandt; bank/:
                            importierte Bankdateien; expenses/: Quittungen der Spesen; donations/:
                            Spendenbestätigungen wie ausgestellt; employment/: Lohnabrechnungen;
                            assembly/: Einladungen, Protokolle
groups/<key>/               eine Gruppe mit Nachrichten und Terminen (Modul Gruppen)
events/<id>/event.yaml      ein Anlass; seine Anmeldungen in signups.yaml (Modul Anlässe)
budget/2026.yaml            Budget des Geschäftsjahres (Modul Budget)
expenses/S2026-0001.yaml    eine Spesenabrechnung (Modul Spesen)
assembly/A2027-01.yaml      eine Generalversammlung (Modul Generalversammlung)
households/H0001.yaml       ein Haushalt mit Kontaktperson und Verlauf (Modul Haushalte)
donors/D0001.yaml           eine externe Spenderin / ein externer Spender mit Name und Adresse (Modul Spenden)
inventory/I0001.yaml        ein Gegenstand mit seinen Ausleihen (Modul Inventar)
documents/association/DOK0001/  ein Vereinsdokument: document.yaml und seine Fassungen v1.pdf,
                            v2.odt … (Modul Dokumente)
employment/E0001.yaml       eine Anstellung; people/ externe Angestellte, entries/<Jahr>/ Stunden
                            und Einsätze, payslips/<Jahr>/, rates/<Jahr>.yaml (Modul Anstellungen & Löhne)
log/2026.jsonl              Ereignisprotokoll: Mahnungen, E-Mails, Rundschreiben, Anträge,
                            Spendenbestätigungen, API-Tokens, Zwei-Faktor und OpenID Connect ein/aus,
                            die Verbindung zum Kalenderserver, gelöschte Anmeldungen zu Anlässen,
                            Schritte der Lohnabrechnung (nur Mitgliedernummern, eine JSON-Zeile pro
                            Ereignis)
```

* **Jede Änderung ist ein Commit.** Autor ist die angemeldete Person (Name und E-Mail aus ihrem
  Mitgliederdatensatz), und die Meldung endet mit ihrem Login, z.B. `Einstellungen geändert [anna]`.
  Änderungen, für die niemand angemeldet war, werden unter dem Namen *Zäme* committet und mit
  `[system]` markiert: die Arbeit des Workers, öffentliche Formulare wie die Online-Anmeldung oder
  eine Anmeldung zu einem Anlass und Austritte, die wirksam werden. Eine von Hand auf dem Server
  bearbeitete Datei wird vor dem nächsten Speichern in der App für sich als *Manuelle Änderungen
  übernommen* committet, so geht sie nie verloren und wird niemand anderem zugeschrieben. Die
  Commit-Meldungen bleiben deutsch, in welcher Sprache die Oberfläche auch ist, denn sie sind der
  Prüfpfad.
* **Wer was darf:** Kassier/innen und Administrator/innen öffnen *Daten & Backup*: Backup
  herunterladen, Integrität prüfen, pushen und holen (Pull). Nur eine Administratorin trägt das
  Remote ein oder ändert es.
* **Backup:** «Komplett-Backup herunterladen» lädt eine einzige Datei mit der ganzen Geschichte
  herunter. Wiederherstellen mit `git clone zaeme-backup-….bundle`. Eine einfache Kopie des
  Verzeichnisses oder `git clone` funktionieren ebenfalls.
* **Teilen:** ein **privates** git-Remote eintragen, zum Beispiel auf GitHub, GitLab oder Gitea.
  Änderungen können nach jedem Speichern automatisch hochgeladen oder von Hand gepusht und
  geholt werden. Die Adresse beginnt mit `git@`, `ssh://` oder `https://` (oder ist ein Ordner auf
  dem Server); eine Adresse mit Passwort oder Token darin lehnt Zäme ab, denn `settings.yaml` wird
  committet und gepusht: nimm stattdessen einen SSH-Deploy-Key des Servers oder einen
  git-Credential-Helper. **Pull** übernimmt nur Änderungen, die an deine anschliessen
  (Fast-Forward); haben beide Seiten geändert, erscheint die Meldung von git, und nichts wird
  zusammengeführt. Push schickt auch die Abschluss-Tags mit. Schlägt ein automatischer Push fehl
  (Remote nicht erreichbar, Schlüssel widerrufen), zeigt die Seite den Fehler rot an, und der Worker
  versucht es alle 15 Minuten erneut, bis es klappt.
* **Integrität prüfen:** führt `git fsck` aus, prüft die Buchhaltung und meldet Änderungen im
  Verzeichnis, die noch nicht committet sind. Regelmässig verwenden, denn Art. 10 GeBüV verlangt
  die Überprüfung der Datenträger.
* Die Seite zeigt auch die **Abschlüsse** (git-Tags wie `abschluss-2026`), das
  **Änderungsprotokoll** (die neuesten 40 Änderungen, mit Autor und Zeit) und, wenn etwas wartet
  oder fehlgeschlagen ist, die **Hintergrundaufgaben** mit Versuchsnummer und Fehler.
* **Offenes Format:** Die Bücher lassen sich mit anderen beancount-Werkzeugen wie Fava oder
  `bean-query` öffnen. Mitglieder, Einstellungen und die Daten der Module sind einfache YAML-Dateien.
* **Von Hand bearbeiten:** Die YAML-Dateien lassen sich in jedem Texteditor öffnen. Ein Kommentar
  (`# …`) in einer Datei bleibt erhalten, wenn die App sie später speichert; ein Tippfehler wird
  mit Datei und Zeile gemeldet, statt eine Seite zu blockieren. Texte, die wie eine Zahl, ein
  Datum oder ja/nein aussehen, in Anführungszeichen setzen (`postcode: '0123'`); die App macht es
  beim Schreiben ebenso. Datenverzeichnisse älterer Versionen (JSON-Dateien) werden beim nächsten
  Start einmal umgewandelt, in einem Commit.
* **Beschriebene Schnittstelle:** Jede Antwort der JSON-Schnittstelle hat eine feste,
  dokumentierte Form (OpenAPI, Beträge immer als Text wie «12.50»). Die Web-App wird vor jeder
  Version dagegen geprüft, so hinterlässt ein Update keine Seite mit leeren Feldern.
* **Ein Klick, eine Änderung:** Solange gespeichert wird, ist die Schaltfläche ausgegraut, und ein
  Doppelklick bucht nie eine Zahlung doppelt, importiert keine Bankdatei zweimal und sendet kein
  Rundschreiben zweimal.
* **Nur auf dem Server, nie committet:** `.zaeme/` enthält den Sitzungsschlüssel, die Schlüssel der
  Zwei-Faktor-Anmeldung, die Fingerabdrücke der API-Tokens, die Kalender-Links, die
  CalDAV/CardDAV-Verbindung und den OpenID-Connect-Client mit den Verknüpfungen der Konten
  (Passwörter verschlüsselt), die Warteschlange der Hintergrundaufgaben und Uploads, die auf ihre
  Bestätigung warten. Nichts davon steht in der Backup-Datei oder auf dem git-Remote. **Nach dem
  Wiederherstellen nur aus einer Backup-Datei oder einem Remote** richten alle die
  Zwei-Faktor-Anmeldung neu ein, API-Tokens und Kalender-Abos werden neu erstellt, und der
  Kalenderserver und die Anmeldung mit OpenID Connect (falls genutzt) werden neu verbunden;
  Mitglieder, Bücher und Dokumente sind vollständig. Damit alles erhalten bleibt, sichert der
  Betreiber das ganze Datenverzeichnis (oder das Docker-Volume).

> Die Daten enthalten Personendaten. Nur in **privaten** Repositories ablegen und nur dem
> Vorstand Zugriff geben.
{: .warn }

### Was im Hintergrund läuft

Ein zweites Programm, der **Worker**, läuft neben der App und erledigt alles, was langsam ist oder
wiederholt werden muss. Niemand muss ihn von Hand starten: Docker startet ihn zusammen mit der App.

* Er versendet E-Mails (Rechnungen, Mahnungen, Rundschreiben, Einladungen, Passwort-Links),
  archiviert die PDFs von Rechnungen, Mahnungen, Spendenbestätigungen und Lohnabrechnungen als
  Belege, pusht auf das git-Remote, testet und gleicht den Kalender- und Adressbuch-Server ab und
  löscht nach Anlässen die Anmeldungen von Nichtmitgliedern.
* **Einmal pro Stunde** räumt er auf: Austritte, deren Datum vorbei ist, werden wirksam (Status
  *Ausgetreten*), hochgeladene Bankdateien, die niemand bestätigt hat, werden nach einer Woche
  gelöscht, erledigte Aufgaben nach 30 Tagen.
* Eine Aufgabe, die fehlschlägt (Mailserver nicht erreichbar, Remote nicht erreichbar), wird bis zu
  sechsmal wiederholt, in wachsenden Abständen von 30 Sekunden bis zu einer Stunde. Fehlgeschlagene
  Aufgaben stehen mit ihrem Fehler unter *Daten & Backup*.
* Wird ein Modul ausgeschaltet, fallen seine wartenden Aufgaben weg (wartende E-Mails gehen nicht
  mehr hinaus). Eine Aufgabe einer Erweiterung, die gerade nicht installiert ist, wartet, bis sie
  wieder da ist.

### Kommandozeile (für den Betrieb des Servers)

Die meiste Arbeit geschieht in der App. Auf dem Server kennt `zaeme` zusätzlich diese Befehle
(`zaeme --help` listet sie):

* `zaeme init <Verzeichnis> --name "…" --lang fr --modules invoices,groups`: ein neuer Verein mit
  seiner ersten Administratorin; Kategorien und Kontenplan kommen in der gewählten Sprache (Module:
  eine Liste, `all` oder `none`; Standard: nur Mitgliederbeiträge). Ohne Passwort gibt er einen
  Einladungslink aus.
* `zaeme reset-password <Verzeichnis> <Login>`: ein neuer Rücksetzlink, etwa wenn die einzige
  Administratorin das Passwort vergessen hat und E-Mail nicht eingerichtet ist.
  `zaeme adduser <Verzeichnis> M0001 anna --roles admin,board` legt ein Login mit Einladungslink an.
* `zaeme check <Verzeichnis>`: die Integritätsprüfung (Bücher, git, nicht committete Änderungen).
* `zaeme import-members <Verzeichnis> mitglieder.csv`: Mitglieder übernehmen (siehe *Mitglieder
  verwalten*).
* `zaeme archive-invoices <Verzeichnis>`: archiviert die PDFs älterer Rechnungen und Mahnungen
  (`--dry-run` listet sie zuerst).
* `zaeme migrate <Verzeichnis>`: wandelt die JSON-Dateien eines älteren Datenverzeichnisses in einem
  Commit in YAML um (sonst geschieht das beim nächsten Start; `--dry-run` listet sie).
* `zaeme modules list`: jedes Modul mit seinem Zustand (eingebaut, Erweiterung, defekt, nicht
  erlaubt).
* `zaeme demo <Verzeichnis> --lang de`: der Demo-Verein; `zaeme serve <Verzeichnis>` startet den
  Server. `zaeme-worker <Verzeichnis> --once` führt fällige Hintergrundaufgaben einmal aus.

## Zäme betreiben

Jeder Verein hat sein eigenes Zäme: eigene Daten, eigene Logins und einen eigenen Serverprozess.
Nichts wird mit anderen Vereinen geteilt.

* **Selbst gehostet mit Docker:** `docker compose up -d` startet drei kleine Container (die
  Web-App, den Server und den Hintergrunddienst), die sich ein Datenvolume teilen. Ist
  `ZAEME_DOMAIN` gesetzt, holt sich der Webserver selbst ein HTTPS-Zertifikat; hinter einem eigenen
  Proxy setzt du `ZAEME_BASE_URL` auf die öffentliche Adresse. Beim ersten Start legen
  `ZAEME_SEED__NAME`, `__FIRST_NAME` und `__LAST_NAME` den Verein an, und der Einladungslink der
  ersten Administratorin steht im Log des Servers. E-Mail wird mit `ZAEME_SMTP__*` eingerichtet.
* **Mit einem Hosting-Dienst:** Der Dienst legt den Verein an und schickt der ersten
  Administratorin einen Einladungslink (14 Tage gültig, nur einmal verwendbar); das Passwort erfährt
  er nie. Er kann die ersten Module wählen und den Kalender- und Adressbuch-Server sowie die
  Anmeldung mit OpenID Connect stellen, die dann nur zum Lesen angezeigt werden. Einzelheiten:
  [HOSTING.md](HOSTING.md) (englisch).
* *Hilfe → Über Zäme* zeigt die Version und, wenn der Betreiber Zäme verändert hat, wo der
  Quellcode dieser Instanz liegt (AGPL-3.0, `ZAEME_SOURCE_URL`), dazu den Quellcode jeder
  Erweiterung.

## Rechtlicher Hintergrund in Kürze

| Thema | Regel | In Zäme |
|---|---|---|
| Wer führt die Bücher | Der Vorstand, nach den Buchführungsregeln des OR (Art. 69a ZGB) | Rolle Kassier/in |
| Umfang | Nicht eintragungspflichtige Vereine: nur Einnahmen, Ausgaben und Vermögenslage (Art. 957 Abs. 2 OR) | Einfache Erfassung von Einnahmen und Ausgaben, doppelt gebucht im Hintergrund |
| Grundsätze | Vollständig, wahrheitsgetreu, jede Buchung mit Beleg, nachprüfbar (Art. 957a OR) | Nummerierte Belege, angehängte Belegdateien, Storno statt Löschen |
| Aufbewahrung | Bücher und Belege 10 Jahre (Art. 958f OR), elektronische Unterlagen unveränderbar nachweisbar (GeBüV) | git-Geschichte, Abschluss-Tags, Integritätsprüfung |
| Revision | Ordentliche Revision nur bei 2 von: Bilanzsumme CHF 10 Mio., Umsatz CHF 20 Mio., 50 Vollzeitstellen (Art. 69b ZGB); sonst nach Statuten | Rolle Revisor/in mit Lesezugriff, druckbare Jahresrechnung |
| Austritt | 6 Monate auf Jahresende, Statuten dürfen verkürzen (Art. 70 ZGB) | Online-Austritt mit automatisch berechnetem Datum |
| Beiträge | Nur wenn die Statuten sie vorsehen (Art. 71 ZGB) | Beitragskategorien in den Einstellungen |
| Generalversammlung | Oberstes Organ; Beschlüsse mit der Mehrheit der anwesenden Mitglieder, soweit die Statuten nichts anderes sagen, nur über angekündigte Traktanden (Art. 64, 67 ZGB) | Einladungsfrist und Mehr in den Einstellungen, Beschlüsse nur über angekündigte Traktanden, Protokoll in git |
| Mitgliederverzeichnis | Eingetragene Vereine: 5 Jahre nach Austritt aufbewahren (Art. 61a ZGB) | Löschen erst nach Ablauf der Aufbewahrungsfrist |
| Lohn | Schriftliche Lohnabrechnung (Art. 323b OR), schriftliche Angaben zum Arbeitsverhältnis (Art. 330b OR), Sozialversicherungsbeiträge | Lohnabrechnung als PDF in der Sprache der Person, als Beleg archiviert, 10 Jahre aufbewahrt; Erinnerung an die schriftlichen Angaben |
| Auskunftsrecht | Jede Person darf erfahren, was über sie gespeichert ist (Art. 25 DSG) | Datenexport aller eigenen Daten in Selbstbedienung, auch aus ausgeschalteten Modulen |
| Datenschutz | Datenminimierung und Datensicherheit (DSG) | Zugriff nur auf eigene Daten, Anmeldungen von Gästen nach dem Anlass gelöscht, Ereignisprotokoll nur mit Mitgliedernummern, gehashte Passwörter |

Details und Quellen: [RESEARCH.md](RESEARCH.md). Dies ist keine Rechtsberatung. Massgebend sind
die Statuten des Vereins und das geltende Recht.

## Dieses Dokument bearbeiten

Diese Übersicht ist reines Markdown (`docs/FEATURES.de.md`). Nach dem Bearbeiten die HTML- und
PDF-Fassung neu erstellen. Sie verwenden das Stylesheet der App (`docs/assets/docs.css`):

```
.venv/bin/pip install -e 'backend[docs]'
.venv/bin/python docs/build_docs.py --no-shots   # nur HTML + PDF
.venv/bin/python docs/build_docs.py              # auch alle Bildschirmfotos neu
```

Die Übersicht gibt es auf Englisch (`FEATURES.md`), Deutsch (`FEATURES.de.md`) und Französisch
(`FEATURES.fr.md`); `--lang de` beschränkt den Build auf eine Sprache. Bilder verwenden ihren
Markdown-Titel als Bildunterschrift: `![Alternativtext](screenshots/de/datei.png "Bildunterschrift")`.
Die Bildschirmfotos stammen immer aus einem frisch erzeugten Demo-Verein in der Sprache des Dokuments.
Die Screenshots zeigen die echte App (`frontend/dist`, vorher mit `npm run build` gebaut; `--no-build`
behält den bestehenden Build). Dafür braucht es Chromium oder Chrome und für den PDF-Brief `pdftoppm`.

Die Texte der Oberfläche liegen in `frontend/src/locale/fr.json`, `it.json` und `en.json` (Ausgangssprache ist
Deutsch; die italienischen Texte sind noch nicht von einer Muttersprachlerin oder einem Muttersprachler
geprüft; `npm run i18n` listet fehlende Übersetzungen), die Meldungen des Servers in
`backend/src/zaeme/locale/` (`python -m zaeme.core.i18n`).
