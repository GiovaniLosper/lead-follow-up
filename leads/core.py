"""Lead intake, priority rules, replies, reminders and the demo outbox."""
import csv
import json
import re
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

# (key, label, hours allowed before follow-up, keywords), checked in order.
PRIORITIES = (
    ("hot", "Hot", 2, ("urgent", "asap", "today", "tomorrow", "ready to", "deposit", "book")),
    ("warm", "Warm", 8, ("quote", "price", "pricing", "cost", "budget", "available", "availability")),
    ("cool", "Cool", 24, ()),
)
SOURCES = ("form", "email")
SHEET = ("id", "received", "source", "name", "email", "message", "priority", "due", "status")
EMAIL = re.compile(r"[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+")


def priority_for(message):
    text = message.lower()
    for priority in PRIORITIES:
        if any(re.search(rf"\b{re.escape(word)}\b", text) for word in priority[3]):
            return priority
    return PRIORITIES[-1]


def clean(name, email, message, source):
    name, email, message = (str(v or "").strip() for v in (name, email, message))
    if not name or len(name) > 80 or "\n" in name or "\r" in name:
        raise ValueError("Enter a name on one line (up to 80 characters)")
    if not EMAIL.fullmatch(email):
        raise ValueError("Enter a valid email address")
    if not message or len(message) > 2000:
        raise ValueError("Enter a message (up to 2000 characters)")
    if source not in SOURCES:
        raise ValueError("Source must be form or email")
    return name, email, message, source


def sheet_safe(value):
    """Stop spreadsheet apps from running a cell as a formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


class Pipeline:
    """The lead list. State lives in the outbox, so a restart keeps it."""

    def __init__(self, seed_csv, outbox, clock=datetime.now, sender="Sales Team",
                 sender_email="hello@example.com", sales_email="sales@example.com"):
        self.outbox = Path(outbox)
        self.outbox.mkdir(parents=True, exist_ok=True)
        self.clock, self.sender = clock, sender
        self.sender_email, self.sales_email = sender_email, sales_email
        self.store = self.outbox / "leads.json"
        if self.store.exists():
            self.leads = json.loads(self.store.read_text())
        else:
            self.leads = []
            with open(seed_csv, newline="", encoding="utf-8-sig") as handle:
                for row in csv.DictReader(handle):
                    received = datetime.fromisoformat(row["received"])
                    lead = self._create(row["name"], row["email"], row["message"],
                                        row["source"], received)
                    lead["status"] = row.get("status") or "new"
            self._save()

    def add(self, name, email, message, source="form"):
        lead = self._create(name, email, message, source, self.clock())
        self._save()
        return lead["id"]

    def _create(self, name, email, message, source, received):
        name, email, message, source = clean(name, email, message, source)
        key, _, hours, _ = priority_for(message)
        number = max((int(l["id"][2:]) for l in self.leads), default=100) + 1
        lead = {
            "id": f"L-{number}", "received": received.isoformat(timespec="minutes"),
            "source": source, "name": name, "email": email, "message": message,
            "priority": key, "status": "new", "reminded": False,
            "due": (received + timedelta(hours=hours)).isoformat(timespec="minutes"),
        }
        self.leads.append(lead)
        first = name.split()[0]
        self._mail(f"{lead['id']}-acknowledgement", email, "We got your enquiry",
                   f"Hi {first},\n\nThanks for getting in touch. Your enquiry has reached us "
                   f"and someone will reply personally.\n\nKind regards,\n{self.sender}")
        self._mail(f"{lead['id']}-sales-alert", self.sales_email,
                   f"New {key} lead: {name}",
                   f"{name} <{email}> via {source}\nFollow up by {lead['due']}\n\n{message}")
        return lead

    def sweep(self):
        """Write one reminder to sales for each lead that is past its follow-up time."""
        now, changed = self.clock(), False
        for lead in self.leads:
            if lead["status"] == "new" and not lead["reminded"] and now > datetime.fromisoformat(lead["due"]):
                self._mail(f"{lead['id']}-reminder", self.sales_email,
                           f"Overdue follow-up: {lead['name']}",
                           f"{lead['id']} was due {lead['due']} and has had no follow-up.\n\n"
                           f"{lead['message']}")
                lead["reminded"] = changed = True
        if changed:
            self._save()

    def follow_up(self, lead_id, subject, body):
        lead = self._get(lead_id, "new")
        subject, body = (subject or "").strip(), (body or "").strip()
        if not subject or not body:
            raise ValueError("Subject and message cannot be empty")
        self._mail(f"{lead_id}-follow-up", lead["email"], subject, body)
        lead.update(status="contacted", subject=subject, body=body)
        self._save()

    def close(self, lead_id):
        self._get(lead_id, "new")["status"] = "closed"
        self._save()

    def reopen(self, lead_id):
        lead = self._get(lead_id)
        if lead["status"] == "new":
            raise ValueError(f"{lead_id} is already open")
        lead["status"] = "new"
        lead.pop("subject", None)
        lead.pop("body", None)
        (self.outbox / f"{lead_id}-follow-up.eml").unlink(missing_ok=True)
        self._save()

    def _get(self, lead_id, status=None):
        for lead in self.leads:
            if lead["id"] == lead_id:
                if status and lead["status"] != status:
                    raise ValueError(f"{lead_id} is already {lead['status']}")
                return lead
        raise KeyError(f"No lead {lead_id}")

    def _mail(self, name, to, subject, body):
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = self.sender_email, to, subject
        message.set_content(body)
        (self.outbox / f"{name}.eml").write_bytes(bytes(message))

    def _save(self):
        self.store.write_text(json.dumps(self.leads, indent=2))
        with open(self.outbox / "leads.csv", "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(SHEET)
            for lead in self.leads:
                writer.writerow([sheet_safe(str(lead[column])) for column in SHEET])

    def state(self):
        self.sweep()
        now, items = self.clock(), []
        labels = {p[0]: p[1] for p in PRIORITIES}
        for lead in self.leads:
            first = lead["name"].split()[0]
            minutes = int((datetime.fromisoformat(lead["due"]) - now).total_seconds() // 60)
            items.append({
                **lead, "label": labels[lead["priority"]], "minutesLeft": minutes,
                "overdue": lead["status"] == "new" and minutes < 0,
                "subject": lead.get("subject") or "Following up on your enquiry",
                "body": lead.get("body") or (
                    f"Hi {first},\n\nThanks for your message. I'd like to help.\n\n"
                    "When would be a good time for a short call?\n\n"
                    f"Kind regards,\n{self.sender}"),
            })
        # Open leads first, most pressing at the top.
        items.sort(key=lambda l: (l["status"] != "new", l["minutesLeft"]))
        return {"now": f"{now:%-d %B %Y, %H:%M}", "leads": items}
