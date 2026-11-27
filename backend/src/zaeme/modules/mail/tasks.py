"""Worker jobs of the mail module. Each handler takes the data repository, the job payload and the
instance configuration; raising means "retry later"."""

from __future__ import annotations

import datetime as dt
import logging

from ...core.auth import RESET_HOURS, Users
from ...core.members import Members
from ...core.repo import DataRepo
from . import core as mail

log = logging.getLogger("zaeme.worker")

MAIL_LOG_DELAY = 20     # seconds: a batch of mails ends up in one commit
RESET_JOB = "password-reset"


def send_mail(repo: DataRepo, payload: dict, cfg=None) -> str:
    """Send one queued message; the delivery note is committed later by ``mail-log``."""
    if cfg is None or not mail.enabled(cfg.smtp):
        raise RuntimeError("SMTP ist nicht konfiguriert")
    msg = mail.build(repo, cfg.smtp, payload)
    result = mail.deliver(repo, cfg.smtp, msg)
    try:
        mail.note_sent(repo, payload, msg)
        repo.jobs.enqueue("mail-log", unique=True, delay=MAIL_LOG_DELAY)
    except Exception:  # sent is sent: a retry of this job would mail the member a second time
        log.exception("Zustellung von %s nicht protokolliert", payload.get("member") or payload.get("to"))
    return f"{result}: {payload.get('member') or payload['to']}"


def mail_log(repo: DataRepo, payload: dict, cfg=None) -> str:
    n = mail.commit_sent(repo)
    return f"{n} Zustellungen protokolliert" if n else "nothing to do"


def password_reset(repo: DataRepo, payload: dict, cfg=None) -> str:
    """Make the link a member asked for ("forgot password") and queue the mail with it.
    ``/api/auth/forgot`` queues this job for every request, known login or not (so the answer takes
    the same time either way); an empty ``username`` (no such login, or its budget used up) does
    nothing. The login is looked up again: it may have been switched off or lost its e-mail address
    since."""
    username = payload.get("username") or ""
    users = Users(repo)
    user = users.get(username) if username else None
    if not user or not user.get("active"):
        return "nothing to do"
    member = Members(repo).get(user.get("member_id")) if user.get("member_id") else None
    if not member or not member.get("email"):
        return f"{username}: keine E-Mail-Adresse"
    with repo.write(f"Passwort-Rücksetzlink angefordert [{username}]"):
        # an own slot: a link from the board (invitation, onboarding) stays valid
        token = users.new_reset(username, dt.timedelta(hours=RESET_HOURS))
    mail.queue_password_reset(repo, member, username, payload["link"] + token, RESET_HOURS)
    return f"Rücksetzlink für {username}"

