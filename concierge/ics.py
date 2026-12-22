"""Minimal RFC 5545 calendar feed. Events are stable (UID = session id) so calendar apps update, not duplicate."""
from datetime import datetime, timedelta, timezone


def _esc(t: str) -> str:
    return t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    """Lines longer than 75 octets are folded with CRLF + space."""
    raw, out = line.encode(), []
    while len(raw) > 75:
        cut = 75
        while raw[cut] & 0xC0 == 0x80:  # don't split a UTF-8 character
            cut -= 1
        out.append(raw[:cut].decode())
        raw = b" " + raw[cut:]
    out.append(raw.decode())
    return "\r\n".join(out)


def _utc(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def build(name: str, events: list[dict], stamp: datetime) -> str:
    """events: {uid, starts_at (iso), duration (s), summary, description, status (CONFIRMED|TENTATIVE)}."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//crossfit-concierge//EN", "CALSCALE:GREGORIAN",
             f"X-WR-CALNAME:{_esc(name)}", "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"]
    for e in events:
        start = datetime.fromisoformat(e["starts_at"])
        lines += ["BEGIN:VEVENT", f"UID:{e['uid']}@crossfit-concierge", f"DTSTAMP:{stamp.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}",
                  f"DTSTART:{_utc(e['starts_at'])}", f"DTEND:{(start + timedelta(seconds=e['duration'])).astimezone(timezone.utc):%Y%m%dT%H%M%SZ}",
                  f"SUMMARY:{_esc(e['summary'])}", f"DESCRIPTION:{_esc(e.get('description', ''))}",
                  f"STATUS:{e.get('status', 'CONFIRMED')}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(x) for x in lines) + "\r\n"
