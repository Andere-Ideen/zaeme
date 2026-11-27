import { For, Show } from "solid-js";
import { api } from "../api";
import { useData } from "../data";
import { N_, t, tHtml } from "../i18n";
import { can, has, session } from "../session";
import { useTitle } from "../title";
import { ModuleHelp } from "../components/ModuleSlots";

const html = (msg: string) => <li innerHTML={tHtml(msg)} />;

/** One help card; ``items`` are German source texts with markup (``N_``), translated on display. */
function Topic(props: { id: string; title: string; items: string[] }) {
  return (
    <section class="card prose" id={`help-${props.id}`}>
      <h2>{props.title}</h2>
      <ul><For each={props.items}>{html}</For></ul>
    </section>
  );
}

/** "Über Zäme": the version and where the source is, also of every installed extension (AGPL §13). */
function About() {
  // never breaks the help page: without an answer the card shows the version from the session
  const info = useData(() => api.get("/api/instance").catch(() => null));
  const extensions = () => info()?.modules ?? [];
  return (
    <section class="card prose" id="about">
      <h2>{t("Über Zäme")}</h2>
      <p class="small">{t("Zäme %(version)s ist freie Software (AGPL-3.0-or-later).", { version: info()?.version ?? session()?.version })}</p>
      <Show when={info()?.source_url}>
        <p class="small">{t("Quellcode dieser Instanz:")} <a href={info()?.source_url} rel="noopener">{info()?.source_url}</a></p>
      </Show>
      <Show when={extensions().length}>
        <h3>{t("Erweiterungen")}</h3>
        <ul class="small">
          <For each={extensions()}>
            {(m) => <li>{m.package || m.key} {m.version}: <a href={m.source_url} rel="noopener">{m.source_url}</a></li>}
          </For>
        </ul>
      </Show>
    </section>
  );
}

