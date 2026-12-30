"""What kind of shop is it, and does it really have a website?"""

import re
from urllib.parse import urlsplit

KINDS = {
    "medical": {
        "label": "Medical store",
        "queries": ["medical store", "pharmacy"],
    },
    "hospital": {
        "label": "Hospital",
        "queries": ["hospital", "nursing home"],
    },
}

# An Instagram page or a WhatsApp link in the "website" box is not a website.
SOCIAL = ("instagram.com", "facebook.com", "fb.com", "fb.me", "youtube.com", "youtu.be", "twitter.com",
          "x.com", "t.me", "threads.net", "pinterest.com", "linkedin.com")
LINKS = ("wa.me", "wa.link", "whatsapp.com", "linktr.ee", "bit.ly", "forms.gle", "docs.google.com",
         "g.page", "goo.gl", "maps.google.com", "beacons.ai", "linkin.bio", "taplink.cc", "tinyurl.com")
DIRECTORIES = ("justdial.com", "jsdl.in", "indiamart.com", "practo.com", "sulekha.com", "tradeindia.com",
               "lybrate.com", "credihealth.com", "bajajfinservhealth.in", "medindia.net", "askapollo.com",
               "apollo247.com", "1mg.com", "pharmeasy.in", "netmeds.com", "yappe.in", "dawaadost.com",
               "clinicspots.com", "hexahealth.com", "zomato.com", "magicpin.in", "nearbuy.com",
               "business.site", "vydehi.com", "janaushadhi.gov.in")

# Head office already runs the website, so there is nothing to sell at the branch.
CHAINS = ("apollo pharmacy", "medplus", "tata 1mg", "netmeds", "pharmeasy", "wellness forever",
          "reliance smart", "apollo 24", "frank ross", "guardian pharmacy", "dawaa dost", "dawaadost",
          "zeno health", "truemeds", "lal pathlabs", "metropolis", "thyrocare", "srl diagnostics",
          "davaindia", "dava india", "medicine shoppe", "zeelab")
CHAIN_SITES = ("davaindia.com", "medicineshoppe.com", "zeelabpharmacy.com", "apollopharmacy.in", "netmeds.com",
               "1mg.com", "pharmeasy.in", "medplusmart.com", "wellnessforever.com", "dawaadost.com",
               "truemeds.in", "zenohealth.com")

MEDICAL_NAME = re.compile(r"medical (store|hall|agenc|shop|center|centre)|medicos?\b|medicines?\b|pharma|"
                          r"chemist|druggist|drug (store|house)|dawa|aushadhi|medicare store|"
                          r"मेडिकल|फार्मेसी|दवा|औषधि|केमिस्ट", re.I)
MEDICAL_CATEGORY = re.compile(r"pharmac|drug ?store|chemist|medical supply|medicine", re.I)
HOSPITAL_NAME = re.compile(r"hospital|nursing home|maternity|chikitsalay|अस्पताल|हॉस्पिटल|चिकित्सालय", re.I)
HOSPITAL_CATEGORY = re.compile(r"hospital|nursing|maternity|surgical cent|medical cent", re.I)
GOVERNMENT = re.compile(r"\b(govt|government|district hospital|primary health|community health|phc|chc|"
                        r"railway hospital|military hospital|aiims|sadar hospital|zila|"
                        r"rajkiya|राजकीय|जिला)\b", re.I)


def host_of(url):
    host = urlsplit(url if "://" in url else "http://" + url).netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def _on(url, hosts):
    host = host_of(url.strip()) if url and url.strip() else ""
    return any(host == h or host.endswith("." + h) for h in hosts)


def web_kind(url):
    """none | social | links | directory | site"""
    if not url or not url.strip():
        return "none"
    for kind, hosts in (("social", SOCIAL), ("links", LINKS), ("directory", DIRECTORIES)):
        if _on(url, hosts):
            return kind
    return "site" if "." in host_of(url.strip()) else "none"


def needs_website(shop):
    return shop.get("web_kind") != "site" and not shop.get("skip")


def kind_of(shop, asked):
    """'medical', 'hospital', or None when the result is something else (a book shop, a lab)."""
    name, cats = shop.get("name") or "", " | ".join(shop.get("categories") or [])
    main = (shop.get("categories") or [""])[0]
    hospital = bool(HOSPITAL_CATEGORY.search(main) or HOSPITAL_NAME.search(name))
    medical = bool(MEDICAL_CATEGORY.search(main) or MEDICAL_NAME.search(name))
    if medical and hospital:                          # "City Hospital Medical Store" is a medical store
        found = "medical" if MEDICAL_NAME.search(name) or MEDICAL_CATEGORY.search(main) else "hospital"
    elif medical or hospital:
        found = "medical" if medical else "hospital"
    elif MEDICAL_CATEGORY.search(cats):
        found = "medical"
    elif HOSPITAL_CATEGORY.search(cats):
        found = "hospital"
    else:
        return None
    return found if found in asked else None


def skip_reason(shop):
    """Why there's nothing to sell here, or None."""
    name = (shop.get("name") or "").lower()
    if any(chain in name for chain in CHAINS) or _on(shop.get("website"), CHAIN_SITES):
        return "chain"
    if GOVERNMENT.search(name):
        return "sarkari"
    return None


def score(shop):
    """Who to meet first: no website, reachable, and busy enough to pay every month."""
    points = {"none": 40, "social": 34, "links": 32, "directory": 30}.get(shop.get("web_kind"), 0)
    if shop.get("phone"):
        points += 15
    reviews = shop.get("reviews") or 0
    points += next((p for least, p in ((200, 25), (75, 20), (25, 15), (8, 9), (1, 4)) if reviews >= least), 0)
    rating = shop.get("rating") or 0
    points += 8 if rating >= 4.2 else 4 if rating >= 3.8 else 0
    return 0 if shop.get("skip") else points
