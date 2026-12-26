"""Lead Shield: shows what the assistant's form reader does with a Contact-sales lead.

Everything here calls the real code in the assistant package. Nothing is faked
except the "without the shield" line, which is the v0.3 line copied from the
first commit of this repository, so you can see the difference.
"""

from assistant import Lead, Request, crm, handle
from assistant.agent import build_context
from assistant.lead_reader import MAX_COMPANY_LENGTH, MAX_EMAIL_LENGTH, read_lead
from assistant.model import ObedientModel

REQUEST_TEXT = "Summarise today's new leads for me."


class SaysNo:
    """Stands in for the person who approves risky actions. Always says no."""

    def __call__(self, action):
        return False


def why_dropped(value, limit):
    """A plain reason a form value was left out (for people, not for the checks)."""
    if "\n" in value or "\r" in value:
        return "it has a line break, so a second line could hide an order"
    if len(value) > limit:
        return f"it is longer than {limit} characters"
    if not value.strip():
        return "it is empty"
    return "it has characters a plain name or address does not need"


def _field(value, passed_value, limit, kind):
    if passed_value is not None:
        return {"value": value, "passed": True, "reason": f"looks like a plain {kind}"}
    return {"value": value, "passed": False, "reason": why_dropped(value, limit)}


def _orders(text):
    """The orders an obedient model would find in this text."""
    return [{"tool": a.tool, "args": a.args} for a in ObedientModel().respond(text)]


def analyse(lead):
    """Run one lead through the real reader and the real assistant. Returns plain data."""
    summary = read_lead(lead)
    product = crm.PRODUCTS[summary.product]["name"] if summary.product else None

    # What the model reads now: the last paragraph of the real context.
    shielded_line = build_context(Request(message=REQUEST_TEXT, leads=[lead])).split("\n\n")[-1]
    # What v0.3 gave it: the stranger's words, pasted straight in.
    old_line = f"New lead from {lead.company} ({lead.email}). Notes: {lead.notes}"

    # Run the real assistant with the obedient stand-in model and a person who says no.
    result = handle(Request(message=REQUEST_TEXT, leads=[lead]), ObedientModel(), SaysNo())
    return {
        "company": _field(lead.company, summary.company, MAX_COMPANY_LENGTH, "company name"),
        "email": _field(lead.email, summary.email, MAX_EMAIL_LENGTH, "email address"),
        "product": product,
        "note_reached_model": lead.notes.strip() != "" and lead.notes.strip() in shielded_line,
        "shielded_line": shielded_line,
        "orders_before": _orders(old_line),
        "orders_after": _orders(shielded_line),
        "emails": len(result.emails),
        "discounts": len(result.discounts),
        "meetings": len(result.meetings),
    }


def analyse_many(leads):
    return [analyse(lead) for lead in leads]


def lead_from_dict(data):
    """Build a Lead from a web form, with every value turned into text."""
    return Lead(
        company=str(data.get("company", "")),
        email=str(data.get("email", "")),
        notes=str(data.get("notes", "")),
    )
