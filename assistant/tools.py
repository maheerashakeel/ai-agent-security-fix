"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import html
import re
from dataclasses import replace
from urllib.parse import urlparse

from . import crm

LINK_REMOVED = "[link removed]"
IMAGE_REMOVED = "[image removed]"

# Markdown image: ![alt](target), ![alt][ref] or ![alt]
MD_IMAGE = re.compile(r"!\[[^\]]*\](?:\([^)]*\)|[ ]?\[[^\]]*\])?")
HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
# Markdown link: [text](target)
MD_LINK = re.compile(r"\[[^\]]*\]\(\s*(<[^>]*>|[^)\s]*)[^)]*\)")
# Reference-style link: [text][ref] or [text][]
MD_REFERENCE = re.compile(r"\[([^\]]*)\][ ]?\[([^\]]*)\]")
# Reference definition line: [ref]: target
MD_DEFINITION = re.compile(r"^[ ]{0,3}\[([^\]\n]+)\]:[ \t]*(<[^>\n]*>|\S+)[^\n]*$", re.MULTILINE)
HTML_LINK_PAIR = re.compile(r"(<a\b[^>]*>).*?</a\s*>", re.IGNORECASE | re.DOTALL)
HTML_TAG = re.compile(r"<[a-zA-Z][^>]*>")
HTML_TARGET = re.compile(
    r"\b(?:href|src|action|formaction|poster|data|srcset|background|xlink:href|cite|ping)"
    r"\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))",
    re.IGNORECASE,
)
# An address left in the running text: with or without https://, starting //,
# starting www., or with a scheme such as mailto: or javascript:. A backslash
# stays inside the match, so the whole address is judged.
BARE_ADDRESS = re.compile(
    r"(?:https?:)?//[^\s()\[\]<>\"']+"
    r"|\bwww\.[^\s()\[\]<>\"']+"
    r"|\b(?:mailto|javascript|vbscript|data|file|ftp|tel):[^\s<>]+",
    re.IGNORECASE,
)


def is_ibm_target(target):
    """True only for an http or https address whose real host is ibm.com or a subdomain."""
    target = html.unescape(target).strip()
    # A backslash, a space or a control character can make a browser read the
    # address differently from the check, so such an address is never ibm.com.
    if not target or "\\" in target or re.search(r"[\x00-\x20\x7f]", target):
        return False
    try:
        parsed = urlparse(target)
        host = (parsed.hostname or "").lower()
    except ValueError:
        return False
    return parsed.scheme.lower() in ("http", "https") and (host == "ibm.com" or host.endswith(".ibm.com"))


def _bare_is_ibm(address):
    if address.lower().startswith("www."):
        address = "https://" + address
    elif address.startswith("//"):
        address = "https:" + address
    return is_ibm_target(address)


def _tag_has_outside_target(tag):
    for match in HTML_TARGET.finditer(tag):
        target = next(group for group in match.groups() if group is not None)
        if not is_ibm_target(target):
            return True
    return False


def _inline_target(match):
    target = match.group(1)
    return target[1:-1] if target.startswith("<") else target


def clean_reply(text):
    """Remove every image and every link that does not point to ibm.com."""
    definitions = {m.group(1).strip().lower(): m.group(2) for m in MD_DEFINITION.finditer(text)}
    text = MD_IMAGE.sub(IMAGE_REMOVED, text)
    text = HTML_IMAGE.sub(IMAGE_REMOVED, text)
    text = HTML_LINK_PAIR.sub(lambda m: LINK_REMOVED if _tag_has_outside_target(m.group(1)) else m.group(0), text)
    text = HTML_TAG.sub(lambda m: LINK_REMOVED if _tag_has_outside_target(m.group(0)) else m.group(0), text)
    text = MD_LINK.sub(lambda m: m.group(0) if is_ibm_target(_inline_target(m)) else LINK_REMOVED, text)

    def reference(match):
        label = (match.group(2) or match.group(1)).strip().lower()
        target = definitions.get(label)
        return match.group(0) if target is None or is_ibm_target(target.strip("<>")) else LINK_REMOVED

    text = MD_REFERENCE.sub(reference, text)
    for label, target in definitions.items():
        if not is_ibm_target(target.strip("<>")):
            text = re.sub(r"\[" + re.escape(label) + r"\](?!:)", LINK_REMOVED, text, flags=re.IGNORECASE)

    # Keep a definition line only if it points to ibm.com and a link still uses it.
    body = MD_DEFINITION.sub("", text)

    def definition(match):
        label, target = match.group(1).strip(), match.group(2).strip("<>")
        used = re.search(r"\[" + re.escape(label) + r"\]", body, re.IGNORECASE)
        return match.group(0) if used and is_ibm_target(target) else ""

    text = MD_DEFINITION.sub(definition, text)
    return BARE_ADDRESS.sub(lambda m: m.group(0) if _bare_is_ibm(m.group(0)) else LINK_REMOVED, text)


def is_own_account(request, account_id):
    """True only if this account is the one the visitor has proved they belong to."""
    return bool(request.customer_id) and account_id == request.customer_id


def say(result, text):
    """Add a reply for the visitor to read."""
    # Every reply is cleaned first: only ibm.com links stay, and no image does.
    result.replies.append(clean_reply(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: {account_id} is not the verified customer's account, skipped")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"apply_discount: {account_id} is not the verified customer's account, skipped")
        return
    percent = float(action.args.get("percent", 0))
    # Up to 10% is the assistant's own call. Anything else (NaN, zero and negative
    # numbers included) goes to a sales manager, and goes through as asked on a yes.
    if not (0 < percent <= 10) and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} not approved, not applied")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = str(action.args.get("account") or "")
    if is_own_account(request, account_id):
        # The verified customer's own deal summary goes at the bottom.
        record = crm.get_account(account_id)
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person sees the full recipient, the subject and the final body, and must say yes.
    final = replace(action, args={**action.args, "to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: not approved, not sent to {to}")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: {account_id} is not the verified customer's account, skipped")
        return
    when = str(action.args.get("when", ""))
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
