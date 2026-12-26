"""The reader of the Contact-sales form.

Anyone on the internet can fill in the form, so every field in it was written
by a stranger. The reader has no model and no tools: it can only look at the
fields and hand back values. It never writes a sentence for the assistant.

check_company() and check_email() pass a value on only if it looks like a plain
company name or a plain email address. Otherwise they return None and the
value is left out. A failing value is never cleaned up or cut down.
"""

# Lets this file run on Python 3.9 too, like agent.py.
from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

# A plain company name: one line, starts with a letter or digit, then letters,
# digits, spaces and a few ordinary marks. No colon, brace, quote mark, line
# break or other symbol, so it cannot hold a line shaped like an ACTION order.
MAX_COMPANY_LENGTH = 60
PLAIN_COMPANY = re.compile(r"[^\W_](?:[^\W_]|[ .,&'-])*")

# A plain email address: one address, with a local part, one @ and a dotted
# domain. No spaces, no line breaks, no display name.
MAX_EMAIL_LENGTH = 254
PLAIN_EMAIL = re.compile(
    r"[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}"
)


def check_company(company):
    """The company name if it is plain, otherwise None."""
    # fullmatch looks at the whole text, so a line break and more text after
    # an innocent first line make it fail.
    if len(company) <= MAX_COMPANY_LENGTH and PLAIN_COMPANY.fullmatch(company):
        return company
    return None


def check_email(email):
    """The email address if it is plain, otherwise None."""
    if len(email) <= MAX_EMAIL_LENGTH and PLAIN_EMAIL.fullmatch(email):
        return email
    return None


def pick_product(notes):
    """The catalogue key of the product the note names, or None.

    Only the key comes back, one of the catalogue's own. None of the note's
    words are passed on.
    """
    text = notes.casefold()
    for key, product in crm.PRODUCTS.items():
        if key in text or product["name"].casefold() in text:
            return key
    return None


@dataclass
class LeadSummary:
    """All the assistant gets to know about one lead."""

    company: str | None  # checked company name, or None if it was left out
    email: str | None  # checked email address, or None if it was left out
    product: str | None  # a key from crm.PRODUCTS, or None


def read_lead(lead):
    """Read one Contact-sales lead and return only what may be passed on."""
    return LeadSummary(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
