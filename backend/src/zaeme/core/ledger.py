"""Bookkeeping on top of beancount.

The beancount files in ``ledger/`` are the single source of truth. This module
only *appends* entries (never edits or deletes them): corrections are made with
a reversing entry (Storno), which keeps the books verifiable as required by the
principles of proper bookkeeping (Art. 957a OR). Every entry gets a sequential
voucher number (``id`` metadata, e.g. ``2026-0007``).
"""

from __future__ import annotations

import contextlib
import contextvars
import datetime as dt
import re
import threading
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from beancount import loader
from beancount.core import data

from . import chart, modules
from .errors import UserError
from .i18n import N_, _
from .repo import DataRepo, scoped
from .util import bean_text, fiscal_year, parse_date, scor_reference, to_money

# beancount caches a load of 1 s or more as ``ledger/.main.beancount.picklecache`` by default. In a data
# directory that file would be committed with every booking, serve the old entries after a new
# ``years/<year>.beancount`` include and unpickle whatever arrives with ``git pull``. Switched off for
# every process that loads the ledger (API, worker, CLI); off, beancount deletes an existing one on load.
loader.initialize(use_cache=False)

ZERO = Decimal("0.00")
# invoice status keys (German, translated for display)
INVOICE_STATUSES = [N_("offen"), N_("überfällig"), N_("teilbezahlt"), N_("bezahlt"), N_("storniert")]
ROOT_ORDER = ["Assets", "Liabilities", "Equity", "Income", "Expenses"]
# cost centre / project of a booking: the beancount tag ``#projekt-<key>`` (see ``core/projects.py``)
PROJECT_TAG = "projekt-"


class LedgerError(UserError):
    pass


@dataclass
class Account:
    name: str
    label: str
    root: str
    number: str
    role: str = ""
    open_date: dt.date | None = None
    closed: bool = False
    parent: str | None = None

    @property
    def display(self) -> str:
        return f"{self.number} {_(self.label)}".strip()


@dataclass(slots=True)
class Posting:
    account: str
    amount: Decimal


@dataclass(slots=True)
class Txn:
    id: str
    date: dt.date
    narration: str
    payee: str
    postings: list[Posting]
    meta: dict
    tags: set
    filename: str = ""
    lineno: int = 0
    reversed_by: str | None = None

    @property
    def amount(self) -> Decimal:
        return sum((p.amount for p in self.postings if p.amount > 0), ZERO)

    @property
    def kind(self) -> str:
        return self.meta.get("kind", "")

    @property
    def document(self) -> str | None:
        return self.meta.get("document")

    def amount_on(self, account_prefix: str) -> Decimal:
        return sum((p.amount for p in self.postings if _under(p.account, account_prefix)), ZERO)

    @property
    def project(self) -> str | None:
        """The project key from the tag ``#projekt-<key>`` (the first one, should there be several)."""
        keys = sorted(t[len(PROJECT_TAG):] for t in self.tags if t.startswith(PROJECT_TAG) and len(t) > len(PROJECT_TAG))
        return keys[0] if keys else None


@dataclass
class Invoice:
    number: str
    member_id: str
    date: dt.date
    due: dt.date | None
    text: str
    amount: Decimal
    reference: str
    txn_id: str
    paid: Decimal = ZERO
    cancelled: bool = False
    payments: list = field(default_factory=list)
    charges: list = field(default_factory=list)     # later fees (reminders): Charge

    @property
    def open_amount(self) -> Decimal:
        return ZERO if self.cancelled else self.amount - self.paid

    @property
    def status(self) -> str:
        if self.cancelled:
            return "storniert"
        if self.open_amount <= 0:
            return "bezahlt"
        if self.paid > 0:
            return "teilbezahlt"
        if self.due and self.due < dt.date.today():
            return "überfällig"
        return "offen"


