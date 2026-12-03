# Lead Follow-up

Enquiries get lost between a website form, an inbox and a busy sales team. Lead Follow-up logs each
one to a spreadsheet, acknowledges it, flags it to sales and raises a reminder if nobody follows up
in time.

> Portfolio demo. All people are fictional, and **no email is ever sent**: messages are saved as
> `.eml` files in `outbox/`.

![Lead desk](docs/light.png)

<details><summary>Dark theme</summary>

![Lead desk, dark theme](docs/dark.png)
</details>

**[Read the walkthrough](docs/WALKTHROUGH.md)** for a step-by-step guide and an explanation of the code.

## Run it

Needs Python 3.10+ on macOS or Linux. No packages to install.

```sh
python3 run.py
```

## Features

| Priority | Triggered by words such as | Follow up within |
|---|---|---|
| Hot | urgent, today, ready to, book | 2 hours |
| Warm | quote, price, budget, availability | 8 hours |
| Cool | anything else | 24 hours |

- Automatic acknowledgement to the enquirer and alert to sales.
- One reminder to sales when a lead becomes overdue.
- A person edits and approves every follow-up. Leads can be closed or reopened.
- `leads.csv` export that opens in any spreadsheet app.
- Keyboard: `N` new enquiry, `A` approve, `C` close, `J` / `K` next and previous.
- Light and dark themes, and a narrow-screen layout.

Tests: `python3 -m unittest`
