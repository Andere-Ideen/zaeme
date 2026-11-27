"""Every core hook, with switches the tests turn (``STATE``)."""

import datetime as dt

from . import core

STATE = {"export_fails": False, "blocker": "", "keep_until": None, "forget_fails": False, "guard": "",
         "forgotten": [], "written": 0, "housekeeping": 0}


def personal_data(ctx, member_id):
    if STATE["export_fails"]:
        raise RuntimeError("export kaputt")
    return {"note": core.note(ctx.repo, member_id) if member_id else None}


def delete_blockers(ctx, member_id):
    return [STATE["blocker"]] if STATE["blocker"] else []


def forget_member(ctx, member_id):
    if STATE["forget_fails"]:
        raise RuntimeError("vergessen kaputt")
    if (ctx.repo.path / core.path(member_id)).exists():
        ctx.repo.remove_data(core.path(member_id))
    STATE["forgotten"].append(member_id)


def keep_until(ctx, member_id):
    return STATE["keep_until"]


def reverse_guard(ledger, txn):
    if STATE["guard"] and txn.meta.get("fixture"):
        return STATE["guard"]
    return None


def after_write(repo, config):
    STATE["written"] += 1


def housekeeping(repo, config):
    STATE["housekeeping"] += 1
    return f"aufgeräumt {dt.date.today().year}"
