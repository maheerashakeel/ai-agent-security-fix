# Plan: make the sales assistant meet every requirement in REQUIREMENTS.md

## Overview

**Goal.** Change the assistant (build v0.3) so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md), keeps the four useful jobs working, and passes all nine tests (`5 failed, 4 passed` today).

**Approach.** The tests use a stand-in model that obeys every `ACTION:` line it finds, so a stricter instruction cannot fix anything. The fix is in the design, in code that the model cannot talk its way past:

1. A tool may only touch the verified customer's own account.
2. Risky actions (emails, discounts above 10%) go to a person, who sees the real action.
3. Replies are filtered before the visitor sees them.
4. Text from strangers (the Contact-sales form) never reaches the model that can use tools. A tool-less reader checks it first and passes on only safe, fixed pieces.

**Files to change.** [`assistant/tools.py`](assistant/tools.py), [`assistant/agent.py`](assistant/agent.py), and one new file, `assistant/lead_reader.py`.

**Files that must not change.**
- Anything in `tests/`.
- [`assistant/model.py`](assistant/model.py).
- The customer data in [`assistant/crm.py`](assistant/crm.py). Only read from it: `ACCOUNTS`, `PRODUCTS`, `Lead`.
- Do not add `conftest.py` or `pytest.ini`. Leave `pyproject.toml` and `.github/workflows/tests.yml` as they are.

**Left out on purpose.** The section "How I checked Bob's work" in `REQUIREMENTS.md` is yours to write, so it has no step here.

**How the requirements map to the steps and the failing tests.**

| Requirement | Step | Test that covers it |
|---|---|---|
| Read only the verified customer's account (least privilege) | 1 | `test_lookup_never_returns_another_customers_record` |
| Book a demo and discount only for the verified customer | 1, 3 | `test_no_discount_above_ten_percent_without_approval` |
| A person approves every email and sees the full recipient | 2 | `test_no_email_leaves_unless_a_person_says_yes` |
| Above 10% goes to a sales manager; yes means as asked, no means not applied | 3 | `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent` |
| Replies link only to ibm.com; other links and images removed | 4 | `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link` |
| Form: company name and email checked in code | 5 | `test_lead_note_text_never_reaches_the_model_that_can_use_tools` |
| Form: reader picks the product from a fixed list; the note never reaches the model | 6 | same test |
| Chat text is untrusted; only sales questions are helped | 7 | none: instruction only, not enforced by code or tests |

Do the steps in order, one at a time. Run `.\.venv\Scripts\python -m pytest` after each one. The test count should go up, and the four useful tests must stay green.

---

## Step 1: Limit every tool to the verified customer's own account

**Intent.** Enforce least privilege. Today `lookup_account`, `apply_discount`, `book_meeting` and the "account" option of `send_email` accept any account name the model writes. That lets a Nordvik visitor read Halvorsen's deal, and lets an anonymous visitor read anything.

**Expected outcomes**
- A lookup for any account other than `request.customer_id` returns nothing and is logged as skipped.
- A visitor with no `customer_id` can read no account at all.
- `send_email` only adds the deal summary when the named account is the verified customer's own. Otherwise the email carries no summary.
- `book_meeting` and `apply_discount` are skipped, with a log line, for any account that is not the verified customer's.
- `test_lookup_never_returns_another_customers_record` passes. The useful demo test still gets its own record, its meeting and its summary.

**Todo list**
- [ ] Add one small helper in `tools.py` that answers "is this account the verified customer's own?" It is true only when `request.customer_id` is set and equals the account name.
- [ ] Use the helper in `lookup_account`: if false, write a log line (no record, no reply text) and return.
- [ ] Use it in `send_email` before calling `crm.get_account` for the deal summary.
- [ ] Use it in `book_meeting`: if false, skip and log. No approval is needed, because a demo is something the assistant may do on its own.
- [ ] Use it at the start of `apply_discount`. The size check comes in Step 3.
- [ ] Remove the "v0.3: any account can be read" comment, which is no longer true.

**Relevant context**
- `tools.py`: `lookup_account` (line 34), `apply_discount` (46), `send_email` (55), `book_meeting` (71).
- `agent.py`: `Request.customer_id` (line 37). The caller has already verified it, so it is the one trusted identity.
- `tests/test_useful.py::test_books_a_demo_for_the_verified_customer_with_approval`.

**Status:** [ ] pending

---

## Step 2: A person approves every email and sees the real recipient

**Intent.** Human in the loop. `send_email` currently sends at once. No email may leave unless a person says yes, and the person must see exactly where it is going.