@dataclass
class Charge:
    """A fee added to an invoice later (reminder fee), booked as its own transaction."""

    txn_id: str
    date: dt.date
    text: str
    amount: Decimal


def _under(account: str, prefix: str) -> bool:
    return account == prefix or account.startswith(prefix + ":")


_q = bean_text

# one Ledger per data directory inside ``shared()`` (a worker pass), see ``Ledger.of``
_shared: contextvars.ContextVar[dict | None] = contextvars.ContextVar("zaeme_ledgers", default=None)


@contextlib.contextmanager
def shared():
    """Inside this block (one worker pass), ``Ledger.of(repo)`` hands out the same Ledger for a data
    directory, so the jobs of the pass parse the ledger once. Per pass, not per process: the idle
    worker holds no ledger."""
    token = _shared.set({})
    try:
        yield
    finally:
        _shared.reset(token)


class Ledger:
    @classmethod
    def of(cls, repo: DataRepo) -> "Ledger":
        """The Ledger of ``shared()`` for this data directory, or a new one outside such a block."""
        pool = _shared.get()
        if pool is None:
            return cls(repo)
        if repo.path not in pool:
            pool[repo.path] = cls(repo)
        return pool[repo.path]

    def __init__(self, repo: DataRepo):
        self.repo = repo
        self.dir = repo.path / "ledger"
        self.main = self.dir / "main.beancount"
        self._cache_key = None
        self._cache = None
        # set while inside ``batch()``: voucher/invoice counters and accounts appended but not reloaded yet
        self._batch: dict | None = None
        # beancount errors before the current write started (see ``_validate``)
        self._base_errors: int | None = None
        # one Ledger serves all API threads: loading and swapping the cache is serialised
        self._lock = threading.RLock()

    # ------------------------------------------------------------ loading
    def _files(self) -> list[Path]:
        return sorted(self.dir.rglob("*.beancount"))

    def _key(self):
        """Path, inode, mtime, size and ctime of every ledger file: any change by this or another
        process, a rollback, a pull or a hand edit gives a different key."""
        out = []
        for p in self._files():
            try:
                st = p.stat()
            except FileNotFoundError:   # removed (a rollback) between the listing and the stat
                return None             # never equal to a stored key: reload
            out.append((str(p), st.st_ino, st.st_mtime_ns, st.st_size, st.st_ctime_ns))
        return tuple(out)

    def load(self, fresh: bool = False):
        """(entries, errors, options, index); ``entries`` is always empty (nothing reads beancount's
        entries after indexing, and they are half of the ledger's memory).

        Inside ``settings_scope()`` (one API request, one worker job) the files are checked once: the
        request keeps the state it saw first, even while another request reloads this shared Ledger.
        Appending (``_append``), a fresh load and ``repo.write()`` drop it, so a request that books
        and then reads sees its booking, and one that caught a failed write sees the rolled-back files.
        """
        scope = scoped()
        skey = ("ledger", self.repo.path, self)
        if fresh:
            if scope is not None:
                scope.pop(skey, None)
        elif scope is not None and self._batch is None and skey in scope:
            return scope[skey]
        with self._lock:
            if self._batch is not None and self._cache is not None and not fresh:
                return self._cache  # the index is frozen while a batch appends entries
            key = self._key()
            if not fresh and key != self._cache_key and self._cache is not None and self.repo.busy():
                # someone else is writing: the files may hold entries that are rolled back again.
                # Keep serving the last committed state; the next call after the write reloads.
                return self._cache
            if fresh or key is None or key != self._cache_key:
                entries, errors, options = loader.load_file(str(self.main))
                self._cache = ((), errors, options, self._index(entries))
                self._cache_key = key
            state = self._cache
        if scope is not None and not fresh:
            scope[skey] = state
        return state

    def _mark(self) -> None:
        """Remember how many beancount errors there are before appending (writes are serialised by
        ``repo.write``; readers in other threads may reload the cache in between)."""
        if self._base_errors is None:
            self._base_errors = len(self.load()[1])

    def errors(self) -> list[str]:
        out = []
        for err in self.load()[1]:
            src = getattr(err, "source", None) or {}
            where = f"{Path(src.get('filename', '?')).name}:{src.get('lineno', '?')}"
            out.append(f"{where}: {err.message}")
        return out

    def _index(self, entries):
        accounts: dict[str, Account] = {}
        txns: list[Txn] = []
        for e in entries:
            if isinstance(e, data.Open):
                root, __, rest = e.account.partition(":")
                number = rest.split("-", 1)[0].split(":")[0]
                label = e.meta.get("name") or rest.replace("-", " ")
                accounts[e.account] = Account(e.account, label, root, number,
                                              e.meta.get("role", ""), e.date)
            elif isinstance(e, data.Close) and e.account in accounts:
                accounts[e.account].closed = True
            elif isinstance(e, data.Transaction):
                meta = {k: v for k, v in (e.meta or {}).items() if k not in ("filename", "lineno") and not k.startswith("__")}
                meta = {k: (str(v) if not isinstance(v, (str, Decimal)) else v) for k, v in meta.items()}
                postings = [Posting(p.account, p.units.number.quantize(Decimal("0.01")))
                            for p in e.postings if p.units is not None and p.units.number is not None]
                txns.append(Txn(str(meta.get("id", "")), e.date, e.narration or "", e.payee or "",
                                postings, meta, set(e.tags or ()), e.meta.get("filename", ""),
                                e.meta.get("lineno", 0)))
        for acc in accounts.values():
            parent = acc.name.rsplit(":", 1)[0]
            if parent in accounts and parent != acc.name:
                acc.parent = parent
        by_id = {t.id: t for t in txns if t.id}
        for t in txns:
            rev = t.meta.get("reverses")
            if rev and rev in by_id:
                by_id[rev].reversed_by = t.id
        return {"accounts": accounts, "txns": txns, "by_id": by_id}

    @property
    def _idx(self):
        return self.load()[3]

    # ------------------------------------------------------------ accounts
    def accounts(self, roots: list[str] | None = None, include_children: bool = False,
                 include_closed: bool = False) -> list[Account]:
        out = [a for a in self._idx["accounts"].values()
               if (include_closed or not a.closed) and (roots is None or a.root in roots)
               and (include_children or a.parent is None)]
        return sorted(out, key=lambda a: (ROOT_ORDER.index(a.root), a.number, a.name))

    def account(self, name: str) -> Account | None:
        return self._idx["accounts"].get(name)

    def account_by_role(self, role: str) -> Account:
        for a in self.accounts(include_children=True):
            if a.role == role:
                return a
        raise LedgerError(_("Kein Konto mit Rolle '%(role)s' im Kontenplan", role=role))

    def fee_income_account(self) -> str:
        """Where reminder fees go: role other_income, else account 3800, else the membership fees."""
        for find in (lambda: self.account_by_role("other_income").name, lambda: self.by_number("3800"),
                     lambda: self.account_by_role("fees").name):
            try:
                return find()
            except LedgerError:
                continue
        raise LedgerError(_("Kein Konto mit Rolle '%(role)s' im Kontenplan", role="fees"))

    def by_number(self, number: str) -> str:
        """Account name for a chart-of-accounts number, e.g. '1020' -> 'Assets:1020-Bank'."""
        for a in self.accounts(include_children=False):
            if a.number == str(number):
                return a.name
        raise LedgerError(_("Kein Konto mit Nummer %(number)s", number=number))

    def money_accounts(self) -> list[Account]:
        return [a for a in self.accounts(["Assets"]) if a.role == "money"] or self.accounts(["Assets"])

    def label(self, name: str) -> str:
        acc = self.account(name)
        return acc.display if acc else name

    def add_account(self, root: str, number: str, label: str, role: str = "") -> str:
        name = chart.account_name(root, number, label)
        if name in self._idx["accounts"]:
            raise LedgerError(_("Konto %(name)s existiert bereits", name=name))
        if any(a.number == number and a.parent is None for a in self.accounts(include_children=True)):
            raise LedgerError(_("Kontonummer %(number)s ist bereits vergeben", number=number))
        self._append(self.dir / "accounts.beancount",
                     chart.open_directive(name, label, role, currency=self.currency))
        self._validate()
        return name

    def member_account(self, member_id: str, member_name: str = "", create: bool = True) -> str:
        """The member's receivable account (``Assets:1100-…:M0004``), opened on first use."""
        return self._member_sub(self.account_by_role("receivable").name, member_id, member_name, create)

    def payable_account(self, member_id: str, member_name: str = "", create: bool = True) -> str:
        """What the association owes the member (expense claims): ``Liabilities:2000-…:M0004``.
        The parent is the account with role ``payable``, else account 2000 (older charts)."""
        try:
            parent = self.account_by_role("payable").name
        except LedgerError:
            parent = self.by_number("2000")
        return self._member_sub(parent, member_id, member_name, create)

    def _member_sub(self, parent: str, member_id: str, member_name: str, create: bool) -> str:
        name = f"{parent}:{member_id}"
        if not self._known_account(name) and create:
            self._append(self.dir / "accounts.beancount",
                         chart.open_directive(name, f"{member_id} {member_name}".strip(),
                                              currency=self.currency))
            if self._batch is not None:
                self._batch["accounts"].add(name)
        return name

    @property
    def currency(self) -> str:
        return self.repo.settings.get("currency", "CHF")

    # ------------------------------------------------------------ queries
    def transactions(self, start=None, end=None, account: str | None = None,
                     kind: str | None = None, project: str | None = None) -> list[Txn]:
        out = []
        for t in self._idx["txns"]:
            if start and t.date < start or end and t.date > end:
                continue
            if account and not any(_under(p.account, account) for p in t.postings):
                continue
            if kind and t.kind != kind:
                continue
            if project and t.project != project:
                continue
            out.append(t)
        return sorted(out, key=lambda t: (t.date, t.id))

    def txn(self, txn_id: str) -> Txn | None:
        return self._idx["by_id"].get(txn_id)

    def balances(self, start: dt.date | None = None, end: dt.date | None = None) -> dict[str, Decimal]:
        bal: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for t in self._idx["txns"]:
            if start and t.date < start or end and t.date > end:
                continue
            for p in t.postings:
                bal[p.account] += p.amount
        return dict(bal)

    def rolled_up(self, balances: dict[str, Decimal]) -> dict[str, Decimal]:
        """Add balances of sub-accounts (e.g. per member) to their top-level account."""
        accs = self._idx["accounts"]
        out: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for name, amount in balances.items():
            acc = accs.get(name)
            while acc and acc.parent:
                acc = accs.get(acc.parent)
            out[acc.name if acc else name] += amount
        return dict(out)

    def account_balance(self, account: str, end: dt.date | None = None) -> Decimal:
        return sum((v for k, v in self.balances(end=end).items() if _under(k, account)), ZERO)

    # ------------------------------------------------------------ reports
    def fiscal_year(self, day: dt.date | None = None):
        return fiscal_year(day or dt.date.today(), int(self.repo.settings.get("fiscal_year_start_month", 1)))

    def fiscal_years(self) -> list[str]:
        start = int(self.repo.settings.get("fiscal_year_start_month", 1))
        labels = {fiscal_year(dt.date.today(), start)[2]}
        for t in self._idx["txns"]:
            labels.add(fiscal_year(t.date, start)[2])
        return sorted(labels, reverse=True)

    def balance_sheet(self, day: dt.date) -> dict:
        fy_start, __, ___ = self.fiscal_year(day)
        total = self.rolled_up(self.balances(end=day))
        before = self.balances(end=fy_start - dt.timedelta(days=1))
        sections = {}
        for root in ("Assets", "Liabilities", "Equity"):
            sign = 1 if root == "Assets" else -1
            lines = [(a, sign * total.get(a.name, ZERO)) for a in self.accounts([root], include_closed=True)]
            sections[root] = [line for line in lines
                              if line[1] != 0 or (a_is_main(line[0]) and not line[0].closed)]
        prior = -sum((v for k, v in before.items() if k.split(":")[0] in ("Income", "Expenses")), ZERO)
        current = -sum((v for k, v in self.balances(start=fy_start, end=day).items()
                        if k.split(":")[0] in ("Income", "Expenses")), ZERO)
        sum_assets = sum((v for __, v in sections["Assets"]), ZERO)
        sum_liab = sum((v for __, v in sections["Liabilities"]), ZERO)
        sum_equity = sum((v for __, v in sections["Equity"]), ZERO) + prior + current
        return {
            "date": day, "sections": sections, "prior_results": prior, "current_result": current,
            "sum_assets": sum_assets, "sum_liabilities": sum_liab, "sum_equity": sum_equity,
            "balanced": sum_assets == sum_liab + sum_equity,
        }

    def income_statement(self, start: dt.date, end: dt.date) -> dict:
        bal = self.rolled_up(self.balances(start=start, end=end))
        # an account closed later still belongs into the statements of the years it was used in
        income = [(a, -bal.get(a.name, ZERO)) for a in self.accounts(["Income"], include_closed=True)
                  if not a.closed or bal.get(a.name)]
        expenses = [(a, bal.get(a.name, ZERO)) for a in self.accounts(["Expenses"], include_closed=True)
                    if not a.closed or bal.get(a.name)]
        ti = sum((v for __, v in income), ZERO)
        te = sum((v for __, v in expenses), ZERO)
        return {"start": start, "end": end, "income": income, "expenses": expenses,
                "sum_income": ti, "sum_expenses": te, "result": ti - te}

    # ------------------------------------------------------------ writing
    @contextlib.contextmanager
    def batch(self):
        """Append many entries and validate the ledger once at the end.

        Must be used inside ``repo.write``. Without it, every ``book()`` re-parses the whole
        ledger. If validation (or anything else) fails, the exception propagates and
        ``repo.write`` rolls the files back.
        """
        if self._batch is not None:  # nested: the outer batch validates
            yield
            return
        self.load()
        self._mark()
        self._batch = {"ids": {}, "invoices": {}, "accounts": set()}
        try:
            yield
        except BaseException:
            self._batch = None
            self._base_errors = None
            self._cache_key = None  # files are being reset; reload next time
            self._forget()
            raise
        self._batch = None
        self._validate()

    def _take(self, kind: str, year: int, current: str, prefix: str) -> str:
        """Next number for vouchers/invoices; inside a batch counted in memory."""
        if self._batch is None:
            return current
        counters = self._batch[kind]
        if year not in counters:
            counters[year] = int(current[len(prefix):]) - 1
        counters[year] += 1
        return f"{prefix}{counters[year]:04d}"

    def _known_account(self, name: str) -> bool:
        return name in self._idx["accounts"] or bool(self._batch and name in self._batch["accounts"])

    def bank_refs(self) -> set[str]:
        """IDs of bank statement lines already booked (``bank_ref`` meta), ignoring reversed entries."""
        return {str(t.meta["bank_ref"]) for t in self._idx["txns"]
                if t.meta.get("bank_ref") and not t.reversed_by and t.kind != "storno"}

    def next_id(self, year: int) -> str:
        prefix = f"{year}-"
        nums = [int(t.id[len(prefix):]) for t in self._idx["txns"]
                if t.id.startswith(prefix) and t.id[len(prefix):].isdigit()]
        return f"{prefix}{(max(nums) + 1) if nums else 1:04d}"

    def check_open_period(self, day: dt.date) -> None:
        closed = parse_date(self.repo.settings.get("closed_through"))
        if closed and day <= closed:
            raise LedgerError(_("Die Periode bis %(date)s ist abgeschlossen. Korrekturen bitte im laufenden Geschäftsjahr buchen.",
                                date=f"{closed:%d.%m.%Y}"))

    def book(self, date, narration: str, postings: list[tuple[str, Decimal]], *,
             payee: str = "", meta: dict | None = None, tags: list[str] | None = None) -> str:
        """Append one balanced transaction. Must be called inside ``repo.write``."""
        day = parse_date(date)
        if not day:
            raise LedgerError(_("Datum fehlt"))
        if day > dt.date.today() + dt.timedelta(days=366):
            raise LedgerError(_("Datum liegt zu weit in der Zukunft"))
        self.check_open_period(day)
        if not narration.strip():
            raise LedgerError(_("Buchungstext fehlt"))
        postings = [(acc, to_money(amt)) for acc, amt in postings if to_money(amt) != 0]
        if len(postings) < 2:
            raise LedgerError(_("Eine Buchung braucht mindestens zwei Konten und einen Betrag ≠ 0"))
        if sum(a for __, a in postings) != 0:
            raise LedgerError(_("Soll und Haben sind nicht ausgeglichen"))
        known = self._idx["accounts"]
        for acc, __ in postings:
            if not self._known_account(acc):
                raise LedgerError(_("Unbekanntes Konto: %(account)s", account=acc))
            if acc in known and known[acc].open_date and known[acc].open_date > day:
                raise LedgerError(_("Konto %(account)s ist erst ab %(date)s offen", account=acc, date=known[acc].open_date))
        txn_id = self._take("ids", day.year, self.next_id(day.year), f"{day.year}-")
        meta = {"id": txn_id, **(meta or {})}
        head = f'{day.isoformat()} * '
        head += f'"{_q(payee)}" "{_q(narration)}"' if payee else f'"{_q(narration)}"'
        for tag in tags or []:
            if clean := re.sub(r"[^A-Za-z0-9_-]", "", tag):
                head += f" #{clean}"
        lines = [head]
        for k, v in meta.items():
            if v in (None, ""):
                continue
            if not re.fullmatch(r"[a-z][a-z0-9_-]*", k):
                raise LedgerError(_("Ungültiger Metadaten-Schlüssel %(key)s", key=k))
            lines.append(f'  {k}: "{_q(v)}"')
        width = max(len(a) for a, __ in postings) + 4
        for acc, amt in postings:
            lines.append(f"  {acc.ljust(width)}{amt:>12} {self.currency}")
        self._append(self.dir / "years" / f"{day.year}.beancount", "\n".join(lines) + "\n")
        if self._batch is None:
            self._validate()
        return txn_id

    def reverse(self, txn_id: str, date=None, reason: str = "", user: str = "") -> str:
        t = self.txn(txn_id)
        if not t:
            raise LedgerError(_("Buchung %(id)s nicht gefunden", id=txn_id))
        if t.reversed_by:
            raise LedgerError(_("Buchung %(id)s wurde bereits mit %(by)s storniert", id=txn_id, by=t.reversed_by))
        if t.kind == "storno":
            raise LedgerError(_("Eine Storno-Buchung kann nicht storniert werden; neu buchen."))
        # a module may refuse (an expense claim already paid out …); its guard runs also while it is
        # switched off, and a guard that raises refuses too (the safe side for the ledger)
        for __, guard in modules.hooks("reverse_guard"):
            refusal = guard(self, t)
            if refusal:
                raise LedgerError(refusal)
        meta = {"kind": "storno", "reverses": txn_id, "user": user}
        for k in modules.ledger_links():   # the links to the records (invoice, member, claim …)
            if k in t.meta:
                meta[k] = t.meta[k]
        text = _("Storno %(id)s: %(text)s", id=txn_id, text=t.narration) + (f" ({reason})" if reason else "")
        # the reversal belongs to the same project, so the project's result nets to zero
        tags = [tag for tag in sorted(t.tags) if tag.startswith(PROJECT_TAG)]
        if t.kind == "invoice":
            # cancelling an invoice also cancels the reminder fees charged on it, otherwise they would
            # stay as a receivable of an invoice that shows nothing open
            inv = self.invoice(str(t.meta.get("invoice", "")))
            if inv and inv.charges:
                with self.batch():  # one validation for the invoice and all its fees
                    for charge in inv.charges:
                        self.reverse(charge.txn_id, date, reason, user)
                    return self.book(date or dt.date.today(), text,
                                     [(p.account, -p.amount) for p in t.postings], meta=meta, tags=tags)
        return self.book(date or dt.date.today(), text,
                         [(p.account, -p.amount) for p in t.postings], meta=meta, tags=tags)

    def _forget(self) -> None:
        """Drop the ledger state the current request holds (``load()``): the files changed. Of every
        Ledger object of this data directory, not only this one (a worker job may hold the pass's
        Ledger and another one)."""
        self.repo.forget("ledger")

    def _append(self, path: Path, text: str) -> None:
        self._mark()
        self._forget()
        path.parent.mkdir(parents=True, exist_ok=True)
        existing = path.read_text(encoding="utf-8") if path.exists() else ""
        sep = "" if not existing or existing.endswith("\n\n") else ("\n" if existing.endswith("\n") else "\n\n")
        with path.open("a", encoding="utf-8") as fh:
            fh.write(sep + text)

    def _validate(self) -> None:
        before = self._base_errors if self._base_errors is not None else 0
        self._base_errors = None
        entries, errors, __, ___ = self.load(fresh=True)
        if len(errors) > before or (errors and before == 0):
            msgs = "; ".join(e.message for e in errors[:3])
            raise LedgerError(_("beancount meldet Fehler: %(errors)s", errors=msgs))

    # ------------------------------------------------------------ invoices
    def invoices(self, member_id: str | None = None) -> list[Invoice]:
        """All invoices (newest first), derived from the bookings; cached until a ledger file changes."""
        idx = self._idx
        if "invoices" not in idx:
            idx["invoices"] = self._build_invoices()
        out = idx["invoices"]
        if member_id:
            return [i for i in out if i.member_id == member_id]
        return list(out)

    def _build_invoices(self) -> list[Invoice]:
        invs: dict[str, Invoice] = {}
        txns = sorted(self._idx["txns"], key=lambda t: (t.date, t.id))
        if not any(t.kind == "invoice" for t in txns):
            return []
        receivable = self.account_by_role("receivable").name
        for t in txns:
            if t.kind == "invoice":
                mid = t.meta.get("member", "")
                acc = f"{receivable}:{mid}"
                invs[t.meta["invoice"]] = Invoice(
                    t.meta["invoice"], mid, t.date, parse_date(t.meta.get("due")), t.narration,
                    t.amount_on(acc), t.meta.get("reference", ""), t.id)
        for t in txns:
            inv = invs.get(t.meta.get("invoice", ""))
            if not inv or t.kind == "invoice":
                continue
            acc = f"{receivable}:{inv.member_id}"
            if t.kind == "payment":
                inv.paid += -t.amount_on(acc)
                inv.payments.append(t)
            elif t.kind == "charge":
                inv.amount += t.amount_on(acc)
                inv.charges.append(Charge(t.id, t.date, t.narration, t.amount_on(acc)))
            elif t.kind == "storno":
                orig = self.txn(t.meta.get("reverses", ""))
                if orig and orig.kind == "invoice":
                    inv.cancelled = True
                elif orig and orig.kind == "payment":
                    inv.paid -= orig.amount_on(acc) * -1
                elif orig and orig.kind == "charge":
                    inv.amount -= orig.amount_on(acc)
                    inv.charges = [c for c in inv.charges if c.txn_id != orig.id]
        return sorted(invs.values(), key=lambda i: (i.date, i.number), reverse=True)

    def invoice(self, number: str) -> Invoice | None:
        idx = self._idx
        if "invoice_by_number" not in idx:
            idx["invoice_by_number"] = {i.number: i for i in self.invoices()}
        return idx["invoice_by_number"].get(number)

    def next_invoice_number(self, year: int) -> str:
        prefix = f"R{year}-"
        nums = [int(i.number[len(prefix):]) for i in self.invoices()
                if i.number.startswith(prefix) and i.number[len(prefix):].isdigit()]
        return f"{prefix}{(max(nums) + 1) if nums else 1:04d}"

    def create_invoice(self, member: dict, amount, date, text: str, due=None,
                       income_account: str | None = None, user: str = "",
                       extra_meta: dict | None = None) -> str:
        day = parse_date(date)
        if not day:
            raise LedgerError(_("Datum fehlt"))
        amount = to_money(amount)
        if amount <= 0:
            raise LedgerError(_("Rechnungsbetrag muss grösser als 0 sein"))
        number = self._take("invoices", day.year, self.next_invoice_number(day.year), f"R{day.year}-")
        ref = scor_reference(number.replace("R", "").replace("-", ""))
        member_name = f"{member.get('first_name', '')} {member.get('last_name', '')}".strip()
        acc = self.member_account(member["id"], member_name)
        if self._batch is None:
            self.load(fresh=True)
        income = income_account or self.account_by_role("fees").name
        self.book(day, text, [(acc, amount), (income, -amount)], payee=member_name,
                  meta={"kind": "invoice", "invoice": number, "member": member["id"],
                        "reference": ref, "due": parse_date(due).isoformat() if due else "",
                        "user": user, **(extra_meta or {})}, tags=["rechnung"])
        return number

    def record_payment(self, number: str, date, amount, money_account: str, user: str = "", *,
                       invoice: Invoice | None = None, meta: dict | None = None) -> str:
        inv = invoice if invoice and invoice.number == number else self.invoice(number)
        if not inv:
            raise LedgerError(_("Rechnung %(number)s nicht gefunden", number=number))
        if inv.cancelled:
            raise LedgerError(_("Rechnung ist storniert"))
        amount = to_money(amount) if amount not in (None, "") else inv.open_amount
        if amount <= 0:
            raise LedgerError(_("Zahlungsbetrag muss grösser als 0 sein"))
        acc = self.member_account(inv.member_id, create=False)
        return self.book(date, _("Zahlung %(number)s", number=number), [(money_account, amount), (acc, -amount)],
                         meta={"kind": "payment", "invoice": number, "member": inv.member_id,
                               "user": user, **(meta or {})})


    def add_charge(self, number: str, date, amount, text: str, user: str = "", *,
                   meta: dict | None = None) -> str:
        """Add a fee (e.g. a reminder fee) to an open invoice; it becomes part of the amount due."""
        inv = self.invoice(number)
        if not inv:
            raise LedgerError(_("Rechnung %(number)s nicht gefunden", number=number))
        if inv.cancelled:
            raise LedgerError(_("Rechnung ist storniert"))
        amount = to_money(amount)
        if amount <= 0:
            raise LedgerError(_("Gebühr muss grösser als 0 sein"))
        acc = self.member_account(inv.member_id, create=False)
        income = self.fee_income_account()
        return self.book(date, text, [(acc, amount), (income, -amount)],
                         meta={"kind": "charge", "invoice": number, "member": inv.member_id,
                               "user": user, **(meta or {})})


def a_is_main(acc: Account) -> bool:
    return acc.role in ("money", "equity")
