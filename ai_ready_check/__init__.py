"""ai-ready-check: does a local business website give AI assistants what they need to recommend it?

Ten plain checks on the homepage, up to 3 linked pages (FAQ, services, contact, about) and robots.txt.
No API keys, no AI calls, standard library only.
"""
from __future__ import annotations

import gzip
import ipaddress
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
import zlib
from dataclasses import asdict, dataclass

__version__ = "0.1.0"
__all__ = ["Check", "Result", "check_site", "robots_blocks", "normalize_url"]

UA = f"Mozilla/5.0 (compatible; ai-ready-check/{__version__}; +https://github.com/prasadrandika/ai-ready-check)"
MAX_BYTES = 2_000_000
HINTS = ("faq", "question", "service", "contact", "about", "area", "location")
AI_BOTS = ("GPTBot", "OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "ClaudeBot", "Google-Extended")
SCHEMA = re.compile(
    r'"@type"\s*:\s*\[?\s*"(LocalBusiness|Plumber|Electrician|HVACBusiness|RoofingContractor|HomeAndConstructionBusiness|'
    r'GeneralContractor|Dentist|DentalClinic|MedicalBusiness|Attorney|LegalService|ProfessionalService|AutoRepair|'
    r'Restaurant|Store)"', re.I)


@dataclass
class Check:
    key: str
    label: str
    passed: bool
    detail: str
    fix: str = ""


@dataclass
class Result:
    url: str
    checks: list[Check]

    @property
    def passed(self) -> int:
        return sum(c.passed for c in self.checks)

    @property
    def total(self) -> int:
        return len(self.checks)

    def to_dict(self) -> dict:
        return {"url": self.url, "passed": self.passed, "total": self.total, "checks": [asdict(c) for c in self.checks]}


# ------------------------------------------------------------------ fetching (public sites only)
def normalize_url(raw: str) -> str:
    u = (raw or "").strip()
    if not u:
        raise ValueError("empty URL")
    if not re.match(r"^https?://", u, re.I):
        u = "https://" + u
    p = urllib.parse.urlsplit(u)
    if p.scheme.lower() not in ("http", "https") or not p.hostname or "." not in p.hostname:
        raise ValueError(f"not a website address: {raw!r}")
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", p.query, ""))


def _public_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


def fetch(url: str, timeout: float = 15.0) -> str:
    """GET a public page as text; '' on any error. Refuses private/loopback addresses."""
    host = urllib.parse.urlsplit(url).hostname or ""
    if not _public_host(host):
        return ""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (http/https only, checked above)
            if r.status >= 400:
                return ""
            data = r.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                return ""
            enc = (r.headers.get("Content-Encoding") or "").lower()
            if enc == "gzip":
                data = gzip.decompress(data)
            elif enc == "deflate":
                data = zlib.decompress(data)
            charset = r.headers.get_content_charset() or "utf-8"
            return data.decode(charset, errors="replace")
    except (urllib.error.URLError, OSError, ValueError, zlib.error):
        return ""


# ------------------------------------------------------------------ parsing helpers
def text_of(html: str) -> str:
    h = re.sub(r"<(script|style|noscript|svg)[^>]*>[\s\S]*?</\1>", " ", html, flags=re.I)
    h = re.sub(r"<[^>]+>", " ", h)
    h = h.replace("&nbsp;", " ").replace("&#160;", " ").replace("&amp;", "&")
    return re.sub(r"\s+", " ", h).strip()


def _first(pattern: str, html: str) -> str:
    m = re.search(pattern, html, re.I)
    return text_of(m.group(1)) if m else ""


def robots_blocks(robots: str, bot: str) -> bool:
    """True if robots.txt disallows the whole site for this bot (its own group, or '*' when it has none)."""
    groups, cur, agents_done = [], None, False
    for raw in robots.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        k, v = (s.strip() for s in line.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if cur is None or agents_done:
                cur = {"agents": [], "rules": []}
                groups.append(cur)
                agents_done = False
            cur["agents"].append(v.lower())
        elif cur is not None and k in ("allow", "disallow"):
            agents_done = True
            cur["rules"].append((k, v))
    mine = [g for g in groups if bot.lower() in g["agents"]]
    use = mine or [g for g in groups if "*" in g["agents"]]
    for g in use:
        if ("disallow", "/") in g["rules"] and ("allow", "/") not in g["rules"]:
            return True
    return False


def _links(html: str, base: str) -> list[str]:
    host = urllib.parse.urlsplit(base).hostname or ""
    root = host.removeprefix("www.")
    out = []
    for href in re.findall(r'href=["\']([^"\'#]+)["\']', html, re.I):
        u = urllib.parse.urljoin(base, href)
        p = urllib.parse.urlsplit(u)
        if p.scheme not in ("http", "https") or (p.hostname or "").removeprefix("www.") != root:
            continue
        if re.search(r"\.(pdf|jpe?g|png|gif|webp|svg|zip)$", p.path, re.I):
            continue
        if any(k in u.lower() for k in HINTS) and u not in out:
            out.append(u)
    return out


# ------------------------------------------------------------------ the checks
def check_site(url: str, city: str = "", *, fetcher=fetch, max_pages: int = 4) -> Result:
    url = normalize_url(url)
    home = fetcher(url)
    if not home:
        raise ConnectionError(f"could not open {url}")
    pages = [home]
    for link in _links(home, url):
        if len(pages) >= max_pages:
            break
        page = fetcher(link)
        if page:
            pages.append(page)
    html_all = " ".join(pages)
    txt_all = text_of(html_all).lower()
    txt_home = text_of(home).lower()
    title = _first(r"<title[^>]*>([\s\S]*?)</title>", home)
    h1 = _first(r"<h1[^>]*>([\s\S]*?)</h1>", home)
    p = urllib.parse.urlsplit(url)
    robots = fetcher(f"{p.scheme}://{p.netloc}/robots.txt") or ""
    blocked = [b for b in AI_BOTS if robots_blocks(robots, b)]
    town = city.split(",")[0].strip()

    C: list[Check] = []

    def add(key, label, ok, detail, fix):
        C.append(Check(key, label, bool(ok), detail, "" if ok else fix))

    if town:
        top = town.lower() in f"{title} {h1}".lower()
        detail = (f'Found "{town}" at the top of your homepage.' if top else
                  f'"{town}" is on the page, but not in the title or main heading.' if town.lower() in txt_home else
                  f'Didn\'t find "{town}" on your homepage.')
        add("city", "City in the homepage title or main heading", top, detail,
            f'Make the first line say what you do and where, e.g. "Plumber in {town}", in the title and main heading.')
    has_schema = bool(SCHEMA.search(html_all))
    add("schema", "Business details code (LocalBusiness schema)", has_schema,
        "Found business schema." if has_schema else "No LocalBusiness schema on the main pages.",
        "Add LocalBusiness JSON-LD (name, address, phone, hours, service area) to the homepage.")
    faq = bool(re.search(r"\bfaqs?\b|frequently asked|common questions", txt_all))
    add("faq", "FAQ that answers customer questions", faq, "Found an FAQ." if faq else "No FAQ page or section.",
        "Add 6-10 questions customers really ask (price, timing, area, guarantees), answered in 2-3 sentences each.")
    hours = bool(re.search(r"\b(mon|monday|tue|tuesday|open)\b.{0,40}\d|24/7|24 hours|open 7 days", txt_all))
    add("hours", "Opening hours on the site", hours, "Found opening hours." if hours else "No opening hours found.",
        "Show hours (and emergency/weekend availability) on every page, e.g. in the footer.")
    phone = bool(re.search(r"\(?\b\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b|\+\d[\d\s-]{8,}|tel:", html_all))
    add("phone", "Phone number as plain text", phone,
        "Found a phone number." if phone else "No phone number as text (it may be inside an image).",
        "Put the phone number as plain text in the header and footer, matching your Google profile.")
    trust = bool(re.search(r"licen[cs]ed|insured|bonded|certified", txt_all))
    add("trust", "Licence, insurance or certifications mentioned", trust,
        "Found licence/insurance details." if trust else "No licence, insurance or certifications mentioned.",
        "Say clearly that you are licensed and insured (with numbers where your area uses them).")
    reviews = bool(re.search(r"review|testimonial|★|stars?\b|rated", txt_all))
    add("reviews", "Reviews or testimonials on the site", reviews,
        "Found reviews/testimonials." if reviews else "No reviews or testimonials found.",
        "Show a few real customer reviews (first name + town) and link to your Google reviews.")
    meta = bool(re.search(r"<meta[^>]+name=[\"']description[\"'][^>]+content=[\"'][^\"']{50,}", home, re.I))
    add("meta", "Clear page description", meta, "Found a page description." if meta else "No (or very short) meta description.",
        "Add a 1-2 sentence description: what you do, where, and what makes you different.")
    https = url.startswith("https://")
    add("https", "Secure website (https)", https, "Uses https." if https else "Does not use https.",
        "Turn on https (most hosts do it free).")
    add("aibots", "AI assistants allowed to read the site", not blocked,
        "robots.txt doesn't block the main AI crawlers." if not blocked else "robots.txt blocks: " + ", ".join(blocked) + ".",
        "Allow " + ", ".join(blocked) + " in robots.txt, unless you blocked them on purpose.")
    return Result(url, C)
