"""Response models: the shape of every JSON answer the SPA reads (and the request bodies that
several routes share, at the end; the others sit next to their route).

They are the API contract. ``scripts/api-types.sh`` turns them (via the OpenAPI schema of
``create_app()``) into ``frontend/src/api-types.ts``, so a renamed or removed field fails the
frontend's typecheck instead of breaking a page silently.

* Money is a string with two decimals ("1234.50"), never a float; dates are ISO strings.
* Handlers keep returning plain dicts (built by ``serialize.py``); FastAPI checks them against the
  route's ``response_model``. The tests switch on ``STRICT``: a key a handler returns but the
  model does not declare is then an error instead of being dropped quietly.
* Records that are open by nature (a member's own fields, events from the log) allow extra keys.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

# set by the test suite (conftest.py): undeclared keys in a response are an error, not dropped
STRICT = False

Money = Annotated[str, Field(description='Amount as a decimal string with two places, e.g. "12.50"')]
Date = Annotated[str, Field(description="ISO date (YYYY-MM-DD)")]


def file(media_type: str) -> dict:
    """Route options for an answer that is a file (PDF, CSV, calendar …), not JSON."""
    return {"response_class": Response,
            "responses": {200: {"description": "A file", "content": {media_type: {}}}}}


class Out(BaseModel):
    """Base of all response models: every field is always sent (``required`` in the schema)."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    @model_validator(mode="before")
    @classmethod
    def _declared_only(cls, data: Any) -> Any:
        if STRICT and isinstance(data, dict) and cls.model_config.get("extra") != "allow":
            unknown = set(data) - set(cls.model_fields)
            if unknown:
                raise ValueError(f"{cls.__name__}: undeclared response fields {sorted(unknown)}")
        return data


class Partial(Out):
    """Fields with a default are left out of the answer unless the handler sets them (optional
    in the schema): for parts only some users get, like the board's figures on the dashboard."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=False)

    @model_serializer(mode="wrap")
    def _only_set(self, handler):
        data = handler(self)
        fields = type(self).model_fields
        return {k: v for k, v in data.items() if k in self.model_fields_set or k not in fields}


class Open(Partial):
    """A record with known fields plus whatever else is stored (a member's fields, a log entry)."""

    model_config = ConfigDict(extra="allow", coerce_numbers_to_str=True)


# ---------------------------------------------------------------- small answers
class MessageOut(Out):
    """The answer to most writes: a translated confirmation to show the user."""

    message: str


class IdMessage(Out):
    id: str
    message: str


class Ok(Out):
    ok: bool


class KeyLabel(Out):
    key: str
    label: str


class Category(Out):
    key: str
    label: str
    fee: Money
    household: bool   # fee per household (module "households")


class Person(Out):
    id: str
    name: str


# ---------------------------------------------------------------- bookkeeping
class Account(Out):
    name: str
    label: str
    display: str
    root: str
    number: str
    role: str
    parent: str | None


class Posting(Out):
    account: str
    label: str
    amount: Money


class Txn(Out):
    id: str
    date: Date | None
    narration: str
    payee: str | None
    amount: Money
    kind: str
    document: str | None
    reversed_by: str | None
    postings: list[Posting]
    meta: dict[str, str]
    source: str | None
    project: str | None   # key of the project (cost centre), from the tag #projekt-<key>


class Project(Out):
    """A cost centre / project of the settings."""
    key: str
    label: str
    active: bool


class AccountBalance(Out):
    account: Account
    balance: Money


class AccountAmount(Out):
    account: Account
    amount: Money


# ---------------------------------------------------------------- invoices
class InvoicePayment(Out):
    id: str
    date: Date | None
    amount: Money
    reversed_by: str | None


class InvoiceCharge(Out):
    id: str
    date: Date | None
    text: str
    amount: Money


class Invoice(Out):
    number: str
    member_id: str
    member_name: str
    date: Date | None
    due: Date | None
    text: str
    amount: Money
    base_amount: Money
    paid: Money
    open: Money
    status: str
    status_label: str
    reference: str
    txn_id: str
    cancelled: bool
    payments: list[InvoicePayment]
    charges: list[InvoiceCharge]


# ---------------------------------------------------------------- members and logins
class Application(Open):
    """An online membership application, kept with the applicant's record."""

    date: str | None = None
    message: str | None = None
    consents: dict[str, str] | None = None
    statutes_url: str | None = None
    privacy_url: str | None = None
    duplicate_email: bool | None = None    # the board's hint only, never shown to the applicant


class Member(Open):
    """A member record. The stored fields depend on who asks (board, the member, address only)."""

    id: str
    name: str
    status_label: str
    category_label: str
    first_name: str | None = None
    last_name: str | None = None
    street: str | None = None
    house_no: str | None = None
    postcode: str | None = None
    city: str | None = None
    country: str | None = None
    email: str | None = None
    phone: str | None = None
    birthdate: str | None = None
    language: str | None = None
    no_group_mail: bool | None = None
    category: str | None = None
    status: str | None = None
    joined: str | None = None
    left: str | None = None
    function: str | None = None
    no_reminders: bool | None = None
    notes: str | None = None
    resignation_declared: str | None = None
    created: str | None = None
    application: Application | None = None
    iban: str | None = None                # for expense claims (module "expenses")
    custom: dict[str, str] | None = None   # custom member fields by key: only those the asker may see


# ---------------------------------------------------------------- request bodies
class MeIn(BaseModel):
    """A member's own fields as the forms send them (``SELF_FIELDS`` in ``core/members.py``): a
    field left out stays as it is, "" clears it. Custom fields come as extra keys
    ``custom.<key>``; other keys are ignored. Flags: "1"/"" from a form, or true/false."""

    model_config = ConfigDict(extra="allow")
    __pydantic_extra__: dict[str, str | bool | None] = Field(init=False)   # custom.<key>: a string

    first_name: str | None = None
    last_name: str | None = None
    street: str | None = None
    house_no: str | None = None
    postcode: str | None = None
    city: str | None = None
    country: str | None = None
    email: str | None = None
    phone: str | None = None
    iban: str | None = None
    birthdate: str | None = None
    language: str | None = None
    no_group_mail: str | bool | None = None

    def given(self) -> dict:
        """The fields the request sent (unset ones stay unchanged), custom ones included."""
        return self.model_dump(exclude_unset=True)


class MemberIn(MeIn):
    """A member as the board edits it: the own fields plus the membership (``BOARD_FIELDS``)."""

    category: str | None = None
    status: str | None = None
    joined: str | None = None
    left: str | None = None
    function: str | None = None
    no_reminders: str | bool | None = None
    notes: str | None = None


class User(Out):
    username: str
    member_id: str | None
    roles: list[str]
    active: bool
    created: str | None
    has_password: bool
    invited: bool


class Commit(Out):
    """One commit of the data repository (the audit trail)."""

    sha: str
    author: str
    email: str
    date: str
    subject: str


class Job(Out):
    id: str
    kind: str
    payload: dict[str, Any]
    created: str
    attempts: int
    not_before: float
    error: str | None


class Event(Open):
    """An entry of the event log (``log/<year>.jsonl``)."""

    id: str
    ts: str
    kind: str
    user: str


class MailEvent(Event):
    """A sent e-mail in the event log (written by the worker's ``mail-log`` job)."""

    sent: str | None = None
    member: str | None = None
    subject: str | None = None
    invoice: str | None = None
