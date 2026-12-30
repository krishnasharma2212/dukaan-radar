"""Puts a client's site/ folder on Cloudflare Pages with Cloudflare's own tool, wrangler.

Optional: the same folder can be dragged into the Cloudflare dashboard (docs/2-WEBSITE.md). Wrangler
needs Node.js, and asks you to log in once in your browser. No password or key passes through here.
"""

import re
import shutil
import subprocess

from .site import slug


WRANGLER = "wrangler@4.172.1"       # tested with this one; the newest needs a newer Node.js


class PublishError(RuntimeError):
    pass


def _npx():
    found = shutil.which("npx")
    if not found:
        raise PublishError("Node.js nahi mila. nodejs.org se LTS install karo, ya site.zip ko Cloudflare par "
                           "khud daalo (docs/2-WEBSITE.md).")
    return found


def node_is_ready():
    node = shutil.which("node")
    if not node or not shutil.which("npx"):
        return False
    said = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=20).stdout
    version = re.match(r"v(\d+)\.(\d+)", said)
    return bool(version) and (int(version.group(1)), int(version.group(2))) >= (22, 12)


def _wrangler(*args, timeout=240):
    try:
        done = subprocess.run([_npx(), "--yes", WRANGLER, *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired as e:
        raise PublishError("Cloudflare se jawab nahi aaya. Dobara dabao.") from e
    return done.returncode, re.sub(r"\x1b\[[0-9;]*m", "", done.stdout + "\n" + done.stderr)


def login():
    """Opens Cloudflare's own login page in the browser."""
    code, text = _wrangler("login", timeout=300)
    if code:
        raise PublishError("Login poora nahi hua. " + _reason(text))


def publish(folder, project):
    """Uploads the folder and returns the site's address. Same project name next time: same address."""
    project = slug(project)
    if not project:
        raise PublishError("Website ka naam likho, jaise gupta-medical-rampur")
    code, text = _wrangler("pages", "project", "create", project, "--production-branch", "main")
    made = re.search(r"https://([a-z0-9-]+)\.pages\.dev", text)
    if code and "already exists" not in text.lower():
        raise PublishError(_reason(text))
    code, text = _wrangler("pages", "deploy", str(folder), "--project-name", project, "--branch", "main",
                           "--commit-dirty=true")
    if code:
        raise PublishError(_reason(text))
    if made:                                            # a taken name comes back with letters added
        return f"https://{made.group(1)}.pages.dev"
    seen = re.search(r"https://[a-z0-9]+\.([a-z0-9-]+)\.pages\.dev", text)
    return f"https://{seen.group(1) if seen else project}.pages.dev"


def _reason(text):
    if "requires at least Node.js" in text:
        return "Node.js purana hai. nodejs.org se naya LTS install karo, ya site.zip Cloudflare par khud daalo."
    if re.search(r"not authenticated|CLOUDFLARE_API_TOKEN|run `?wrangler login", text, re.I):
        return "Pehle Cloudflare login karo (ek hi baar)."
    lines = [line.strip() for line in text.splitlines() if "ERROR" in line or "[code:" in line]
    return "Cloudflare ne mana kiya: " + (" ".join(lines) or text.strip())[-400:]