/** The help page: the basics for everybody, and one card per optional module that is switched on. */
export default function Help() {
  useTitle(() => t("Hilfe"));
  return (
    <>
      <h1>{t("Hilfe")}</h1>
      <div class="grid two">
        <section class="card prose">
          <h2>{t("Für Mitglieder")}</h2>
          <ul>
            <For each={[
              N_("<strong>Meine Daten</strong>: Adresse, E-Mail und Telefon selbst aktuell halten."),
              N_("<strong>Rechnungen</strong>: Offene Beiträge mit QR-Zahlteil ansehen, drucken oder im E-Banking scannen."),
              N_("<strong>Datenexport</strong>: Alle über dich gespeicherten Daten als Datei (Auskunftsrecht, Art. 25 DSG)."),
              N_("<strong>Austritt</strong>: Online erklären; das Austrittsdatum wird nach Gesetz/Statuten berechnet (Art. 70 ZGB)."),
            ]}>{html}</For>
          </ul>
          <p>{t("Andere Mitglieder und die Buchhaltung siehst du nur, wenn dir der Vorstand eine entsprechende Rolle gibt.")}</p>
        </section>
        <section class="card prose">
          <h2>{t("Für Vorstand & Kasse")}</h2>
          <ol>
            <For each={[
              N_("<strong>Einstellungen</strong>: Adresse, IBAN, Kategorien und Beiträge erfassen."),
              N_("<strong>Mitglieder</strong> erfassen und ihnen ein <strong>Login</strong> (Einladungslink) geben."),
              N_("<strong>Eröffnung</strong>: Anfangsbestände per Umbuchung «Bank an Vereinsvermögen» buchen."),
              N_("<strong>Rechnungen</strong>: Jahresbeiträge mit einem Klick verrechnen, Zahlungen erfassen."),
              N_("<strong>Einnahmen/Ausgaben</strong> laufend buchen, Belege hochladen."),
              N_("<strong>Jahresrechnung</strong> drucken, von den Revisoren prüfen lassen, der Versammlung vorlegen, dann <strong>Jahresabschluss</strong>."),
            ]}>{html}</For>
          </ol>
          <p class="small" innerHTML={tHtml("Welche Teile eingeschaltet sind, wählt die Administration unter <a href=\"%(url)s\">Module</a>; diese Hilfe zeigt nur, was eingeschaltet ist.", { url: "/admin/modules" })} />
        </section>

        <Topic id="totp" title={t("Zwei-Faktor-Anmeldung")} items={[
          N_("Unter <strong>Meine Daten → Passwort ändern</strong> schaltest du sie ein: QR-Code mit einer Authenticator-App scannen, dann fragt das Login zusätzlich nach einem sechsstelligen Code."),
          N_("Empfohlen für Kasse und Administration: Buchhaltung und Mitgliederliste sind die heikelsten Daten."),
          N_("Die <strong>Ersatzcodes</strong> sicher aufbewahren; jeder funktioniert einmal. Sind Handy und Codes weg, setzt die Administration die Zwei-Faktor-Anmeldung unter «Logins» zurück."),
        ]} />

        <Show when={has("groups")}>
          <Topic id="groups" title={t("Gruppen & Termine")} items={[
            N_("<strong>Gruppen</strong>: Arbeitsgruppen mit Nachrichten und Sitzungen; automatische Gruppen (z.B. nach Kategorie) füllen sich von selbst."),
            N_("<strong>Termine</strong>: zu- oder absagen; mit einer <strong>Terminumfrage</strong> findet die Gruppe ein Datum, das allen passt."),
            N_("<strong>Kalender-Abo</strong>: Unter «Termine» gibt es einen persönlichen Link, mit dem dein Kalender alle Termine deiner Gruppen zeigt."),
            N_("<strong>Serien</strong>: Ein Termin kann sich wöchentlich, alle zwei Wochen oder monatlich wiederholen; einzelne Daten lassen sich auslassen."),
          ]} />
        </Show>

        <Show when={has("addressbooks")}>
          <Topic id="addressbooks" title={t("Adressbücher")} items={[
            N_("Unter <strong>Adressbücher</strong> gibt es für jede deiner Gruppen ein Adressbuch zum Herunterladen (.vcf), für das Telefon oder das Mailprogramm."),
            N_("Deine Kontaktdaten sieht nur der Vorstand, bis du unter «Wer sieht meine Kontaktdaten?» deine Gruppen oder alle Mitglieder wählst, und nur die Angaben, die du ankreuzt."),
          ]} />
        </Show>

        <Show when={has("events")}>
          <Topic id="events" title={t("Anlässe")} items={[
            N_("Unter <strong>Anlässe</strong> meldest du dich für Konzerte, Kurse und Feste an, mit der Anzahl Personen; ändern oder abmelden kannst du dich bis zum Anmeldeschluss."),
            N_("Ist ein Anlass ausgebucht, kommst du auf die Warteliste und rückst automatisch nach, sobald ein Platz frei wird."),
            N_("Der Vorstand und die Leitung der Gruppe schreiben Anlässe aus und sehen die Anmeldeliste. Öffentliche Anlässe haben eine Anmeldeseite für Gäste ohne Login; deren Angaben werden nach dem Anlass gelöscht."),
          ]} />
        </Show>

        <Show when={has("expenses")}>
          <Topic id="expenses" title={t("Spesen")} items={[
            N_("<strong>Einreichen</strong>: Unter «Spesen» Betrag, Datum, Zweck und die Quittung (PDF oder Foto) hochladen. Für die Überweisung braucht es deine IBAN unter «Meine Daten»."),
            N_("<strong>Zurückziehen</strong>: Solange die Spesen nicht entschieden sind, kannst du sie selbst zurückziehen."),
            N_("<strong>Kasse</strong>: Unter «Buchhaltung → Spesen» genehmigen (bucht Aufwand an eine Verbindlichkeit gegenüber dem Mitglied) oder mit Grund ablehnen; neue Spesen erscheinen auf der Übersicht und kommen, wenn E-Mail eingeschaltet ist, auch per E-Mail."),
            N_("<strong>Auszahlen</strong>: Eine Zahlungsdatei (pain.001) fürs E-Banking erstellen und danach die Auszahlungen buchen; der Bankimport erkennt sie auch selbst."),
          ]} />
        </Show>

        <Show when={has("assembly")}>
          <Topic id="assembly" title={t("Generalversammlung")} items={[
            N_("<strong>Mitglieder</strong>: Unter «GV» Einladung und Traktanden ansehen und sich an- oder abmelden."),
            N_("<strong>Vorstand</strong>: Traktanden erfassen, fristgerecht per Brief oder E-Mail einladen, Präsenzliste drucken, Abstimmungen und Wahlen festhalten und das Protokoll erstellen."),
            N_("Beschlüsse nur über angekündigte Traktanden (Art. 67 Abs. 3 ZGB); es gilt die Mehrheit der anwesenden Mitglieder (Art. 67 Abs. 2 ZGB), soweit die Statuten nichts anderes sagen."),
          ]} />
        </Show>

        <Show when={has("mail")}>
          <Topic id="circulars" title={t("Rundschreiben")} items={[
            N_("<strong>Vorstand</strong>: Unter «Mitglieder» nach Status, Kategorie oder Gruppe filtern und «E-Mail an diese Auswahl» schreiben. Vor dem Senden siehst du, wer sie bekommt und wer nicht."),
            N_("<strong>Mitglieder</strong>: Wer keine Rundschreiben will, wählt unter «Meine Daten» «Keine Rundschreiben per E-Mail»."),
          ]} />
        </Show>

        <Show when={has("households")}>
          <Topic id="households" title={t("Haushalte")} items={[
            N_("Unter <strong>Mitglieder → Haushalte</strong> Mitglieder zu einem Haushalt mit einer Kontaktperson zusammenfassen."),
            N_("Der Beitragslauf schickt eine Rechnung pro Haushalt an die Kontaktperson; die anderen sehen sie unter «Meine Daten»."),
          ]} />
        </Show>

        <Show when={has("inventory")}>
          <Topic id="inventory" title={t("Inventar")} items={[
            N_("Unter <strong>Inventar</strong> im Menü (auch <strong>Mitglieder → Inventar</strong>) erfasst der Vorstand Instrumente, Kostüme und Material mit Seriennummer, Wert und Standort."),
            N_("<strong>Ausleihen</strong>: Auf der Seite des Gegenstands das Mitglied und das Datum wählen; bei der Rückgabe «Rückgabe erfassen». Frühere Ausleihen bleiben sichtbar."),
            N_("<strong>Mitglieder</strong> sehen unter «Meine Daten», was sie ausgeliehen haben. Was nicht mehr da ist, wird ausgemustert statt gelöscht."),
          ]} />
        </Show>

        <Show when={has("documents")}>
          <Topic id="documents" title={t("Dokumente")} items={[
            N_("Unter <strong>Dokumente</strong> legt der Vorstand Statuten, Reglemente, Protokolle und Jahresberichte ab, mit Titel, Art, Datum und Sichtbarkeit (nur Vorstand oder alle Mitglieder)."),
            N_("<strong>Neue Fassung</strong>: Auf der Seite des Dokuments hochladen; frühere Fassungen bleiben mit Datum und Person erhalten und lassen sich weiterhin öffnen."),
            N_("<strong>Statuten</strong>: Unter Einstellungen kann der Link zu den Statuten auf die gültigen Statuten zeigen; die Online-Anmeldung verlinkt sie dann auch."),
          ]} />
        </Show>

        <Show when={has("tokens") && can("tokens.manage")}>
          <Topic id="tokens" title={t("API-Tokens")} items={[
            N_("Unter <strong>API-Tokens</strong> ein Token für ein anderes Programm erstellen (Tabelle, Skript, Website): Name, was es lesen darf, Ablaufdatum. Es wird nur einmal angezeigt."),
            N_("Ein Token kann nur lesen, nie ändern, und nie mehr als dein Login. Nicht mehr gebraucht? «Token widerrufen»; die Liste zeigt, wann jedes zuletzt benutzt wurde."),
            N_("Ein neues Passwort, eine Änderung der Zwei-Faktor-Anmeldung oder der Verlust der Rolle beenden deine Tokens («beendet» in der Liste): dann ein neues erstellen."),
          ]} />
        </Show>

        <Show when={has("oidc") && session()?.oidc}>
          <Topic id="oidc" title={t("Anmeldung mit OpenID Connect")} items={[
            N_("<strong>Verknüpfen</strong>: Unter <strong>Meine Daten</strong> mit deinem Passwort bestätigen und dich beim Anmeldedienst anmelden. Danach genügt auf der Anmeldeseite «Anmelden mit …»."),
            N_("Rollen und Zwei-Faktor-Anmeldung bleiben in Zäme: ist die Zwei-Faktor-Anmeldung eingeschaltet, fragt Zäme nach dem Anmeldedienst trotzdem nach dem Code."),
          ]} />
        </Show>

        <Show when={has("budget")}>
          <Topic id="budget" title={t("Budget")} items={[
            N_("Unter <strong>Buchhaltung → Budget</strong> pro Geschäftsjahr einen Betrag je Konto erfassen oder das Budget des Vorjahrs übernehmen."),
            N_("Die Jahresrechnung zeigt Budget und Abweichung neben den Ist-Zahlen."),
          ]} />
        </Show>

        <Show when={can("finance.read")}>
          <Topic id="projects" title={t("Projekte")} items={[
            N_("Projekte (Kostenstellen, z.B. ein Konzert oder das Lager) unter <strong>Buchhaltung → Projekte</strong> anlegen und beim Buchen wählen."),
            N_("Das Ergebnis pro Projekt steht auf derselben Seite und in der Jahresrechnung. Ein falsches Projekt wird beim Beleg mit Storno und neuer Buchung korrigiert."),
          ]} />
        </Show>

        <Show when={has("donations")}>
          <Topic id="donations" title={t("Spenden")} items={[
            N_("<strong>Kasse</strong>: Unter «Buchhaltung → Spenden» Spenden von Mitgliedern oder externen Spender·innen buchen."),
            N_("<strong>Spendenbestätigung</strong>: einmal im Jahr als PDF für alle oder einzeln; Mitglieder finden ihre eigene unter «Meine Daten»."),
            N_("<strong>Unterstützer/innen</strong>: Stufen mit Mindestbetrag in den letzten Monaten, wahlweise nur für ein Projekt; Zäme zeigt, wer welche Stufe hat und bis wann."),
          ]} />
        </Show>

        <Show when={has("twint")}>
          <Topic id="twint" title={t("TWINT")} items={[
            N_("Den <strong>TWINT-Code</strong> oder Zahlungslink erstellt der Verein kostenlos im TWINT-Portal, einen pro Zweck; Zäme zeigt ihn auf der Seite der Gruppe oder des Anlasses und als Plakat."),
            N_("<strong>Auszahlung buchen</strong>: Aus der Abrechnung von TWINT pro Code den Bruttobetrag und die Gebühr eintragen; der Bankimport bucht danach die Gutschrift auf das Durchlaufkonto TWINT."),
          ]} />
        </Show>

        <Show when={has("employment") && (can("employment.read") || can("finance.read"))}>
          <Topic id="employment" title={t("Anstellungen & Löhne")} items={[
            N_("<strong>Ist es ein Lohn?</strong> Echte Kosten und Pauschalspesen in den Grenzen sind Spesen; Selbständige für einzelne Anlässe stellen Rechnung. Alles andere, was für Arbeit bezahlt wird, ist AHV-Lohn, auch eine «Entschädigung»."),
            N_("<strong>CHF 2'500</strong>: Bis zu diesem Lohn im Jahr zahlt ein Verein keine Beiträge, ausser die Person verlangt sie. Wird die Grenze überschritten, ist das ganze Jahr beitragspflichtig. Chöre, Orchester, Theater, Tanz und Museen sind davon ausgenommen: Beiträge ab dem ersten Franken (Merkblatt 2.04)."),
            N_("<strong>Alter</strong>: AHV ab 1. Januar nach dem 17. Geburtstag; ab Referenzalter keine ALV und ein Freibetrag von CHF 1'400 im Monat (Merkblatt 2.01). Unfallversichert ist jede angestellte Person."),
            N_("<strong>Ablauf</strong>: Anstellung erfassen, im Lohnlauf Entwürfe erstellen, prüfen und buchen, die Zahlungsdatei im E-Banking hochladen; der Bankimport bucht die Auszahlungen. Im Januar die Lohnmeldung an die Ausgleichskasse und die Angaben für die Lohnausweise."),
            N_("<strong>Vereinfachtes Verfahren</strong> (Merkblatt 2.07): für kleine Lohnsummen, mit 5 % Quellensteuer. Über den Grenzen, mit Quellensteuer nach Tarif oder einer Pensionskasse ist ein Lohnprogramm oder eine Treuhand die bessere Wahl."),
            N_("<strong>Wer sieht was</strong>: Kassier/in, Revisor/in und Administrator/in sehen die Lohnabrechnungen; der übrige Vorstand sieht in der Buchhaltung nur Name und Total. Angestellte mit Login finden ihre Abrechnungen unter «Meine Daten»."),
          ]} />
        </Show>

        <ModuleHelp />

        <section class="card prose">
          <h2>{t("Wo sind die Daten?")}</h2>
          <p innerHTML={tHtml("Alles liegt als Textdateien in einem git-Repository: Mitglieder und Einstellungen als YAML (auch von Hand lesbar, Kommentare bleiben erhalten), die Buchhaltung im offenen <a href=\"https://beancount.github.io/\" rel=\"noopener\">beancount</a>-Format. Backups sind ein einfaches <code>git clone</code> oder der Download unter «Daten & Backup». Die Buchhaltung kann auch mit anderen beancount-Werkzeugen (z.B. Fava) gelesen werden.")} />
        </section>
        <section class="card prose">
          <h2>{t("Rechtliches in Kürze")}</h2>
          <ul class="small">
            <li>{t("Buchführung durch den Vorstand, sinngemäss nach OR (Art. 69a ZGB). Nicht eingetragene Vereine: einfache Buchhaltung (Einnahmen, Ausgaben, Vermögenslage; Art. 957 Abs. 2 OR).")}</li>
            <li>{t("Aufbewahrung Bücher und Belege 10 Jahre (Art. 958f OR), unveränderbar und nachvollziehbar (GeBüV).")}</li>
            <li>{t("Revision: ordentliche Revision erst bei 2 von 3 Grössen (10 Mio. Bilanz, 20 Mio. Umsatz, 50 Vollzeitstellen; Art. 69b ZGB); sonst gemäss Statuten.")}</li>
            <li>{t("Mitgliederbeiträge nur, wenn die Statuten sie vorsehen (Art. 71 ZGB).")}</li>
          </ul>
          <p class="small muted">{t("Keine Rechtsberatung. Massgebend sind Gesetz und Statuten.")}</p>
        </section>
        <About />
      </div>
    </>
  );
}
