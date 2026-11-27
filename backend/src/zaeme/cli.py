"""Command line interface: ``zaeme init|serve|check|adduser|reset-password|import-members|demo``.

``serve`` and ``init --if-empty`` read the instance configuration (``config.yaml``, ``.env``,
``ZAEME_*``); the data directory argument is optional for them and overrides ``data_dir``.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import getpass
import sys

from .config import load_config
from .core import i18n, modules
from .core.i18n import _
from .core.auth import ROLES, Users
from .core.ledger import Ledger
from .core.members import BOARD_FIELDS, CUSTOM_PREFIX, SELF_FIELDS, Members, custom_fields, full_name
from .core.repo import DataRepo, RepoError
from .core.settings import STATUTES_DOCUMENT
from .core.util import to_money
from .modules.addressbooks import core as addressbooks
from .modules.assembly import core as assembly
from .modules.budget import core as budget
from .modules.documents import core as documents
from .modules.donations import core as donations
from .modules.employment import core as employment
from .modules.employment import rates as employment_rates
from .modules.events import core as events
from .modules.expenses import core as expenses
from .modules.households import core as households
from .modules.inventory import core as inventory
from .modules.groups.core import Groups


def cmd_init(args) -> int:
    from .core.setup import create_association

    cfg = load_config(data_dir=args.dir)
    modules.activate(cfg)      # --modules may name the external modules the operator allows
    seed = cfg.seed
    if args.if_empty:
        if DataRepo.is_data_dir(cfg.data_dir):
            print(f"Datenverzeichnis {cfg.data_dir} ist bereits eingerichtet.")
            return 0
        if not (seed.first_name and seed.last_name):
            # nothing to seed: the instance waits for POST /api/instance/provision (meta service)
            print("Datenverzeichnis ist leer; warte auf Einrichtung (ZAEME_SEED__* oder Provisionierung).")
            return 0
    interactive = not args.if_empty
    first = args.first or seed.first_name or (input("Vorname der Administratorin / des Administrators: ").strip()
                                              if interactive else "")
    last = args.last or seed.last_name or (input("Nachname: ").strip() if interactive else "")
    email = args.email if args.email is not None else (seed.email or (input("E-Mail (optional): ").strip()
                                                                       if interactive and not seed.first_name else ""))
    username = args.username or (seed.username if seed.first_name else "") or (
        input("Benutzername [admin]: ").strip() if interactive else "") or "admin"
    password = args.password
    if password is None and interactive and sys.stdin.isatty():
        password = getpass.getpass("Passwort (leer = Einladungslink erzeugen): ") or None
    repo, m, token = create_association(cfg.data_dir, name=args.name or seed.name,
                                        language=args.lang or seed.language or "de", first_name=first,
                                        last_name=last, email=email, username=username, password=password,
                                        modules=modules.parse(args.modules) if args.modules is not None else None)
    print(f"Datenverzeichnis angelegt: {repo.path}")
    print(f"Login '{username}' für {first} {last} ({m['id']}) erstellt.")
    if token:
        base = (cfg.base_url or "<BASIS-URL>").rstrip("/")
        print(f"Passwort setzen unter: {base}/invite/{token}")
    if interactive:
        print(f"Starten mit:  zaeme serve {repo.path}")
    return 0


def cmd_serve(args) -> int:
    import uvicorn

    from .api.app import create_app

    cfg = load_config(data_dir=args.dir, base_url=args.base_url, host=args.host, port=args.port,
                      forwarded_allow_ips=args.forwarded_allow_ips)
    app = create_app(cfg)
    print(f"Zäme-API läuft auf http://{cfg.host}:{cfg.port} (Daten: {cfg.data_dir}). Die Oberfläche kommt aus "
          "frontend/ (npm run dev oder der Frontend-Container).")
    uvicorn.run(app, host=cfg.host, port=cfg.port, log_level="debug" if args.debug else cfg.log_level,
                proxy_headers=True, forwarded_allow_ips=cfg.forwarded_allow_ips)
    return 0


def cmd_check(args) -> int:
    repo = DataRepo(args.dir)
    problems = Ledger(repo).errors() + repo.verify()
    for p in problems:
        print("✗", p)
    if not problems:
        print("✓ Buchhaltung und Datenablage sind in Ordnung.")
    return 1 if problems else 0


def cmd_migrate(args) -> int:
    # the record files of the allowed external modules too, as at the start of API and worker
    modules.activate(load_config(data_dir=args.dir))
    repo = DataRepo(args.dir)
    pending = repo.legacy_records()
    if args.dry_run:
        for p in pending:
            print(p.relative_to(repo.path))
        print(f"{len(pending)} JSON-Dateien umzuwandeln.")
        return 0
    done, problems = repo.migrate()
    for problem in problems:
        print("✗", problem)
    print(f"✓ {done} JSON-Dateien in YAML umgewandelt (ein Commit)." if done
          else "Keine JSON-Dateien umzuwandeln.")
    return 1 if problems else 0


def cmd_adduser(args) -> int:
    repo = DataRepo(args.dir)
    roles = [r.strip() for r in (args.roles or "").split(",") if r.strip()]
    unknown = set(roles) - set(ROLES)
    if unknown:
        print(f"Unbekannte Rollen: {', '.join(unknown)}. Möglich: {', '.join(ROLES)}")
        return 2
    if not Members(repo).get(args.member_id):
        print(f"Mitglied {args.member_id} nicht gefunden")
        return 2
    with repo.write(f"Login {args.username} erstellt (CLI)"):
        token = Users(repo).create(args.username, args.member_id, roles)
    print(f"Einladungslink: <BASIS-URL>/invite/{token}")
    return 0


def cmd_reset(args) -> int:
    repo = DataRepo(args.dir)
    with repo.write(f"Rücksetzlink für {args.username} (CLI)"):
        token = Users(repo).new_invite(args.username)
    print(f"Rücksetzlink: <BASIS-URL>/invite/{token}")
    return 0


def cmd_import(args) -> int:
    repo = DataRepo(args.dir)
    members = Members(repo)
    allowed = {k for k, __, ___ in SELF_FIELDS + BOARD_FIELDS}
    allowed |= {CUSTOM_PREFIX + f["key"] for f in custom_fields(repo.settings)}   # columns custom.<key>
    with open(args.csv, newline="", encoding="utf-8-sig") as fh:
        sample = fh.read(2048)
        fh.seek(0)
        dialect = csv.Sniffer().sniff(sample, delimiters=";,\t")
        rows = list(csv.DictReader(fh, dialect=dialect))
    count = 0
    with repo.write(f"{len(rows)} Mitglieder importiert (CLI)"):
        for row in rows:
            data = {k: v for k, v in row.items() if k in allowed and v}
            members.create(data)
            count += 1
    print(f"{count} Mitglieder importiert. Erlaubte Spalten: {', '.join(sorted(allowed))}")
    return 0


# demo association per language: (settings, people, texts)
DEMO = {
    "de": {
        "conductor": ("Dirigent", "Hans", "Taktstock", "Ausgleichskasse des Kantons Bern", "Beispiel Versicherung AG, Police 12.345"),
        "settings": {"name": "Musikverein Zäme", "street": "Dorfstrasse", "house_no": "1", "postcode": "3000",
                     "city": "Bern", "email": "vorstand@example.ch"},
        "street": "Bahnhofstrasse", "postcode": "3000", "city": "Bern",
        "functions": ["Präsidentin", "Kassier", "Revisorin"],
        "fields": [("Instrument", ["Trompete", "Klarinette", "Posaune", "Schlagzeug"]), "Uniform-Nr."],
        "household": ("Familie Beispiel-Jung", "Familienmitgliedschaft"),
        "texts": {"opening": "Eröffnungsbilanz", "fee": "Mitgliederbeitrag {year}", "rent": "Miete Probelokal Q1",
                  "landlord": "Gemeinde Bern", "concert": "Konzert Eintritte", "material": "Noten und Material",
                  "bank": "Bankspesen", "donation": "Spende Gönnerin", "projects": ["Jahreskonzert", "Sommerfest"],
                  "donor": ("Gertrud", "Gönner", "Lindenweg"), "company": "Bäckerei Beck AG",
                  "gift": "Spende Jahreskonzert", "claims": ["Notenständer für die Probe", "Zugbillett Probeweekend Thun"],
                  "receipt": "Quittung"},
        "group": {"name": "Festkomitee", "description": "Wir organisieren das Sommerfest.",
                  "subject": "Helferliste Sommerfest", "body": "Hallo zusammen\n\nTragt euch bitte bis Ende Monat "
                  "in die Helferliste ein. Danke!\n\nCarla", "meeting": "Sitzung Festkomitee",
                  "location": "Vereinslokal", "agenda": "1. Programm\n2. Helferliste\n3. Budget",
                  "poll": "Abschlussessen", "note": "Komme etwas später", "series": "Höck Festkomitee"},
        "event": {"title": "Sommerfest", "location": "Festplatz Dorfmatte, Bern",
                  "description": "Grill, Festwirtschaft und Platzkonzert des Musikvereins. Eintritt frei, Anmeldung für das Nachtessen.",
                  "guest": "Hans Gast"},
        "assembly": {"title": "Generalversammlung {year}", "location": "Restaurant Krone, Bern",
                     "note": "Anschliessend offeriert der Verein einen Apéro.", "chair": "Anna Muster",
                     "elected": "Anna Muster (Präsidentin), Beat Kassier (Kassier), Carla Revisorin (Revisorin)",
                     "excuse": "Bin in den Ferien"},
        "exemption": ("Der Musikverein Zäme ist von der Steuerverwaltung des Kantons Bern wegen Gemeinnützigkeit "
                      "von der Steuerpflicht befreit (Verfügung vom 1. März 2020). Spenden können nach den "
                      "Vorschriften von Bund und Kanton vom steuerbaren Einkommen abgezogen werden."),
        "signer": "Beat Kassier, Kassier",
        "inventory": [("Trompete Yamaha YTR-2330", "Instrumente", "YTR-551208", "850", "Probelokal", ""),
                      ("Uniform Grösse M", "Uniformen", "U-12", "320", "Kleiderschrank Probelokal", ""),
                      ("Notenständer (10 Stück)", "Material", "", "250", "Probelokal", ""),
                      ("Festzelt 6 × 12 m", "Material", "FZ-2019", "1800", "Lager Werkhof", "Aufbau mit 6 Personen")],
        "documents": {"statutes": ("Statuten", ["Art. 1 Name und Sitz: Unter dem Namen «Musikverein Zäme» besteht ein Verein im Sinne von Art. 60 ff. ZGB mit Sitz in Bern.",
                                                "Art. 2 Zweck: Der Verein pflegt die Blasmusik und tritt an Anlässen in der Gemeinde auf.",
                                                "Art. 3 Mitgliedschaft: Mitglied wird, wer den Beitritt erklärt und vom Vorstand aufgenommen wird.",
                                                "Art. 4 Austritt: Der Austritt ist auf Ende des Vereinsjahres mit einer Frist von sechs Monaten möglich (Art. 70 ZGB).",
                                                "Art. 5 Organe: Generalversammlung, Vorstand, Revisionsstelle."],
                                   "Gründungsversammlung", "Revision an der GV {year}: neuer Art. 4 Austritt"),
                      "regulation": ("Reglement Instrumentenausleihe", ["1. Der Verein leiht seinen Mitgliedern Instrumente und Uniformen aus.",
                                                                        "2. Wer ein Instrument ausleiht, trägt Sorge dazu und meldet Schäden sofort dem Vorstand.",
                                                                        "3. Beim Austritt wird alles Ausgeliehene zurückgegeben."]),
                      "minutes": ("Protokoll Vorstandssitzung Januar", ["Anwesend: Anna Muster, Beat Kassier", "1. Jahresprogramm: Konzert im Mai, Sommerfest im August.",
                                                                        "2. Finanzen: Der Kassier stellt die Beitragsrechnungen im Februar."])},
    },
    "fr": {
        "conductor": ("Direction musicale", "Jean", "Baguette", "Caisse cantonale vaudoise de compensation AVS", "Assurance Exemple SA, police 12.345"),
        "settings": {"name": "Fanfare Zäme", "street": "Rue du Village", "house_no": "1", "postcode": "1003",
                     "city": "Lausanne", "email": "comite@example.ch"},
        "street": "Avenue de la Gare", "postcode": "1003", "city": "Lausanne",
        "functions": ["Présidente", "Caissier", "Vérificatrice"],
        "fields": [("Instrument", ["Trompette", "Clarinette", "Trombone", "Batterie"]), "N° d'uniforme"],
        "household": ("Famille Beispiel-Jung", "Membre famille"),
        "texts": {"opening": "Bilan d'ouverture", "fee": "Cotisation {year}", "rent": "Loyer local de répétition T1",
                  "landlord": "Commune de Lausanne", "concert": "Entrées concert", "material": "Partitions et matériel",
                  "bank": "Frais bancaires", "donation": "Don d'une bienfaitrice", "projects": ["Concert annuel", "Fête d'été"],
                  "donor": ("Gertrude", "Bienfaitrice", "Chemin des Tilleuls"), "company": "Boulangerie Beck SA",
                  "gift": "Don concert annuel", "claims": ["Pupitre pour la répétition", "Billet de train week-end de répétition"],
                  "receipt": "Quittance"},
        "group": {"name": "Comité de la fête", "description": "Nous organisons la fête d'été.",
                  "subject": "Liste des bénévoles", "body": "Bonjour à tous\n\nMerci de vous inscrire sur la liste "
                  "des bénévoles d'ici la fin du mois.\n\nCarla", "meeting": "Séance du comité de la fête",
                  "location": "Local de la société", "agenda": "1. Programme\n2. Bénévoles\n3. Budget",
                  "poll": "Souper de clôture", "note": "J'arriverai un peu plus tard", "series": "Rencontre du comité de la fête"},
        "event": {"title": "Fête d'été", "location": "Place de fête, Berne",
                  "description": "Grillades, buvette et concert en plein air de la société de musique. Entrée libre, inscription pour le souper.",
                  "guest": "Jean Invité"},
        "assembly": {"title": "Assemblée générale {year}", "location": "Café de la Gare, Lausanne",
                     "note": "L'apéritif est ensuite offert par la société.", "chair": "Anna Muster",
                     "elected": "Anna Muster (présidente), Beat Kassier (caissier), Carla Revisorin (vérificatrice)",
                     "excuse": "Je suis en vacances"},
        "exemption": ("La Fanfare Zäme est exonérée de l'impôt par l'Administration cantonale des impôts du canton "
                      "de Vaud en raison de son but d'utilité publique (décision du 1er mars 2020). Les dons peuvent "
                      "être déduits du revenu imposable selon les dispositions fédérales et cantonales."),
        "signer": "Beat Kassier, caissier",
        "inventory": [("Trompette Yamaha YTR-2330", "Instruments", "YTR-551208", "850", "Local de répétition", ""),
                      ("Uniforme taille M", "Uniformes", "U-12", "320", "Armoire du local", ""),
                      ("Pupitres (10 pièces)", "Matériel", "", "250", "Local de répétition", ""),
                      ("Tente de fête 6 × 12 m", "Matériel", "FZ-2019", "1800", "Dépôt communal", "Montage à 6 personnes")],
        "documents": {"statutes": ("Statuts", ["Art. 1 Nom et siège: Sous le nom «Fanfare Zäme» existe une association au sens des art. 60 ss CC, dont le siège est à Lausanne.",
                                               "Art. 2 But: L'association cultive la musique de cuivres et se produit lors des manifestations de la commune.",
                                               "Art. 3 Qualité de membre: Devient membre qui déclare son adhésion et est admis·e par le comité.",
                                               "Art. 4 Démission: La démission est possible pour la fin de l'année sociale moyennant un préavis de six mois (art. 70 CC).",
                                               "Art. 5 Organes: assemblée générale, comité, vérificateurs·trices des comptes."],
                                   "Assemblée constitutive", "Révision par l'AG {year}: nouvel art. 4 Démission"),
                      "regulation": ("Règlement du prêt d'instruments", ["1. L'association prête des instruments et des uniformes à ses membres.",
                                                                         "2. Qui emprunte un instrument en prend soin et annonce tout dommage au comité.",
                                                                         "3. En cas de démission, tout ce qui a été prêté est rendu."]),
                      "minutes": ("Procès-verbal de la séance du comité de janvier", ["Présents: Anna Muster, Beat Kassier", "1. Programme annuel: concert en mai, fête d'été en août.",
                                                                                      "2. Finances: le caissier envoie les factures de cotisation en février."])},
    },
    "it": {
        "conductor": ("Direzione musicale", "Gianni", "Bacchetta", "Istituto delle assicurazioni sociali, Bellinzona", "Assicurazione Esempio SA, polizza 12.345"),
        "settings": {"name": "Società filarmonica Zäme", "street": "Via del Paese", "house_no": "1",
                     "postcode": "6900", "city": "Lugano", "email": "comitato@example.ch"},
        "street": "Via della Stazione", "postcode": "6900", "city": "Lugano",
        "functions": ["Presidente", "Cassiere", "Revisora dei conti"],
        "fields": [("Strumento", ["Tromba", "Clarinetto", "Trombone", "Batteria"]), "N. uniforme"],
        "household": ("Famiglia Beispiel-Jung", "Affiliazione famiglia"),
        "texts": {"opening": "Bilancio d'apertura", "fee": "Quota sociale {year}", "rent": "Affitto sala prove T1",
                  "landlord": "Città di Lugano", "concert": "Entrate concerto", "material": "Spartiti e materiale",
                  "bank": "Spese bancarie", "donation": "Donazione di una sostenitrice",
                  "projects": ["Concerto annuale", "Festa d'estate"],
                  "donor": ("Gertrude", "Sostenitrice", "Via dei Tigli"), "company": "Panetteria Beck SA",
                  "gift": "Donazione concerto annuale",
                  "claims": ["Leggio per le prove", "Biglietto del treno weekend di prove"],
                  "receipt": "Ricevuta"},
        "group": {"name": "Comitato della festa", "description": "Organizziamo la festa d'estate.",
                  "subject": "Lista dei volontari", "body": "Ciao a tutti\n\nIscrivetevi per favore nella lista "
                  "dei volontari entro la fine del mese. Grazie!\n\nCarla", "meeting": "Riunione del comitato della festa",
                  "location": "Locale della società", "agenda": "1. Programma\n2. Volontari\n3. Preventivo",
                  "poll": "Cena di chiusura", "note": "Arrivo un po' più tardi", "series": "Ritrovo del comitato della festa"},
        "event": {"title": "Festa d'estate", "location": "Piazza della festa, Berna",
                  "description": "Grigliata, buvette e concerto all'aperto della società di musica. Entrata libera, iscrizione per la cena.",
                  "guest": "Gianni Ospite"},
        "assembly": {"title": "Assemblea generale {year}", "location": "Ristorante Stazione, Lugano",
                     "note": "Segue un aperitivo offerto dalla società.", "chair": "Anna Muster",
                     "elected": "Anna Muster (presidente), Beat Kassier (cassiere), Carla Revisorin (revisora dei conti)",
                     "excuse": "Sono in vacanza"},
        "exemption": ("La Società filarmonica Zäme è esentata dall'imposta dalla Divisione delle contribuzioni del "
                      "Cantone Ticino per scopo di pubblica utilità (decisione del 1° marzo 2020). Le donazioni "
                      "possono essere dedotte dal reddito imponibile secondo le disposizioni federali e cantonali."),
        "signer": "Beat Kassier, cassiere",
        "inventory": [("Tromba Yamaha YTR-2330", "Strumenti", "YTR-551208", "850", "Sala prove", ""),
                      ("Uniforme taglia M", "Uniformi", "U-12", "320", "Armadio sala prove", ""),
                      ("Leggii (10 pezzi)", "Materiale", "", "250", "Sala prove", ""),
                      ("Tenda per feste 6 × 12 m", "Materiale", "FZ-2019", "1800", "Magazzino comunale", "Montaggio con 6 persone")],
        "documents": {"statutes": ("Statuto", ["Art. 1 Nome e sede: Con il nome «Società filarmonica Zäme» è costituita un'associazione ai sensi degli art. 60 segg. CC con sede a Lugano.",
                                               "Art. 2 Scopo: L'associazione coltiva la musica bandistica e si esibisce alle manifestazioni del comune.",
                                               "Art. 3 Affiliazione: Diventa socio/a chi dichiara l'adesione ed è ammesso/a dal comitato.",
                                               "Art. 4 Dimissioni: Le dimissioni sono possibili per la fine dell'anno sociale con un preavviso di sei mesi (art. 70 CC).",
                                               "Art. 5 Organi: assemblea generale, comitato, revisori dei conti."],
                                   "Assemblea costitutiva", "Revisione dell'AG {year}: nuovo art. 4 Dimissioni"),
                      "regulation": ("Regolamento prestito strumenti", ["1. L'associazione presta strumenti e uniformi ai suoi soci.",
                                                                        "2. Chi prende in prestito uno strumento ne ha cura e annuncia subito i danni al comitato.",
                                                                        "3. In caso di dimissioni si restituisce tutto ciò che è stato prestato."]),
                      "minutes": ("Verbale della seduta di comitato di gennaio", ["Presenti: Anna Muster, Beat Kassier", "1. Programma annuale: concerto a maggio, festa d'estate ad agosto.",
                                                                                  "2. Finanze: il cassiere invia le fatture delle quote a febbraio."])},
    },
    "en": {
        "conductor": ("Conductor", "John", "Baton", "Compensation office of the canton of Bern", "Example Insurance Ltd, policy 12.345"),
        "settings": {"name": "Zäme Music Society", "street": "Village Street", "house_no": "1", "postcode": "3000",
                     "city": "Bern", "email": "board@example.ch"},
        "street": "Station Road", "postcode": "3000", "city": "Bern",
        "functions": ["President", "Treasurer", "Auditor"],
        "fields": [("Instrument", ["Trumpet", "Clarinet", "Trombone", "Drums"]), "Uniform no."],
        "household": ("Beispiel-Jung family", "Family membership"),
        "texts": {"opening": "Opening balance", "fee": "Membership fee {year}", "rent": "Rehearsal room rent Q1",
                  "landlord": "City of Bern", "concert": "Concert tickets", "material": "Sheet music and material",
                  "bank": "Bank charges", "donation": "Donation from a patron", "projects": ["Annual concert", "Summer party"],
                  "donor": ("Gertrude", "Patron", "Linden Lane"), "company": "Beck Bakery Ltd",
                  "gift": "Donation annual concert", "claims": ["Music stand for rehearsals", "Train ticket rehearsal weekend"],
                  "receipt": "Receipt"},
        "group": {"name": "Party committee", "description": "We organise the summer party.",
                  "subject": "Helpers for the summer party", "body": "Hello everyone\n\nPlease add your name to the "
                  "list of helpers by the end of the month. Thanks!\n\nCarla", "meeting": "Party committee meeting",
                  "location": "Club room", "agenda": "1. Programme\n2. Helpers\n3. Budget",
                  "poll": "Closing dinner", "note": "I'll be a bit late", "series": "Party committee get-together"},
        "event": {"title": "Summer party", "location": "Festival ground, Bern",
                  "description": "Barbecue, bar and open-air concert of the band. Free entry, please sign up for dinner.",
                  "guest": "John Guest"},
        "assembly": {"title": "General assembly {year}", "location": "Restaurant Krone, Bern",
                     "note": "Drinks are on the society afterwards.", "chair": "Anna Muster",
                     "elected": "Anna Muster (president), Beat Kassier (treasurer), Carla Revisorin (auditor)",
                     "excuse": "On holiday"},
        "exemption": ("The Zäme Music Society is exempt from tax as a non-profit organisation by the tax "
                      "administration of the canton of Bern (ruling of 1 March 2020). Donations can be deducted "
                      "from taxable income under federal and cantonal rules."),
        "signer": "Beat Kassier, treasurer",
        "inventory": [("Trumpet Yamaha YTR-2330", "Instruments", "YTR-551208", "850", "Rehearsal room", ""),
                      ("Uniform size M", "Uniforms", "U-12", "320", "Rehearsal room wardrobe", ""),
                      ("Music stands (10)", "Equipment", "", "250", "Rehearsal room", ""),
                      ("Party tent 6 × 12 m", "Equipment", "FZ-2019", "1800", "Council depot", "Takes 6 people to set up")],
        "documents": {"statutes": ("Statutes", ["Art. 1 Name and seat: Under the name «Zäme Music Society» there is an association under Art. 60 ff. of the Swiss Civil Code, seated in Bern.",
                                                "Art. 2 Purpose: The association plays brass band music and performs at events in the municipality.",
                                                "Art. 3 Membership: Whoever declares to join and is admitted by the board becomes a member.",
                                                "Art. 4 Leaving: Members may leave at the end of the association year with six months' notice (Art. 70 CC).",
                                                "Art. 5 Bodies: general assembly, board, auditors."],
                                   "Founding assembly", "Revised by the general assembly {year}: new Art. 4 Leaving"),
                      "regulation": ("Instrument lending rules", ["1. The association lends instruments and uniforms to its members.",
                                                                  "2. Whoever borrows an instrument takes care of it and reports any damage to the board at once.",
                                                                  "3. On leaving, everything borrowed is returned."]),
                      "minutes": ("Minutes of the January board meeting", ["Present: Anna Muster, Beat Kassier", "1. Programme: concert in May, summer party in August.",
                                                                           "2. Finances: the treasurer sends the fee invoices in February."])},
    },
}


def _receipt_png(lines: list[str]) -> bytes:
    """A small picture of a receipt for the demo claims."""
    import io

    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (360, 220), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(20)
    except (ImportError, OSError, TypeError):   # Pillow without FreeType: the small bitmap font
        font = ImageFont.load_default()
    for i, line in enumerate(lines):
        draw.text((24, 24 + 34 * i), line, fill="black", font=font)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def _demo_inventory(repo: DataRepo, members: Members, items: list[tuple]) -> None:
    """Four items: the trumpet is with Dario, the uniform with Erika, the tent was lent to Anna and is back."""
    today = dt.date.today()
    keys = ("name", "category", "serial", "value", "location", "notes")
    trumpet, uniform, __, tent = [inventory.create(repo, dict(zip(keys, row))) for row in items]
    inventory.lend(repo, members, trumpet, "M0004", today - dt.timedelta(days=120))
    inventory.lend(repo, members, uniform, "M0005", today - dt.timedelta(days=200))
    inventory.lend(repo, members, tent, "M0001", today - dt.timedelta(days=40))
    inventory.give_back(repo, tent, today - dt.timedelta(days=37))


def _demo_pdf(title: str, lines: list[str]) -> bytes:
    """A one-page PDF for the demo documents."""
    import io
    import textwrap

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen.canvas import Canvas

    buf = io.BytesIO()   # Helvetica has the Latin-1 letters of the demo texts and keeps the files small
    c = Canvas(buf, pagesize=A4, invariant=1, pageCompression=1)   # compressed: git sees a binary file
    c.setTitle(title)
    y = A4[1] - 30 * mm
    c.setFont("Helvetica-Bold", 16)
    c.drawString(25 * mm, y, title)
    c.setFont("Helvetica", 10)
    for line in lines:
        y -= 4 * mm
        for part in textwrap.wrap(line, 95):
            y -= 5 * mm
            c.drawString(25 * mm, y, part)
    c.showPage()
    c.save()
    return buf.getvalue()


def _demo_documents(repo: DataRepo, d: dict) -> None:
    """The statutes in two versions (for all members), a regulation, and board minutes."""
    year = dt.date.today().year
    (title, articles, founding, revision), (rtitle, rules), (mtitle, minutes) = (
        d["statutes"], d["regulation"], d["minutes"])
    old = articles[:3] + articles[4:]   # the revision added the article on leaving
    statutes = documents.create(repo, {"title": title, "kind": "statutes", "date": f"{year - 6}-03-15",
                                       "visibility": "members", "note": founding},
                                f"{title} {year - 6}.pdf", _demo_pdf(title, old), by="M0001", user="anna")
    documents.add_version(repo, statutes, f"{title} {year - 1}.pdf", _demo_pdf(title, articles), by="M0001",
                          user="anna", date=f"{year - 1}-03-20", note=revision.format(year=year - 1))
    documents.create(repo, {"title": rtitle, "kind": "regulation", "date": f"{year - 2}-01-10", "visibility": "members"},
                     f"{rtitle}.pdf", _demo_pdf(rtitle, rules), by="M0001", user="anna")
    documents.create(repo, {"title": mtitle, "kind": "minutes", "date": f"{year}-01-15", "visibility": "board"},
                     f"{mtitle}.pdf", _demo_pdf(mtitle, minutes), by="M0002", user="beat")
    repo.save_settings({**repo.settings, "statutes_url": STATUTES_DOCUMENT})


def _demo_claims(repo: DataRepo, members: Members, ledger: Ledger, t: dict) -> None:
    """Two expense claims: Dario's waits for the treasurer, Erika's is approved and not paid yet."""
    today = dt.date.today()
    dario, erika = members.get("M0004"), members.get("M0005")
    for m, iban in ((dario, "CH9300762011623852957"), (erika, "CH5604835012345678009")):
        members.update(m["id"], {"iban": iban})
    for m, text, amount, days in ((erika, t["claims"][1], "32.40", 12), (dario, t["claims"][0], "48.00", 3)):
        day = max(today - dt.timedelta(days=days), dt.date(today.year, 1, 1))   # in the demo's year
        png = _receipt_png([t["receipt"], text[:28], f"{day:%d.%m.%Y}", f"CHF {amount}"])
        rec = expenses.submit(repo, members.get(m["id"]), date=day, amount=amount, text=text,
                              filename=f"{t['receipt'].lower()}.png", data=png, user=m["first_name"].lower())
        if m is erika:
            claim = expenses.get(repo, ledger, rec["id"])
            expenses.approve(repo, ledger, claim, m, account=ledger.by_number("4000"), user="beat")


def _demo_employment(repo: DataRepo, members: Members, ledger: Ledger, d: dict, bank: str) -> None:
    """A paid conductor (an external person, CHF 400 a month): the band is a culture association, so
    contributions are due from the first franc. January is booked and paid. FAK, administration
    costs and accident insurance are example rates."""
    year, canton = dt.date.today().year, {"de": "BE", "fr": "VD", "it": "TI", "en": "BE"}
    function, first, last, office, insurer = d["conductor"]
    lang = repo.settings.get("language", "de")
    repo.save_settings({**repo.settings, "employment": {
        "employer_kind": "culture", "compensation_office": office, "canton": canton[lang], "accident_insurer": insurer,
        "signer": d["signer"]}})
    employment_rates.save(repo, year, {"fak": "1.2", "admin": "3", "bu": "0.1", "nbu": "1.2"})
    person = employment.save_person(repo, {"first_name": first, "last_name": last, "street": d["street"], "house_no": "77",
                                           "postcode": d["postcode"], "city": d["city"], "birthdate": f"{year - 52}-06-14",
                                           "iban": "CH4509000000304567890", "language": lang})
    e = employment.create(repo, members, {"person": person["id"], "function": function, "start": f"{year}-01-01",
                                          "pay": {"type": "monthly", "rate": "400"}, "hours_per_week": "3",
                                          "ahv_number": "756.1234.5678.97", "informed_on": f"{year}-01-05"}, user="beat")
    made, __ = employment.run(repo, ledger, period=f"{year}-01", date=f"{year}-01-25", user="beat")
    numbers = employment.book(repo, ledger, members, [x["id"] for x in made if x["employment"] == e["id"]], user="beat")
    employment.pay(ledger, [employment.payslip(repo, ledger, n) for n in numbers], date=f"{year}-01-25",
                   money_account=bank, user="beat")


def _demo_donations(repo: DataRepo, members: Members, ledger: Ledger, d: dict, bank: str) -> None:
    """Two external donors (a person and a company) and a member who gave, with the receipt texts."""
    t, year, today = d["texts"], dt.date.today().year, dt.date.today()
    repo.save_settings({**repo.settings, "donation_exemption": d["exemption"], "donation_signer": d["signer"],
                        "supporter_levels": [{"key": "goenner", "label": _("Gönner/in"), "amount": "100", "months": 12},
                                             {"key": "patron", "label": _("Patronat"), "amount": "500", "months": 12}]})
    first, last, street = t["donor"]
    patron = donations.create(repo, {"first_name": first, "last_name": last, "street": street, "house_no": "3",
                                     "postcode": d["postcode"], "city": d["city"]})
    company = donations.create(repo, {"organisation": t["company"], "street": d["street"], "house_no": "40",
                                      "postcode": d["postcode"], "city": d["city"]})
    anna = members.get("M0001")
    for who, name, day, amount, text in ((patron, donations.donor_name(patron), (7, 1), 500, t["donation"]),
                                         (anna, full_name(anna), (9, 15), 100, t["gift"]),
                                         (company, donations.donor_name(company), (10, 1), 150, t["gift"])):
        when = min(dt.date(year, *day), today)
        donations.book(ledger, repo.settings, who["id"], name, date=when, amount=amount, money_account=bank,
                       text=text, user="beat")


def _demo_assemblies(repo: DataRepo, members: Members, g: dict) -> None:
    """Last general assembly with decisions and approved minutes, and the next one with the invitation sent."""
    today = dt.date.today()
    cfg = repo.settings
    voters = assembly.voters(members)
    emailed = [m["id"] for m in voters if m.get("email")]
    letters = [m["id"] for m in voters if not m.get("email")]
    past_day = today - dt.timedelta(days=60)
    data = {"title": g["title"].format(year=past_day.year), "start": f"{today + dt.timedelta(days=30)}T19:30",
            "end": "22:00", "location": g["location"], "note": g["note"]}
    a = assembly.create(repo, cfg, data, "anna")
    a["start"], a["end"] = f"{past_day}T19:30", f"{past_day}T22:00"   # the demo goes back in time
    invited_on = past_day - dt.timedelta(days=assembly.notice_days(cfg) + 5)
    __, text = assembly.invitation_text(cfg, a, None)
    a = assembly.invite(repo, a, cfg, emailed=emailed, letters=letters, text=text, user="anna", on=invited_on)
    a["invitations"][-1]["date"] = f"{invited_on}T10:00:00+01:00"
    a = assembly.reply(repo, a, "M0005", "no", g["excuse"], on=invited_on)
    present = [m["id"] for m in voters if m["id"] != "M0005"]
    a = assembly.set_attendance(repo, a, present, 2, {m["id"] for m in voters}, on=past_day)
    for it in a["agenda"]:
        if it["kind"] == "vote":
            counts = {"yes": len(present) - 1, "no": 0, "abstain": 1}
        elif it["kind"] == "election":
            counts = {"yes": len(present), "no": 0, "abstain": 0,
                      "text": g["elected"] if it["id"] == "t8" else "Dario Beispiel"}
        else:
            continue
        a = assembly.decide(repo, a, it["id"], counts, cfg, "anna", on=past_day)
    names = {m["id"]: f"{m['first_name']} {m['last_name']}" for m in members.all()}
    a = assembly.save_minutes(repo, a, assembly.draft_minutes(cfg, a, names, chair=g["chair"]), "anna", on=past_day)
    assembly.approve_minutes(repo, a, "anna", past_day + dt.timedelta(days=7), on=today)

    data = {"title": g["title"].format(year=today.year + 1 if today.month > 6 else today.year),
            "start": f"{today + dt.timedelta(days=45)}T19:30", "location": g["location"], "note": g["note"]}
    a = assembly.create(repo, cfg, data, "anna")
    __, text = assembly.invitation_text(cfg, a, None)
    a = assembly.invite(repo, a, cfg, emailed=emailed, letters=letters, text=text, user="anna")
    assembly.reply(repo, a, "M0001", "yes")
    assembly.reply(repo, a, "M0004", "yes")


def _demo_group(repo: DataRepo, members: Members, users: Users, g: dict) -> None:
    """A working group with a message, a meeting with answers and a date poll (dates from today on)."""
    groups = Groups(repo, members, users)
    group = groups.create(g["name"], key="fest", description=g["description"])
    groups.update(group, members=["M0002", "M0004", "M0005"], leaders=["M0003"])
    groups.add_message(group, "M0003", "Carla Revisorin", g["subject"], g["body"])
    day = dt.date.today() + dt.timedelta(days=14)
    m = groups.create_meeting(group, {"title": g["meeting"], "location": g["location"], "agenda": g["agenda"],
                                      "start": f"{day}T19:30", "end": f"{day}T21:00"}, "M0003")
    groups.reply(group, m["id"], "M0003", "yes")
    groups.reply(group, m["id"], "M0002", "yes")
    groups.reply(group, m["id"], "M0005", "maybe", g["note"])
    days = [dt.date.today() + dt.timedelta(days=n) for n in (30, 32, 37)]
    poll = groups.create_meeting(group, {"title": g["poll"], "location": g["location"],
                                         "options": [{"start": f"{x}T19:00"} for x in days]}, "M0003")
    groups.vote(group, poll["id"], "M0002", ["o1", "o3"])
    groups.vote(group, poll["id"], "M0005", ["o3"])
    # a monthly get-together on the same weekday (e.g. the first Tuesday), for half a year
    first = dt.date.today() + dt.timedelta(days=7)
    groups.create_meeting(group, {"title": g["series"], "location": g["location"], "start": f"{first}T20:00",
                                  "end": f"{first}T21:30", "repeat": {"freq": "monthly-day",
                                                                      "until": str(first + dt.timedelta(days=183))}},
                          "M0003")


def _demo_event(repo: DataRepo, members: Members, e: dict) -> None:
    """A public event of the working group with places, a waiting list and two sign-ups."""
    day = dt.date.today() + dt.timedelta(days=60)
    ev = events.create(repo, {"title": e["title"], "location": e["location"], "description": e["description"],
                              "start": f"{day}T17:00", "end": f"{day}T23:30", "places": 120, "waitlist": True,
                              "public": True, "group": "fest"}, "M0003")
    dario = members.get("M0004")
    events.sign_up(repo, ev, {"name": full_name(dario), "email": dario["email"], "people": 2}, "M0004")
    events.sign_up(repo, ev, {"name": e["guest"], "email": "gast@example.org", "people": 4})
    return ev


def _demo_twint(repo: DataRepo, ledger: Ledger, ev: dict) -> None:
    """A TWINT code for the public event (a made-up link: real ones come from TWINT's portal)."""
    from .modules.twint import core as twint

    twint.create(repo, ledger, {"name": ev["title"], "link": "https://example.org/twint-demo", "event": ev["id"],
                                "group": "fest"}, user="beat")


def cmd_archive(args) -> int:
    """Archive the PDF of every invoice and reminder that has none yet (e.g. from before Zäme archived them)."""
    from .modules.invoices import archive

    repo = DataRepo(args.dir)
    ledger = Ledger(repo)
    todo, sent = archive.missing(repo, ledger), archive.missing_reminders(repo)
    if not todo and not sent:
        print("Alle Rechnungen und Mahnungen sind archiviert.")
        return 0
    if args.dry_run:
        invoices = ", ".join(i.number for i in todo) or "–"
        letters = ", ".join(f"{e['invoice']}-{e['level']}" for e in sent) or "–"
        print(f"Ohne archiviertes PDF: {len(todo)} Rechnungen ({invoices}), {len(sent)} Mahnungen ({letters})")
        return 0
    if not archive.ready(repo):
        print("Fehler: QR-Einstellungen unvollständig (IBAN, Adresse des Vereins).", file=sys.stderr)
        return 1
    note = archive.later_note(repo, dt.date.today())
    with repo.write(f"PDFs nachträglich archiviert: {len(todo)} Rechnungen, {len(sent)} Mahnungen"):
        done = archive.archive(repo, ledger, todo, note=note)
        done_rem = archive.archive_reminders(repo, ledger, sent, note=note)
    print(f"{len(done)} Rechnungs- und {len(done_rem)} Mahnungs-PDFs archiviert "
          "(mit Vermerk: heutige Adressen, Beträge wie damals).")
    return 0


def cmd_demo(args) -> int:
    """Create a demo association with members, logins and bookings (in German, French or English)."""
    year = dt.date.today().year
    lang = i18n.normalize(args.lang) or i18n.DEFAULT
    d = DEMO[lang]
    t = d["texts"]
    (instrument, choices), uniform = d["fields"]
    fields = [{"key": "instrument", "label": instrument, "type": "choice", "options": choices,
               "member_visible": True, "member_editable": True},
              {"key": "uniform", "label": uniform, "type": "text", "member_visible": True}]
    repo = DataRepo.create(args.dir, {**d["settings"], "iban": "CH4431999123000889012", "language": lang,
                                      "modules": {k: k != "applications" for k in modules.MODULES},
                                      "member_fields": fields})
    members, users, ledger = Members(repo), Users(repo), Ledger(repo)
    f = d["functions"]
    people = [
        ("Anna", "Muster", "anna@example.ch", "aktiv", f[0], ["admin", "board"]),
        ("Beat", "Kassier", "beat@example.ch", "aktiv", f[1], ["treasurer", "board"]),
        ("Carla", "Revisorin", "carla@example.ch", "passiv", f[2], ["auditor"]),
        ("Dario", "Beispiel", "dario@example.ch", "aktiv", "", []),
        ("Erika", "Jung", "erika@example.ch", "jugend", "", []),
        ("Fritz", "Ehrenmann", "", "ehren", "", None),
    ]
    with i18n.using(lang), repo.write("Demo-Daten angelegt"):
        for i, (first, last, email, cat, func, roles) in enumerate(people):
            m = members.create({"first_name": first, "last_name": last, "email": email, "category": cat,
                                "function": func, "street": d["street"], "house_no": str(10 + i),
                                "postcode": d["postcode"], "city": d["city"], "joined": f"{year - 3 + i % 3}-01-01",
                                **({"custom.instrument": choices[i % len(choices)], "custom.uniform": str(11 + i)}
                                   if cat in ("aktiv", "jugend") else {})})
            if roles is not None:
                users.create(first.lower(), m["id"], roles, password="demo-passwort-1")
        n = ledger.by_number
        bank, cash = n(1020), n(1000)
        # the normal IBAN of the bank account (pays the expense claims; the QR-IBAN only receives)
        repo.save_settings({**repo.settings, "bank_accounts": {"CH5209000000250012345": bank}})
        ledger.book(f"{year}-01-01", t["opening"], [(bank, 4200), (cash, 150), (n(2800), -4350)])
        for m in members.current(dt.date(year, 2, 1)):
            fee = repo.settings["categories"][m["category"]]["fee"]
            if to_money(fee) > 0:
                ledger.create_invoice(m, fee, f"{year}-02-01", t["fee"].format(year=year),
                                      f"{year}-03-31", extra_meta={"period": str(year)})
        for inv in ledger.invoices()[:3]:
            ledger.record_payment(inv.number, f"{year}-02-20", None, bank)
        ledger.book(f"{year}-03-05", t["rent"], [(n(6000), 600), (bank, -600)], payee=t["landlord"])
        # two projects (cost centres): the concert's income and costs are booked on its tag
        concert, party = t["projects"]
        repo.save_settings({**repo.settings, "projects": [{"key": "konzert", "label": concert},
                                                          {"key": "sommerfest", "label": party}]})
        ledger.book(f"{year}-05-20", t["concert"], [(cash, 1280), (n(3400), -1280)], tags=["projekt-konzert"])
        ledger.book(f"{year}-05-21", t["material"], [(n(4400), 245.50), (cash, -245.50)], tags=["projekt-konzert"])
        ledger.book(f"{year}-06-30", t["bank"], [(n(6900), 12), (bank, -12)])
        _demo_donations(repo, members, ledger, d, bank)
        _demo_group(repo, members, users, d["group"])
        _demo_twint(repo, ledger, _demo_event(repo, members, d["event"]))
        # two members share their contact data: Dario with his groups, Erika with all members
        addressbooks.save(members, "M0004", "groups", ["email", "phone"])
        addressbooks.save(members, "M0005", "members", ["email"])
        _demo_claims(repo, members, ledger, t)
        _demo_employment(repo, members, ledger, d, bank)
        _demo_assemblies(repo, members, d["assembly"])
        # a family: one invoice for both from the next fee run on (this year's went out singly)
        household, family = d["household"]
        repo.save_settings({**repo.settings, "categories": {
            **repo.settings["categories"], "familie": {"label": family, "fee": "80.00", "household": True}}})
        households.create(repo, members, household, ["M0004", "M0005"])
        _demo_inventory(repo, members, d["inventory"])
        _demo_documents(repo, d["documents"])
        budget.save(repo, ledger, str(year), {n(3000): "250", n(3100): "400", n(3400): "1200", n(4400): "300",
                                              n(6000): "1200", n(6900): "30"})
    print(f"Demo-Verein in {repo.path} angelegt.")
    print("Logins (Passwort jeweils 'demo-passwort-1'): anna (Admin/Vorstand), beat (Kassier), "
          "carla (Revisorin), dario (Mitglied), erika (Mitglied)")
    print(f"Starten mit:  zaeme serve {args.dir}  (und im Ordner frontend/: npm run dev)")
    return 0


def cmd_modules(args) -> int:
    """List the modules, or put the frontends of the external ones into the SPA's source tree."""
    import shutil
    from pathlib import Path

    cfg = load_config()
    installed = modules.installed()
    if getattr(args, "all_installed", False):
        cfg.modules.external = sorted({ep.name for ep in installed})
    modules.activate(cfg)
    if args.action == "list":
        allowed = set(modules.allowlist(cfg))
        for m in modules.MODULES.values():
            kind = f"extern {m.package} {m.version}".rstrip() if m.external else "eingebaut"
            state = f"DEFEKT: {m.broken} {m.detail}".rstrip() if m.broken else "ok"
            print(f"{m.key:16} {kind:32} {state}")
        for ep in installed:
            if ep.name not in allowed:
                print(f"{ep.name:16} {'extern, nicht freigegeben':32} (modules.external)")
        return 0
    target = Path(args.frontend) / "src" / "modules" / "external"
    target.mkdir(parents=True, exist_ok=True)
    for old in target.iterdir():   # what is there is from the last run: replaced, never merged
        if old.name == "README.md":
            continue
        if old.is_symlink() or old.is_file():
            old.unlink()
        else:
            shutil.rmtree(old)
    done = []
    for m in modules.MODULES.values():
        if not m.external or not m.frontend:
            continue
        if m.broken:
            print(f"{m.key}: übersprungen ({m.broken} {m.detail})".rstrip(), file=sys.stderr)
            continue
        src = modules.resource_dir(m.frontend)
        if src is None or not (src / "index.tsx").is_file():
            print(f"{m.key}: kein Frontend gefunden ({m.frontend})", file=sys.stderr)
            continue
        if args.link:
            (target / m.key).symlink_to(src.resolve(), target_is_directory=True)
        else:
            shutil.copytree(src, target / m.key, ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
        done.append(m.key)
    print(f"Frontends in {target}: {', '.join(done) or 'keine'}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="zaeme", description="Zäme – Vereinsverwaltung mit beancount und git")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="Neues Datenverzeichnis anlegen")
    s.add_argument("dir", nargs="?", help="Datenverzeichnis (sonst data_dir aus der Konfiguration)")
    s.add_argument("--if-empty", action="store_true",
                   help="Nur anlegen, wenn noch keine Daten da sind (Werte aus ZAEME_SEED__*); für Container")
    s.add_argument("--name", help="Name des Vereins")
    s.add_argument("--first"); s.add_argument("--last"); s.add_argument("--email")
    s.add_argument("--username"); s.add_argument("--password")
    s.add_argument("--lang", choices=list(i18n.LANGUAGES),
                   help="Standardsprache des Vereins (Kategorien, Kontenplan, Anmeldeseite)")
    s.add_argument("--modules", help="Eingeschaltete Module, kommagetrennt, 'all' oder 'none' "
                                     f"({', '.join(modules.MODULES)}, freigegebene externe "
                                     "aus modules.external; Standard: invoices)")
    s.set_defaults(func=cmd_init)

    s = sub.add_parser("serve", help="API-Server starten (Konfiguration: config.yaml, .env, ZAEME_*)")
    s.add_argument("dir", nargs="?", help="Datenverzeichnis (sonst data_dir aus der Konfiguration)")
    s.add_argument("--host")
    s.add_argument("--port", type=int)
    s.add_argument("--base-url", help="Öffentliche URL, z.B. https://verein.example.ch (für Einladungslinks)")
    s.add_argument("--debug", action="store_true")
    s.add_argument("--forwarded-allow-ips", help="IPs des Reverse-Proxys, dessen X-Forwarded-* Header vertraut wird")
    s.set_defaults(func=cmd_serve)

    s = sub.add_parser("check", help="Buchhaltung und git-Integrität prüfen")
    s.add_argument("dir")
    s.set_defaults(func=cmd_check)

    s = sub.add_parser("migrate", help="Datendateien eines älteren Datenverzeichnisses von JSON in YAML umwandeln "
                                       "(ein Commit; passiert auch beim Start von API und Worker)")
    s.add_argument("dir")
    s.add_argument("--dry-run", action="store_true", help="Nur anzeigen, welche Dateien umgewandelt würden")
    s.set_defaults(func=cmd_migrate)

    s = sub.add_parser("adduser", help="Login für ein Mitglied erstellen")
    s.add_argument("dir"); s.add_argument("member_id"); s.add_argument("username")
    s.add_argument("--roles", help=f"Kommagetrennt: {', '.join(ROLES)}")
    s.set_defaults(func=cmd_adduser)

    s = sub.add_parser("reset-password", help="Rücksetzlink für ein Login erzeugen")
    s.add_argument("dir"); s.add_argument("username")
    s.set_defaults(func=cmd_reset)

    s = sub.add_parser("import-members", help="Mitglieder aus CSV importieren")
    s.add_argument("dir"); s.add_argument("csv")
    s.set_defaults(func=cmd_import)

    s = sub.add_parser("archive-invoices", help="Fehlende Rechnungs-PDFs archivieren (ältere Rechnungen)")
    s.add_argument("dir")
    s.add_argument("--dry-run", action="store_true", help="Nur anzeigen, welche fehlen")
    s.set_defaults(func=cmd_archive)

    s = sub.add_parser("demo", help="Demo-Verein zum Ausprobieren anlegen")
    s.add_argument("dir")
    s.add_argument("--lang", default="de", choices=list(i18n.LANGUAGES), help="Sprache des Demo-Vereins")
    s.set_defaults(func=cmd_demo)

    s = sub.add_parser("modules", help="Module: anzeigen, Frontends externer Module in den SPA-Quellbaum legen")
    msub = s.add_subparsers(dest="action", required=True)
    m = msub.add_parser("list", help="Alle Module mit Zustand (eingebaut, extern, defekt, nicht freigegeben)")
    m.set_defaults(func=cmd_modules)
    m = msub.add_parser("frontend", help="Frontends der freigegebenen externen Module nach "
                                         "<frontend>/src/modules/external/<key>/ kopieren (vor npm run build)")
    m.add_argument("frontend", help="Der Ordner frontend/ von Zäme")
    m.add_argument("--link", action="store_true", help="Verknüpfen statt kopieren (Entwicklung eines Moduls)")
    m.add_argument("--all-installed", action="store_true",
                   help="Alle installierten externen Module, nicht nur die freigegebenen (Docker-Build)")
    m.set_defaults(func=cmd_modules)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except (RepoError, ValueError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
