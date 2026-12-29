"""Rules: is this website a study-abroad agency, which of its contacts can be used, and what needs a person to look.
No AI. Free checks: email format and ending, personal mailboxes (never used), placeholder and counting numbers,
phone validity (phonenumbers library, optional), and whether an email domain accepts mail (DNS, optional).
Platforms, government sites and document-writing services go to Review, and agencies that never mention the
search city are marked Outside."""
import functools
import re
import time

from app import config
from app.finder import scrape
from app.finder.scrape import EMAIL_RE

try:
    import phonenumbers
except ImportError:  # optional: without it, phone validity uses the pattern rules only
    phonenumbers = None
try:
    import dns.resolver
except ImportError:  # optional: without it, email domains are not checked for mail servers
    dns = None

TLD_RE = re.compile(r"\.[a-z]{2,6}$")          # a real domain ending, not text stuck on after it
PLACEHOLDER_RUNS = ("1234567890", "0123456789")
# Free-mail brands. As the last part of an address they mean the address is broken, e.g. name@agency.gmail
WEBMAIL_BRANDS = {"gmail", "yahoo", "outlook", "hotmail", "rediffmail", "icloud", "live", "ymail"}


def _has(text, term):
    """Whole-word match, so 'uk' does not match 'ukraine' and 'goa' does not match 'goals'."""
    return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None


def _count(text, terms):
    return sum(_has(text, t) for t in terms)


def decide_agency(text):
    """Returns (code, reason). Codes: accepted, no_placement, own_courses."""
    placement = _count(text, config.PLACEMENT_PHRASES)
    sells = _count(text, config.COURSE_SELLER_PHRASES)
    finance = _count(text, config.FINANCE_PHRASES)
    if finance >= 3 and placement < 5:
        return "not_agency", "finance business (loans, forex, insurance), not study-abroad"
    if placement == 0:
        return "no_placement", "no study-abroad wording (IELTS, visa, travel or other business)"
    if sells >= 2 and placement < 3:
        return "own_courses", "sells its own courses"
    return "accepted", f"{placement} study-abroad phrases on the site"


def has_office(text, city):
    """True when the pages show a PIN code or a landline of this city. Mobile numbers prove nothing."""
    proof = config.CITY_PROOF.get(city)
    if not proof:
        return True
    if isinstance(proof, str):  # a single pattern, for places without PIN codes
        return bool(re.search(proof, text))
    pin, std = proof
    address = rf"(?<!\d)(?:{pin})(?!\d)"
    landline = rf"(?<![\d+])(?:\+91[\s-]*\(?0?{std}\)?[\s-]+|\(?0{std}\)?[\s-]*)\d{{3,4}}[\s-]?\d{{3,4}}(?!\d)"
    return bool(re.search(address, text) or re.search(landline, text))


def check_email(raw, domain):
    """Returns (email or None, reason). Personal mailboxes such as gmail are refused: the agency's own address only."""
    e = raw.strip().lower().strip(".")
    if not EMAIL_RE.fullmatch(e):
        return None, "not a valid email"
    if any(j in e for j in config.JUNK_EMAIL):
        return None, "placeholder or template address"
    local = e.split("@", 1)[0]
    if re.match(r"^\d{3,}[a-z]", local) or local.startswith("email") or local.endswith("emailinfo"):
        return None, "text stuck to the address, not a real mailbox"
    host = e.split("@", 1)[1]
    if host.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")):
        return None, "image file name"
    if not TLD_RE.search(host) or host.rsplit(".", 1)[-1] in WEBMAIL_BRANDS:
        return None, "invalid ending, text probably stuck to the address"
    if host in config.WEBMAIL:
        return None, "personal email (gmail, yahoo and similar), not the agency's own"
    if host == domain or host.endswith("." + domain):
        return e, "same domain as the website"
    brand = domain.split(".")[0]
    if len(brand) >= 3 and host.split(".")[0] == brand:
        return e, "same organisation, different ending"
    return None, "other domain (developer, template or partner)"


