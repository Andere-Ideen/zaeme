// TWINT: the small bits of logic the pages share (tested in tests/twint.test.tsx).

/** The payout form's lines: one per code with a gross amount (fee "0" when empty). */
export function payoutLines(fd: FormData, codes: string[]): { code: string; gross: string; fee: string }[] {
  const out = [];
  for (const code of codes) {
    const gross = String(fd.get(`gross_${code}`) ?? "").trim();
    if (!gross) continue;
    out.push({ code, gross, fee: String(fd.get(`fee_${code}`) ?? "").trim() || "0" });
  }
  return out;
}
