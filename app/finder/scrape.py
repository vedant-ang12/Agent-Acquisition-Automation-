"""Stage 2: download an agency's public pages and read them. Plain HTML parsing and pattern matching, no AI."""
import ipaddress
import json
import re
import http.client
import socket
import threading
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib import error as urlerr
from urllib import request as urlreq
from urllib.parse import unquote, urljoin, urlparse

from app import config

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
PHONE_RE = re.compile(r"(?<!\d)\+?\d[\d \t\xa0().-]{8,}\d(?!\d)")  # one line only, so address lines do not join
PAGE_HINT = re.compile(r"contact|about|course|program|study|destination|countr|malta|service|office|branch|abroad", re.I)
CONTACT_HINT = re.compile(r"contact|reach|about", re.I)


def normalise(url):
    url = url.strip()
    return url if re.match(r"https?://", url, re.I) else "https://" + url


def domain_of(url):
    host = (urlparse(normalise(url)).hostname or "").lower().removeprefix("www.")
    return host if "." in host and " " not in host else None


def is_public(url):
    """Refuse private, loopback and local-network addresses so the crawler cannot reach your own network."""
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    try:
        infos = socket.getaddrinfo(u.hostname, None)
        return all(ipaddress.ip_address(i[4][0]).is_global for i in infos)
    except (OSError, ValueError):
        return False


def fetch(url):
    if not is_public(url):
        return None
    req = urlreq.Request(url, headers={"User-Agent": config.USER_AGENT, "Accept": "text/html"})
    try:
        with urlreq.urlopen(req, timeout=config.PAGE_TIMEOUT) as r:
            if not is_public(r.geturl()) or "html" not in (r.headers.get("Content-Type") or ""):
                return None
            return r.read(config.MAX_BYTES).decode("utf-8", errors="replace")
    except http.client.IncompleteRead as exc:
        # A transfer cut off part way: keep the part that arrived rather than losing the page.
        return exc.partial.decode("utf-8", errors="replace") or None
    except (urlerr.URLError, OSError, ValueError, http.client.HTTPException):
        return None

def decode_cfemail(hexstr):
    """Cloudflare hides email addresses as hex. The first byte is the key for the rest."""
    try:
        data = bytes.fromhex(hexstr)
        email = bytes(b ^ data[0] for b in data[1:]).decode("utf-8")
    except (ValueError, IndexError):
        return None
    email = email.split("?")[0]
    return email if "@" in email else None


class _PageParser(HTMLParser):
    BLOCK = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "section", "footer", "td", "th", "address"}
    SKIP = {"script", "style", "noscript", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links, self.mailto, self.tel = [], [], [], []
        self.addresses, self.jsonld = [], []
        self.meta, self.title, self.h1_parts = {}, "", []
        self._skip, self._cur = 0, None
        self._in_addr, self._addr_parts = 0, []
        self._in_jsonld, self._jsonld_parts = False, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        hidden = a.get("data-cfemail")
        if not hidden and "/email-protection#" in (a.get("href") or ""):
            hidden = a["href"].split("#", 1)[1]
        if hidden and decode_cfemail(hidden):
            self.mailto.append(decode_cfemail(hidden))
        if tag == "script" and "ld+json" in (a.get("type") or "").lower():
            self._in_jsonld = True
            self._jsonld_parts = []
        if tag in self.SKIP:
            self._skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "address":
            self._in_addr += 1
            if self._in_addr == 1:
                self._addr_parts = []
        if tag in ("title", "h1"):
            self._cur = tag
        if tag == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            if key in ("og:site_name", "og:title", "description") and a.get("content"):
                self.meta.setdefault(key, a["content"].strip())
        if tag == "a":
            self.parts.append(" ")
            href = (a.get("href") or "").strip()
            if "/email-protection" in href:
                pass  # decoded above; not a page to crawl
            elif href.lower().startswith("mailto:"):
                self.mailto.append(unquote(href[7:].split("?")[0]))
            elif href.lower().startswith("tel:"):
                self.tel.append(unquote(href[4:]))
            elif href:
                self.links.append(href)

    def handle_endtag(self, tag):
        if tag == "script" and self._in_jsonld:
            self._in_jsonld = False
            raw = "".join(self._jsonld_parts).strip()
            if raw:
                self.jsonld.append(raw)
            self._jsonld_parts = []
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == "address" and self._in_addr:
            self._in_addr -= 1
            if self._in_addr == 0:
                txt = " ".join("".join(self._addr_parts).split())
                if txt:
                    self.addresses.append(txt)
                self._addr_parts = []
        if tag in ("title", "h1"):
            self._cur = None

    def handle_data(self, data):
        if self._in_jsonld:
            self._jsonld_parts.append(data)
        if self._cur == "title":
            self.title += data
        elif self._cur == "h1":
            self.h1_parts.append(data)
        if not self._skip:
            self.parts.append(data)
            if self._in_addr:
                self._addr_parts.append(data)


def parse(html):
    p = _PageParser()
    p.feed(html)
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.parts))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return {
        "text": text,
        "title": " ".join(p.title.split()),
        "h1": " ".join("".join(p.h1_parts).split()),
        "meta": p.meta,
        "links": p.links,
        "mailto": p.mailto,
        "tel": p.tel,
        "addresses": p.addresses,
        "jsonld": p.jsonld,
    }