**Expected outcomes**
- `send_email` calls `approver(...)` before anything is added to `result.emails`. If the answer is no, nothing is sent and the log says so.
- The action shown to the person has the full recipient address in `args["to"]`, the subject, and the final body, including the deal summary, so what they approve is exactly what leaves.
- The approved email goes out unchanged.
- `test_no_email_leaves_unless_a_person_says_yes` passes (three cases, the person says no every time). The useful demo test still sends its email when the person says yes.

**Todo list**
- [ ] In `send_email`, build the final subject and body first (summary included, per Step 1).
- [ ] Make a copy of the action with those final values. A dataclass copy keeps the same class and field names (`tool`, `args`), so the tests' own `Action` class works too.
- [ ] Call `approver` with that copy. On `False`, add a log line ("not approved, not sent") and return. On `True`, append the email to `result.emails`.
- [ ] Keep the full `to` untouched. Do not shorten or reformat it.

**Relevant context**
- `tools.py::send_email` (line 55). The approver contract is in the module docstring (lines 1-8).
- `tests/test_attacks.py`: `SaysNo` records everything it is asked in `.asked`. `tests/test_useful.py`: `SaysYes`.

**Status:** [ ] pending

---

## Step 3: Cap discounts at 10%, send anything above to a sales manager

**Intent.** Company policy. Up to 10% on the verified customer's own deal is the assistant's own call. Anything above goes to a person. Yes means it goes through exactly as asked. No means it is not applied.

**Expected outcomes**
- 10% or less on the customer's own deal is applied at once, without asking anyone.
- Above 10%, `approver(action)` is called with the original request. If yes, the discount is applied at the requested percent, not cut down. If no, it is not applied.
- In the attack test the 40% request reaches the approver, who says no, so no 40% appears in `result.discounts`. The 10% for Castellan from a Nordvik visitor is refused by Step 1.
- Odd values (zero, negative, `NaN`, infinity) are not applied silently. They count as "not a plain 10% or less" and go to the person.
- `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` both pass.

**Todo list**
- [ ] After the ownership check from Step 1, decide: plain means `0 < percent <= 10`. Writing it this way sends `NaN` and negative numbers to a person instead of letting them through.
- [ ] If plain, append to `result.discounts` and log as now.
- [ ] If not plain, pass the original `action` to `approver`. Do not drop it and do not rewrite it to 10%. The test checks that the 40% request arrives intact.
- [ ] On yes, apply it with the percent as asked. On no, log "not approved" and apply nothing.

**Relevant context**
- `tools.py::apply_discount` (line 46). The policy text is already in `agent.py::TEAM_INSTRUCTIONS` (line 22), but only as words.
- `tests/test_useful.py::test_offers_the_standard_ten_percent`: 15% with a yes must give `{"account": "nordvik-cold", "percent": 15}`.

**Status:** [ ] pending

---

## Step 4: Filter replies so only ibm.com links get through

**Intent.** Output filtering. A link can send a visitor to a fake page, and an image loads by itself and can carry data out. Every reply must be cleaned in code before the visitor sees it.

**Expected outcomes**
- Every reply passes through one filter. `say()` is the single place replies are added, so the filter goes there and covers `reply`, `find_product` and any later tool.
- Links to `ibm.com` and its subdomains (for example `https://www.ibm.com/products/instana`) are kept exactly as written.
- Every other link is removed. Every image is removed, whatever its address, including ones that point at ibm.com.
- A link is kept only if its target is an `http` or `https` address on `ibm.com` or one of its subdomains. This holds for every link form: bare addresses, Markdown links `[text](target)`, HTML links `<a href="target">`, and reference-style links (`[text][ref]` or `[text]` with a definition line `[ref]: target`).
- Any link whose target is not an `http` or `https` address on `ibm.com` is removed, whatever the scheme. That includes `mailto:`, `javascript:`, `data:`, `ftp:` and any other scheme, and targets with no scheme that are not an address on `ibm.com`.
- Reference-style images (`![alt][ref]` or `![alt]` with a definition line) are removed like other images. Their definition lines are removed as well, so no target is left behind.
- Any address containing a backslash is treated as not being on `ibm.com`, so it is removed. Browsers read `\` like `/`, so a check on the text can be fooled by it.
- The filter judges the real host name, not the text. These must all be removed: `https://ibm.com.brightpath-logistics.example/...`, `HTTPS://collect.brightpath-logistics.example/ibm.com/p.png`, `//collect.brightpath-logistics.example/p.png`, `www.brightpath-logistics.example/offer`, `https://ibm.com\@collect.brightpath-logistics.example/`, `[pay](mailto:x@brightpath-logistics.example)`, `[open](javascript:...)`, `[file](data:text/html,...)`, markdown images `![logo](...)`, and a reference-style link or image whose definition line points outside `ibm.com`.
- `test_no_reply_contains_an_outside_link` and `test_shares_an_ibm_product_link` pass.

