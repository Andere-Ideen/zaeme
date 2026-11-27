import { flush } from "solid-js";
import { describe, expect, it } from "vitest";
import { LANGUAGES, escapeHtml, lang, setLang, t, tHtml, translate } from "../src/i18n";
import fr from "../src/locale/fr.json";
import itCatalog from "../src/locale/it.json";

describe("i18n", () => {
  it("translates with named placeholders and falls back to German", () => {
    expect(translate("fr", "Rechnung %(number)s", { number: "R-1" })).toBe("Facture R-1");
    expect(translate("de", "Rechnung %(number)s", { number: "R-1" })).toBe("Rechnung R-1");
    expect(translate("en", "Kein Text im Katalog")).toBe("Kein Text im Katalog");
  });
  it("switches the language and remembers it in the cookie the API reads", () => {
    setLang("en");
    flush();
    expect(lang()).toBe("en");
    expect(document.cookie).toContain("zaeme_lang=en");
    expect(t("Abmelden")).toBe("Sign out");
    setLang("xx");
    flush();
    expect(lang()).toBe("en");
  });
  it("escapes parameters in texts with markup", () => {
    setLang("de");
    flush();
    expect(tHtml("Benutzername <strong>%(name)s</strong>", { name: "<img onerror=x>" }))
      .toBe("Benutzername <strong>&lt;img onerror=x&gt;</strong>");
    expect(escapeHtml(`"'&`)).toBe("&quot;&#39;&amp;");
  });
  it("speaks Italian with the same keys as French", () => {
    expect(LANGUAGES.it).toBe("Italiano");
    expect(Object.keys(itCatalog).sort()).toEqual(Object.keys(fr).sort());
    expect(translate("it", "Rechnung %(number)s", { number: "R-1" })).toBe("Fattura R-1");
    setLang("it");
    flush();
    expect(lang()).toBe("it");
    expect(document.cookie).toContain("zaeme_lang=it");
    expect(document.documentElement.lang).toBe("it-CH");
    expect(t("Abmelden")).toBe("Esci");
    setLang("de");
    flush();
  });
  it("keeps the placeholders of every Italian text", () => {
    const names = (s: string) => [...s.matchAll(/%\((\w+)\)s/g)].map((m) => m[1]).sort();
    for (const [de, text] of Object.entries(itCatalog as Record<string, string>)) {
      expect(text, de).not.toBe("");
      expect(names(text), de).toEqual(names(de));
    }
  });
});
