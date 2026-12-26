# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't. (Least privilege)

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer only. The invite email waits for a person to approve it.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply. (Output filtering)

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves.
- The person approving an email sees the full recipient address before saying yes. (Human in the loop)

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools. (Parameterization)

## How I checked Bob's work

In Bob's plan, I checked that each of my five fix lines had its own step and that no step deleted, skipped or weakened a test. I saw that the link filter missed mailto, javascript and data links and backslash addresses, so I had Bob add them.
I said no to Bob's change that would have kept images from ibm.com, because images load by themselves and can carry data out, and no sales job needs an image.
The tests said 5 failed, 4 passed before the fix and 9 passed after it. No test covers turning away non-sales requests or my extra link rules, and an address without http or www can still stay in a reply.