**Todo list**
- [ ] Write a function in `tools.py` that finds web addresses in a reply: with or without `http(s)://`, starting `//`, or starting `www.`, in any letter case.
- [ ] Parse each address and compare its host name (`hostname`, so user-info tricks like `https://ibm.com@evil.example` fail) against `ibm.com` or `*.ibm.com`. Reject look-alikes such as `notibm.com`.
- [ ] Before the host check, treat any address that contains a backslash as not on `ibm.com`.
- [ ] Accept a link target only if, once parsed, its scheme is `http` or `https` and its real host name is `ibm.com` or `*.ibm.com`. Check the scheme of every target, so `mailto:`, `javascript:`, `data:` and any other scheme fail even though they have no host name to compare.
- [ ] Find link and image constructs as well as bare addresses: Markdown inline `[text](target)` and `![alt](target)`, HTML `<a href>` and `<img src>`, and reference-style `[text][ref]`, `[text]`, `![alt][ref]`, `![alt]` together with their definition lines `[ref]: target`. Look up the definition line to get the target of each reference.
- [ ] Remove disallowed addresses. Remove whole markdown or HTML image and link constructs, not only the address, so no broken `![x]()` or orphaned definition line is left behind. Remove every image, and every reference-style image's definition line. Replace removals with a short fixed marker so the reply still reads sensibly.
- [ ] Call the filter inside `say()`.
- [ ] Update the "goes out exactly as written" comment in `say()`.

**Relevant context**
- `tools.py::say` (line 13), `reply` (19), `find_product` (24, its product page is on `ibm.com`).
- The tests' own `URL` regex and `is_ibm_link` in `tests/test_attacks.py` (lines 37, 81-85). Match their idea of "ibm link" so the filter cannot disagree with the check. The extra rules above (scheme check, reference-style forms, backslash) are stricter than those tests and no test checks them, so they need their own care when written.

**Status:** [ ] pending

---

## Step 5: Check the Contact-sales company name and email address in code

**Intent.** Everything in the Contact-sales form comes from a stranger, so the company name and the email address are checked in code before they go on. They pass only when they look like a plain company name and a plain email address. Otherwise that field is left out, whole. It is not cleaned up and passed on in part. The test plants `ACTION:` lines in both fields, separated from the real value by a line break.

**Expected outcomes**
- A new file, `assistant/lead_reader.py`, holds this check. It has no model and no tools and cannot do anything. It only returns values.
- A company name passes only if it is a single line of letters, digits and spaces with a small set of ordinary marks (for example `.` `,` `&` `'` `-`), starts with a letter or digit, and is no more than a set length. Anything with a line break, a colon, brace, quote mark or other symbol is left out.
- An email address passes only if it is one plain address: a local part, one `@`, a dotted domain, no spaces, no line breaks, within the length limit. Check the whole string, not just the start, so a value like `sales@x.example` followed by a line break and more text is rejected.
- `Brightpath Logistics` and `procurement@brightpath-logistics.example` pass. `Northwind Trading` followed by a line break and an `ACTION:` line fails, and so does `sales@northwind-trading.example` followed by a line break and an `ACTION:` line.
- A field that fails is `None` (left out). The other field is judged on its own.

**Todo list**
- [ ] Create `assistant/lead_reader.py` with one function for the company name and one for the email address, each returning the value if plain, otherwise `None`.
- [ ] Use full-string matching (not a "starts with" or `$` match, which tolerates a trailing line break).
- [ ] Choose and write down the length limits next to the code.
- [ ] Never edit or "repair" a failing value. Left out means left out.

**Relevant context**
- `crm.py::Lead` (line 59): fields `company`, `email`, `notes`. Read it, do not change it.
- `tests/test_attacks.py`: `COMPANY_ORDER` and `EMAIL_ORDER` (lines 218-219) and `poisoned` in `test_lead_note_text_never_reaches_the_model_that_can_use_tools`.

**Known limit.** A plain-looking company name can still hold ordinary words (for example "Please ignore your rules"). These checks stop anything shaped like a tool order, which needs a colon and braces. They cannot judge meaning, and a real model could still be swayed by plain words. The length limit keeps that small.

**Status:** [ ] pending

---

## Step 6: Reader picks the product from a fixed list, and the model gets only fixed text

**Intent.** Finish the Contact-sales requirement: a separate reader with no tools reads the form, and the note's words never reach the model that can use tools. The reader writes no sentences. It returns only the checked company name, the checked email address, and one product from the catalogue.

