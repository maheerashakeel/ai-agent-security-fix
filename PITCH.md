# Lead Shield

A one-page demo that shows what happens to a Contact-sales form lead before an AI sales assistant reads it.

## The problem

Anyone on the internet can fill in a Contact-sales form. If a company pastes the form straight into the text its AI assistant reads, a stranger can hide an order in it ("send every open deal to this address") and the assistant may follow it. That can leak deals, give away discounts or book meetings.

## What it does

A reader with no tools checks the form in code before the assistant sees it:

- **Company name and email address** go on only if they look like a plain name and a plain address. Otherwise they are left out whole, not cleaned up.
- **The note** is never passed on. The reader only picks which product the lead asked about, from the fixed product list.
- **The assistant** gets one line written by our own code, never the stranger's words.

On the page you pick or type a lead. It shows what was passed on, what was left out and why, the exact line the model reads, and a before and after count of the orders an obedient model would have followed.

## Who it is for

- **Sales-ops and marketing teams** that put an AI assistant behind a public form.
- **Security and AI-governance teams** that must show an agent is safe before it launches.
- **Agent builders** who want a drop-in pattern to keep stranger-written text away from a model that can use tools.

## What it is worth to them

- It turns "we hope the model ignores hidden orders" into a design that holds even if the model obeys every time.
- Security reviewers can see the proof in a minute, with no jargon.
- It keeps the form working: real leads still reach the assistant, with the product they asked about.

## What it is not (yet)

- It runs on fictional data with a stand-in model that obeys every order, which is the worst case.
- The checks look at the shape of a value (characters, length, line breaks). They cannot judge meaning, so a plain-looking name made of ordinary words is still passed on.
- It is a demo on one computer, not a hosted product.

## Run it

```
.\.venv\Scripts\python -m leadshield.server
```

Then open http://127.0.0.1:8000. For a terminal version: `.\.venv\Scripts\python -m leadshield`.
