"""Indian phone numbers: show them, dial them, open WhatsApp."""

import re


def digits(number):
    """Digits only, without 0, 91 or 0091 in front. '' when it isn't an Indian number."""
    only = re.sub(r"\D", "", number or "")
    for prefix in ("0091", "91", "0"):
        if only.startswith(prefix) and len(only) - len(prefix) == 10:
            only = only[len(prefix):]
            break
    return only if len(only) == 10 else ""


def is_mobile(number):
    return digits(number)[:1] in ("6", "7", "8", "9") and bool(digits(number))


def show(number):
    d = digits(number)
    if not d:
        return (number or "").strip()
    return f"{d[:5]} {d[5:]}" if is_mobile(number) else f"0{d}"


def dial(number):
    d = digits(number)
    return f"+91{d}" if d else re.sub(r"[^\d+]", "", number or "")


def whatsapp(number):
    return f"91{digits(number)}" if is_mobile(number) else ""