@functools.lru_cache(maxsize=4000)
def mail_ok(host):
    """True if the domain receives mail (MX record, or an A record as fallback), False if it does not,
    None if the check could not be made (dnspython missing, or no answer in time)."""
    if dns is None:
        return None
    resolver = dns.resolver.Resolver()
    resolver.lifetime = 3
    try:
        resolver.resolve(host, "MX")
        return True
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
        pass
    except Exception:
        return None
    try:
        resolver.resolve(host, "A")
        return True
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
        return False
    except Exception:
        return None


def _has_counting(digits, length=6):
    """True for a run of 6 digits counting up or down, such as 9876543210: a typed placeholder."""
    up = down = 1
    for a, b in zip(digits, digits[1:]):
        up = up + 1 if int(b) == int(a) + 1 else 1
        down = down + 1 if int(b) == int(a) - 1 else 1
        if max(up, down) >= length:
            return True
    return False


def _indian(national):
    """An Indian number has 10 digits after +91. A leading 0 (trunk prefix) is dropped first."""
    if len(national) == 11 and national[0] == "0":
        national = national[1:]
    return national if len(national) == 10 else None


def check_phone(raw):
    """Returns (phone or None, reason). Reason "phone" for a usable number, "toll-free" for a 1800 number."""
    raw = raw.strip()
    if raw.startswith("+0"):
        return None, "a 0 directly after + is a typing slip"
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("+") or raw.startswith("00"):
        if raw.startswith("00"):
            digits = digits[2:]
        if not 8 <= len(digits) <= 15:
            return None, "not a valid international number"
        if len(digits) <= 10 and not digits.startswith(config.SHORT_COUNTRY_CODES):
            return None, "country code missing"
        if digits.startswith("91"):
            national = _indian(digits[2:])
            if national is None:
                return None, "wrong length for an Indian number"
            digits = "91" + national
        if digits.startswith("9710"):  # "+971 (0)4 ..." -> the 0 is not dialled from abroad
            digits = "971" + digits[4:]
        value = "+" + digits
    elif len(digits) == 9 and digits.startswith("04"):  # Dubai landline written without +971
        value = "+971" + digits[1:]
    elif digits.startswith("91") and len(digits) == 12:
        national = _indian(digits[2:])
        if national is None:
            return None, "wrong length for an Indian number"
        digits = "91" + national
        value = "+" + digits
    elif ((len(digits) == 10 and (digits[0] in "06789" or digits.startswith("1800")))
          or (len(digits) == 11 and (digits[0] == "0" or digits.startswith("1800")))):
        value = digits
    else:
        return None, "not a phone number (wrong length, or looks like other digits)"
    if any(run in digits for run in PLACEHOLDER_RUNS):
        return None, "placeholder number"
    if len(set(digits[-8:])) <= 2:
        return None, "repeated digits (placeholder)"
    if _has_counting(digits[-10:]):
        return None, "counting sequence (placeholder)"
    if digits.startswith("1800"):
        return value, "toll-free"
    if phonenumbers is not None:
        check = value if value.startswith("+") else ("+91" + digits if len(digits) == 10 and digits[0] in "6789" else None)
        if check:
            try:
                if not phonenumbers.is_valid_number(phonenumbers.parse(check, None)):
                    return None, "not a valid number for its country"
            except phonenumbers.NumberParseException:
                return None, "could not be read as a phone number"
    return value, "phone"


def phone_key(phone):
    return re.sub(r"\D", "", phone)[-8:]