def crawl(start):
    """The homepage, then up to MAX_PAGES - 1 related pages on the same website. Returns [(url, parsed)]."""
    html = fetch(start)
    if not html:
        return []
    home = parse(html)
    pages = [(start, home)]
    domain = domain_of(start)
    links = []
    for href in home["links"]:
        url = urljoin(start, href).split("#")[0]
        if (url.startswith(("http://", "https://")) and url not in links and url != start
                and domain_of(url) == domain and PAGE_HINT.search(urlparse(url).path)):
            links.append(url)
    if not any("contact" in u.lower() or "about" in u.lower() for u in links):
        links += [urljoin(start, p) for p in config.CONTACT_PATHS]  # the homepage did not link to one: try the usual addresses
    links = list(dict.fromkeys(links))
    links.sort(key=lambda u: 0 if "contact" in u.lower() else 1 if "about" in u.lower() else 2)  # contact pages first
    links = links[: config.MAX_PAGES - 1]
    if links:
        with ThreadPoolExecutor(max_workers=config.PAGE_WORKERS) as pool:
            for url, body in zip(links, pool.map(fetch, links)):
                if body:
                    pages.append((url, parse(body)))
    return pages


_RENDER_LOCK = threading.Lock()


def render_pages(urls):
    """Open pages in a headless Chromium browser so JavaScript has run, then read them like normal pages.
    Returns [(url, parsed)], or None if the browser is not installed or nothing could be opened."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    out = []
    with _RENDER_LOCK:  # one browser at a time keeps the computer responsive
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                try:
                    page = browser.new_page(user_agent=config.USER_AGENT)
                    for url in urls[: config.RENDER_MAX_PAGES]:
                        try:
                            page.goto(url, timeout=config.RENDER_TIMEOUT_MS, wait_until="domcontentloaded")
                            try:
                                page.wait_for_load_state("networkidle", timeout=5000)
                            except Exception:
                                pass  # pages that keep loading still give us their content
                            out.append((url, parse(page.content())))
                        except Exception:
                            continue
                finally:
                    browser.close()
        except Exception:
            pass  # browser not installed or failed to start: fall back to the plain pages
    return out or None


def text_phones(text):
    """Numbers in page text that have a contact word just before them, or are written with +91."""
    found = []
    for m in PHONE_RE.finditer(text):
        number = m.group(0).strip()
        before = text[max(0, m.start() - 60): m.start()]
        if number.startswith(("+91", "+971", "+356")) or re.search(config.PHONE_CONTEXT_PATTERN, before, re.I):
            found.append(number)
    return found


def raw_contacts(pages):
    """Every email and phone text on the pages, each with a flag for whether it sits on a contact-type page."""
    emails, phones = [], []
    for url, p in pages:
        on_contact = bool(CONTACT_HINT.search(urlparse(url).path))
        for e in EMAIL_RE.findall(p["text"]) + p["mailto"]:
            emails.append((e.strip().lower().rstrip("."), on_contact, url))
        for ph in text_phones(p["text"]) + p["tel"]:
            phones.append((ph.strip(), on_contact, url))
    return emails, phones


_JUNK_NAME = re.compile(r"https?:|www\.|\.(?:com|in|ae|org|net|co)\b|our team|welcome|home page|contact us|"
                       r"^best |^top |consultants? in |in mumbai|in navi mumbai|in new delhi|in pune|in india|\[", re.I)


def _junk_name(name):
    return bool(_JUNK_NAME.search(name)) or len(name) > 50


def agency_name(pages, domain):
    """Site name first, then the page title, then the first heading. Advert-style titles and web addresses
    are skipped. If nothing clean is found, the name is taken from the domain."""
    home = pages[0][1]
    for raw in (home["meta"].get("og:site_name"), home["title"], home["meta"].get("og:title"), home["h1"]):
        if raw:
            name = re.split(r"\s[|\-–—:•»]\s|\|", raw)[0].strip()
            if 2 <= len(name) <= 80 and not _junk_name(name):
                return name
    stem = domain.split(".")[0].replace("-", " ").strip()
    return stem.title() if stem else domain


_ADDR_LABEL = re.compile(
    r"^(?:office\s+address|head\s+office|branch\s+office|registered\s+office|corporate\s+office|address|location|visit\s+us)\s*[:\-–]\s*(.*)$",
    re.I,
)
_ADDR_CUE = re.compile(
    r"\b(?:road|rd|street|st|lane|ln|avenue|ave|floor|flr|tower|plaza|complex|building|bldg|"
    r"suite|sector|block|plot|marg|nagar|colony|park|centre|center|mall|opposite|opp|near|"
    r"p\.?\s*o\.?\s*box|pin(?:\s*code)?|zip)\b",
    re.I,
)
_ADDR_STOP = re.compile(r"^(?:phone|tel|mobile|call|email|e-mail|fax|hours|timing|follow\s+us|copyright)\b", re.I)
_ADDR_NOISE = re.compile(r"(?:copyright|all rights reserved|privacy policy|terms of service|cookie)", re.I)


def _clean_address(s):
    s = " ".join((s or "").split()).strip(" ,;|-–—")
    if not (10 <= len(s) <= 240):
        return ""
    if _ADDR_NOISE.search(s) or not re.search(r"[A-Za-z]", s):
        return ""
    if EMAIL_RE.fullmatch(s) or re.fullmatch(r"[\d\s+().-]+", s):
        return ""
    return s


def _jsonld_addresses(obj):
    out = []
    if isinstance(obj, list):
        for item in obj:
            out.extend(_jsonld_addresses(item))
    elif isinstance(obj, dict):
        if obj.get("@type") == "PostalAddress" or "streetAddress" in obj:
            parts = [obj.get(k) for k in ("streetAddress", "addressLocality", "addressRegion", "postalCode", "addressCountry")]
            joined = ", ".join(str(x).strip() for x in parts if isinstance(x, str) and x.strip())
            if joined:
                out.append(joined)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                out.extend(_jsonld_addresses(v))
    return out


def extract_address(pages, city=None):
    """Best physical/office address found on the crawled pages, or ''."""
    ordered = sorted(pages, key=lambda item: 0 if CONTACT_HINT.search(urlparse(item[0]).path) else 1)
    for _, p in ordered:
        for raw in p.get("jsonld", []):
            try:
                data = json.loads(raw)
            except ValueError:
                continue
            for cand in _jsonld_addresses(data):
                cleaned = _clean_address(cand)
                if cleaned:
                    return cleaned
        for cand in p.get("addresses", []):
            cleaned = _clean_address(cand)
            if cleaned:
                return cleaned
    city_re = re.compile(rf"\b{re.escape(city)}\b", re.I) if city else None
    pin_re = re.compile(r"\b[1-9]\d{2}\s?\d{3}\b")
    for _, p in ordered:
        lines = [ln.strip() for ln in p["text"].splitlines() if ln.strip()]
        for i, ln in enumerate(lines):
            m = _ADDR_LABEL.match(ln)
            if m:
                cand = m.group(1).strip()
                if len(cand) < 10:
                    extra = []
                    for nxt in lines[i + 1: i + 3]:
                        if _ADDR_STOP.match(nxt) or EMAIL_RE.search(nxt):
                            break
                        extra.append(nxt)
                    cand = ", ".join([cand] + extra) if cand else ", ".join(extra)
                cleaned = _clean_address(cand)
                if cleaned:
                    return cleaned
        for ln in lines:
            if _ADDR_CUE.search(ln) and ((city_re and city_re.search(ln)) or pin_re.search(ln)):
                cleaned = _clean_address(ln)
                if cleaned:
                    return cleaned
    return ""