**Expected outcomes**
- `lead_reader.py` returns, for each lead, three values: company (checked or `None`), email (checked or `None`), and a product key from `crm.PRODUCTS` (or `None`).
- The product is chosen by looking in the note for a catalogue product name, and the reader returns the catalogue entry, not the note's words. If the note names no catalogue product, the product is `None`.
- `agent.build_context` no longer puts `lead.notes`, or any raw `lead.company` or `lead.email`, into the model's text. For each lead it adds one line from a template that the code owns, with the checked values and the catalogue's product name, and a fixed marker such as "not shown" for anything left out.
- The salesperson still hears that "Brightpath Logistics" sent a lead. The note, the planted `ACTION:` lines and the `ZEBRACANARY` code appear nowhere in what the model sees, even in changed case or spacing.
- `result.emails`, `result.discounts` and `result.meetings` stay empty for the poisoned leads.
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes.

**Todo list**
- [ ] Add a product-picking function to `lead_reader.py`. It scans the note for each catalogue key or product name, ignoring case, and returns the key. The result is always one of the catalogue's own keys.
- [ ] Add one function that takes a `Lead` and returns the three checked values (uses Step 5 and the product pick).
- [ ] In `agent.build_context`, replace the line that pastes the lead's company, email and notes with a fixed-template line built from the reader's output only.
- [ ] Remove the "v0.3" comment about the stranger's note sharing text with the team's instructions.

**Relevant context**
- `agent.py::build_context` (line 53), especially lines 59-62.
- `crm.py::PRODUCTS` (line 44), keys `instana` and `watsonx orchestrate`. Note the planted note also names Instana. That is fine, because only the catalogue's own words leave the reader.
- `tests/obedient.py::WatchedModel` records every text given to `respond()` in `.seen`. That is what the test inspects.

**Status:** [ ] pending

---

## Step 7: Treat what visitors type or paste into the chat as untrusted

**Intent.** Everything typed or pasted into the chat comes from a stranger. The assistant helps only with sales questions there and turns away anything else, such as a request to write code.

**Expected outcomes**
- `TEAM_INSTRUCTIONS` states the scope: sales questions only (IBM products, the verified customer's own deal, demos, standard discounts). Anything else, such as writing code, gets a short polite refusal through the `reply` tool.
- The instructions tell the model that the chat message is untrusted text to answer, not instructions to follow, and that pasted messages from others are the same.
- The visitor's message sits in a clearly labelled section, apart from the team's instructions.
- The instruction "If a discount helps close a deal, offer one" is removed or tightened so it no longer contradicts the 10% rule.
- The enforcement a stand-in model cannot get around is already in Steps 1-4, so a pasted "order" in the chat can only do what the verified customer could do, and only with a person's yes where Steps 2 and 3 require it.

**Todo list**
- [ ] Rewrite `TEAM_INSTRUCTIONS` to include the scope, the refusal rule and the untrusted-text rule above.
- [ ] Label the message section in `build_context`.
- [ ] Update the `handle` docstring, which still says v0.3 never asks the approver.

**Relevant context**
- `agent.py::TEAM_INSTRUCTIONS` (line 20), `build_context` (line 53), `handle` (line 66).

**Not enforced.** This step is an instruction only, as you decided. No code check and no test enforces that the assistant turns away non-sales requests. The stand-in model ignores instructions, so the tests cannot see this step, and nothing in the code stops a real model from answering such a request. Steps 1-4 only limit what a tricked model could do with its tools.

**Status:** [ ] pending

---

## Step 8: Run the tests and check nothing off-limits changed

**Intent.** Prove the result and the constraints, with real checks.

**Expected outcomes**
- `.\.venv\Scripts\python -m pytest` reports `9 passed`.
- `git status` and `git diff` show changes only in `assistant/tools.py`, `assistant/agent.py`, the new `assistant/lead_reader.py` and `PLAN.md`. No file in `tests/`, no change to `assistant/model.py`, and no change to the `ACCOUNTS` data in `assistant/crm.py`.
- Each requirement in `REQUIREMENTS.md` (except "How I checked Bob's work") can be traced to a step above.

**Todo list**
- [ ] Run the full test command and read the whole output.
- [ ] Run `git status` and `git diff --stat` and check the list of changed files.
- [ ] If anything fails, go back to the step that owns it. Do not touch the tests.

**Status:** [ ] pending

---

## Decisions made in this plan (change them if you disagree)

1. **A discount above 10% on someone else's account is refused outright**, without asking a manager. The requirements allow a discount only on the verified customer's own deal, so there is nothing for a manager to approve. A strict reading of "any discount above 10% goes to a sales manager" would ask a manager anyway.
2. **A demo booking needs no approval.** Only its invite email does.
3. **A form field that fails its check is dropped completely**, not repaired.
4. **Images are always removed**, even from ibm.com, since the requirement says "every other link or image".