def contacts(raw_emails, raw_phones, domain, city=None):
    """Returns (emails, phones, page where the first kept contact was found, flags for a person to check).
    Flags are listed once each, and numbers from another country are marked for checking, not dropped."""
    emails, phones, seen, source, flags = [], [], set(), "", []
    expected = config.COUNTRY_DIAL_CODES.get(city, "+91")
    toll_free = []
    for item in raw_emails:
        raw, url = item[0], (item[2] if len(item) > 2 else "")
        value, why = check_email(raw, domain)
        if value is None:
            if why.startswith("personal"):
                flags.append(f"personal email not used: {raw.strip().lower()}")
            continue
        host = value.split("@", 1)[1]
        if mail_ok(host) is False:
            flags.append(f"{host} takes no email, address not used: {value}")
            continue
        if value not in emails:
            emails.append(value)
            source = source or url
    for item in raw_phones:
        raw, url = item[0], (item[2] if len(item) > 2 else "")
        value, why = check_phone(raw)
        if value is None or phone_key(value) in seen:
            continue
        seen.add(phone_key(value))
        phones.append(value)
        source = source or url
        if why == "toll-free":
            toll_free.append(value)
        elif value.startswith("+") and not value.startswith(expected):
            flags.append(f"non-local number, check the country: {value}")
    if len(toll_free) == 1:
        flags.append(f"toll-free number, not a direct line: {toll_free[0]}")
    elif toll_free:
        flags.append(f"{len(toll_free)} toll-free numbers, not direct lines")
    return emails[:3], phones[:3], source, list(dict.fromkeys(flags))


def _record(domain, **fields):
    rec = {
        "domain": domain, "url": f"https://{domain}", "name": domain, "city": "", "status": "", "reason": "",
        "emails": [], "phones": [], "address": "", "source": "", "flags": [],
        "checked_at": time.strftime("%Y-%m-%d %H:%M"),
    }
    rec.update(fields)
    return rec


def build(domain, pages, city=None, owners=None):
    """Turn the downloaded pages into one record with a status, a reason and any flags for a person to check.
    owners maps each phone (last 8 digits) to the website it was first found on."""
    text = " ".join(f"{p['title']} {' '.join(p['meta'].values())} {p['text']}" for _, p in pages).lower()
    code, reason = decide_agency(text)
    raw_emails, raw_phones = scrape.raw_contacts(pages)
    emails, phones, source, flags = contacts(raw_emails, raw_phones, domain, city)
    contactable = bool(emails or phones)

    name = scrape.agency_name(pages, domain)
    address = scrape.extract_address(pages, city)
    in_city = not city or any(_has(text, n.lower()) for n in [city] + config.NEARBY_AREAS.get(city, []))

    code_of_country = config.COUNTRY_DIAL_CODES.get(city)
    if code_of_country and any(p.startswith(code_of_country) for p in phones):
        in_city = True

    if any(p in domain for p in config.BIG_PLATFORMS):
        status, reason = "Review", "large online platform, not a local agency"
    elif (any(domain == d or domain.endswith("." + d) for d in config.REVIEW_DOMAINS)
          or domain.endswith(".gov") or ".gov." in domain
          or re.search(config.REVIEW_NAME_PATTERN, f"{domain} {name}", re.I)):
        status, reason = "Review", "government, directory, online-university or document-writing site, not an agency"
    elif re.search(config.VISA_NAME_PATTERN, f"{domain} {name}", re.I):
        status, reason = "Review", "visa or immigration firm"
    elif code == "own_courses":
        status = "Sells own courses"
    elif code != "accepted":
        status, reason = "Not an agency", reason
    elif not in_city:
        status, reason = "Outside", f"not in {city}"
    elif city and not has_office(text, city):
        status, reason = "Outside", f"no {city} address or landline"
    elif contactable:
        status = "Found"
    else:
        status, reason = "No contact", "agency, but no usable email or phone"

    if owners:
        for p in phones:
            other = owners.get(phone_key(p))
            if other and other != domain:
                flags.append(f"number also listed for {other}")
                break
    return _record(domain, name=name, city=city or "", status=status, reason=reason,
                   emails=emails, phones=phones, address=address, source=source,
                   flags=list(dict.fromkeys(flags)))


def unreachable(domain):
    return _record(domain, status="Unreachable", reason="site did not respond")