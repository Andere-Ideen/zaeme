// Swiss number and date formatting, same as the backend (1'234.50, 31.12.2026).

export function money(value: string | number | null | undefined, blankZero = false): string {
  if (value === null || value === undefined || value === "") return "";
  const n = typeof value === "number" ? value : Number(value);
  if (Number.isNaN(n)) return String(value);
  if (blankZero && n === 0) return "";
  const [whole, frac] = Math.abs(n).toFixed(2).split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, "'");
  return `${n < 0 ? "-" : ""}${grouped}.${frac}`;
}

export function isNegative(value: string | number | null | undefined): boolean {
  return Number(value) < 0;
}

export function date(value: string | null | undefined): string {
  if (!value) return "";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  return m ? `${m[3]}.${m[2]}.${m[1]}` : value;
}

export function today(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** CSS class of an invoice status badge: German key without umlauts (s-ueberfaellig). */
export function statusClass(status: string): string {
  return "s-" + status.replace(/ü/g, "ue").replace(/ä/g, "ae");
}

/** A money input that is not empty or zero ("5,50" and "1'000.00" count, which Number() can't parse). */
export function hasAmount(value: string): boolean {
  return /[1-9]/.test(value);
}

/** first.last as a login name: umlauts as ae/oe/ue, other accents dropped (Céline D'Amico → celine.damico). */
export function suggestUsername(m: { first_name?: string | null; last_name?: string | null }): string {
  const part = (s: string | null | undefined) =>
    (s ?? "").toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue")
      .normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/ß/g, "ss").replace(/[^a-z0-9-]/g, "").replace(/^-+|-+$/g, "");
  return [part(m.first_name), part(m.last_name)].filter(Boolean).join(".").slice(0, 40);
}
