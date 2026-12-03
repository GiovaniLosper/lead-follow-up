# Lead Follow-up: walkthrough

How to use the app, how it works and why it was built this way. All sample people are fictional.

## 1. The problem

An enquiry arrives, nobody owns it, and a day later the customer has gone elsewhere. This app makes
every enquiry visible, gives it a deadline and nudges sales when the deadline passes.

```
enquiry -> log to sheet -> acknowledge + alert sales -> deadline -> reminder if nobody follows up
                                                          |
                                                          +-> person approves the follow-up
```

## 2. Start it

```sh
python3 run.py
```

Your browser opens at `http://127.0.0.1:8775`. Press `Ctrl+C` to stop.

The demo clock starts at 14:00 on 3 December 2026 and then runs normally, so the sample leads begin
in the same state on a fresh start. Add `--live-clock` to use the real time.

## 3. Use it

### Step 1: see what is overdue

![Lead desk](light.png)

The count at the top is the number of open leads past their deadline. Open leads are sorted by time
remaining, so the most overdue comes first. Filter by **Hot**, **Warm**, **Cool** or **Done**.

### Step 2: log an enquiry

![New enquiry form](new-enquiry.png)

Select **New enquiry** (`N`). This stands in for a website form or an incoming email. Try the message
*"Urgent: can you quote for event signage today?"*. It is rated hot and given 2 hours.

Logging it immediately:

1. Adds a row to `outbox/leads.csv`.
2. Saves an acknowledgement to the enquirer, `L-108-acknowledgement.eml` for the first new lead.
3. Saves an alert to sales, `L-108-sales-alert.eml`.

### Step 3: follow up

Select a lead, read the enquiry, edit the reply and select **Approve follow-up** (`A`).

![A lead after follow-up](followed-up.png)

The reply is saved as `<id>-follow-up.eml` and the lead moves to **Done**. **Close lead** (`C`) ends a
lead without a reply, such as spam. **Reopen** returns it to the open list and deletes the follow-up
file.

### Step 4: reminders

When an open lead passes its deadline, one `<id>-reminder.eml` addressed to sales is written. The
check runs whenever the page loads or refreshes, which it does every 30 seconds.

### Step 5: start over

Stop the app, delete `outbox/` and run it again.

### Narrow screens

<img src="mobile.png" alt="Narrow layout" width="300">

The server only accepts connections from the computer it runs on.

## 4. How it works

```
run.py            options, demo clock, starts the server
leads/core.py     rules: validate, prioritise, log, remind, follow up
leads/server.py   serves the page and a small JSON API
web/              index.html, app.css, app.js (no framework, no build step)
data/             sample enquiries
tests/            unit tests for the rules
```

- `PRIORITIES` is one table of keywords and deadlines. Keywords match whole words, so "book" does not
  match "facebook". Hot is checked first.
- `Pipeline` keeps its state in `outbox/leads.json` and rewrites `leads.csv` after each change.
- The sample file is only read when there is no saved state.
- The clock is passed in, so tests can move time forward without waiting.

| Request | Body | Result |
|---|---|---|
| `GET /api/state` | none | Current time and leads; writes due reminders |
| `POST /api/lead` | `name`, `email`, `message`, `source` | Logs an enquiry |
| `POST /api/follow` | `id`, `subject`, `body` | Saves the follow-up |
| `POST /api/close` | `id` | Closes the lead |
| `POST /api/reopen` | `id` | Reopens it |

## 5. Design decisions

| Decision | Reason | Trade-off |
|---|---|---|
| Keyword rules | Predictable and easy to explain | Misses meaning: "not urgent" rates hot |
| Automatic acknowledgement, approved follow-up | Fast response, but a person writes the real reply | Follow-up waits for someone |
| CSV export | Works with any spreadsheet app | One-way: edits to the CSV are not read back |
| Files instead of sending | No passwords or API keys | Sending is a separate step |

## 6. Safety

- Names, email addresses and message length are validated; line breaks are refused in headers.
- Cells that a spreadsheet could run as a formula are prefixed with `'`.
- The page inserts enquiry text as text, never as HTML.
- The server listens on `127.0.0.1` only, checks the `Host` header, requires JSON for changes and
  sets a content security policy. There is no login, so do not expose it to a network.

## 7. Tests

```sh
python3 -m unittest
```

Seven tests cover priority matching, intake files, one-time reminders, no reminder after follow-up,
persistence and reopening, bad input and spreadsheet formulas. The server and interface have no
automated tests.

## 8. Limitations and next steps

- No real form endpoint or mailbox connection, and nothing is sent.
- Reminders are only generated while the app is running and a page requests an update.
- Deadlines use calendar hours, not business hours.
- No duplicate detection and no assignment to individual salespeople.
- A reopened lead does not get a second reminder.
- The sample enquiries get acknowledgement and alert files on first start, as if just received.
- Unapproved edits are lost if the page is reloaded.
