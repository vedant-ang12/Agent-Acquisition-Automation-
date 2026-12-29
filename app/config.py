"""Settings for the agency scraper. Change values here; nothing else needs editing."""

DEFAULT_CITY = "Mumbai"
DEFAULT_TARGET = 50
MAX_TARGET = 10000

# Other spellings typed in the city box.
CITY_ALIASES = {"bengaluru": "Bangalore", "banglore": "Bangalore", "banagalore": "Bangalore", "bombay": "Mumbai"}

# Areas searched for each city: the city itself first, then these nearby areas.
NEARBY_AREAS = {
    "Mumbai": ["Thane", "Navi Mumbai", "Andheri", "Borivali", "Bandra", "Dadar", "Vashi", "Kalyan",
               "Powai", "Ghatkopar", "Mulund", "Vile Parle", "Chembur", "Kandivali"],
    "Pune": ["Pimpri", "Hinjewadi", "Kothrud", "Viman Nagar"],
    "Goa": ["Panaji", "Margao", "Madgaon", "Vasco da Gama", "Mapusa", "Calangute", "Candolim", "Anjuna",
            "Baga", "Ponda", "Porvorim", "Bambolim"],
    "Bangalore": ["Bengaluru", "Koramangala", "Indiranagar", "Jayanagar", "JP Nagar", "BTM Layout", "HSR Layout",
                  "Whitefield", "Marathahalli", "Electronic City", "Malleshwaram", "Rajajinagar", "Hebbal",
                  "Yelahanka", "Banashankari"],
    "Delhi": ["New Delhi", "Gurgaon", "Noida", "Dwarka", "Lajpat Nagar", "Karol Bagh", "Connaught Place",
              "Rohini", "Saket", "Janakpuri", "Laxmi Nagar", "Pitampura", "Greater Kailash",
              "Faridabad", "Ghaziabad"],
}

# Extra searches tried first for a city whose general searches return mostly agencies from elsewhere.
CITY_EXTRA_QUERIES = {
    "Goa": [
        "study abroad consultants Panaji Goa office", "study abroad consultants Margao Goa office",
        "overseas education consultants Porvorim Goa", "overseas education consultants Mapusa Goa",
        "study abroad consultants Vasco da Gama Goa", "Goa based study abroad consultancy",
        "student visa and admission consultants Panjim Goa", "study in Malta consultants Panjim Goa",
    ],
}

QUERY_TEMPLATES = [
    "study abroad consultants in {area}", "study abroad consultants {area}",
    "best study abroad consultants {area}", "top study abroad consultants {area}",
    "overseas education consultants {area}", "overseas education consultancy {area}",
    "study abroad agency {area}", "study abroad agency {area} contact",
    "study in Malta consultants {area}", "study in Malta agency {area}",
    "MBA abroad consultants {area}", "study abroad counsellors {area}",
    "foreign university admission consultants {area}", "education consultants abroad {area}",
    "study in UK consultants {area}", "study in Canada consultants {area}",
    "study in Australia consultants {area}", "study in Germany consultants {area}",
    "study in Ireland consultants {area}", "study in Europe consultants {area}",
    "student visa consultants {area}", "university admission consultants {area}",
    "abroad education consultants {area} phone", "study abroad experts {area}",
]

SEARCH_WORKERS = 3          # searches run at the same time
QUERIES_PER_CHUNK = 6       # searches per round; the sites found in a round are read before the next round
MAX_RESULTS_PER_SEARCH = 20
MAX_QUERIES = 400           # upper limit on searches in one run; the run stops earlier once the target is reached
MODIFIERS = ["", "best", "top", "trusted", "affordable", "reviews", "contact number", "address", "office"]
# Words added in front of the templates to reach more websites. Each word gives a new set of searches.
EXTRA_MODIFIERS = ["fees", "visa", "scholarship", "admission", "students", "agency list"]  # used in later cycles
# Search services tried in order if one fails. Names come from the ddgs package.
SEARCH_BACKENDS = ["auto", "bing", "duckduckgo", "brave"]
READ_WORKERS = 4            # agency websites read at the same time
MAX_PAGES = 6               # homepage plus up to 5 related pages per website, contact pages first
PAGE_TIMEOUT = 12
PAGE_WORKERS = 3
# Browser reader: used only when a site's plain HTML shows no email, because its contact details
# are added by JavaScript. Needs Playwright and Chromium (see requirements.txt and start scripts).
RENDER_JS = True
RENDER_TIMEOUT_MS = 20000
RENDER_MAX_PAGES = 3        # homepage plus up to 2 contact-type pages
MAX_BYTES = 1_500_000
USER_AGENT = "Mozilla/5.0 (compatible; AgencyLeadsBot/3.0)"

# Websites from these hosts are never agencies (directories, social media, portals, universities, government).
SKIP_HOSTS = (
    "justdial", "sulekha", "facebook", "instagram", "linkedin", "youtube", "quora", "reddit",
    "shiksha", "collegedunia", "indiamart", "glassdoor", "wikipedia", "twitter", "pinterest",
    "yelp", "tripadvisor", "practo", "yellowpages", "naukri", "indeed", "amazon", "flipkart",
    "medium.com", "blogspot", "wordpress", "udemy", "coursera", "google.", "bing.", "yahoo.",
    "duckduckgo", "yandex", "baidu", "search.", "rediff", "gov.in", "nic.in",
    "directory", "listing",
)

# A site counts as a study-abroad agency when it uses these phrases.
PLACEMENT_PHRASES = [
    "study abroad", "studying abroad", "study overseas", "overseas education",
    "education consultant", "education consultancy", "overseas consultant", "abroad consultant",
    "study consultant", "study consultancy", "study visa", "university admission",
    "university application", "partner universities", "partner university", "offer letter",
    "study in malta", "study in uk", "study in canada", "study in australia", "study in ireland",
    "study in germany", "study in europe", "study in usa", "study in new zealand",
    "abroad education", "overseas study", "foreign university", "universities abroad", "abroad admission",
]

# A site that mostly sells its own courses is not an agency.
COURSE_SELLER_PHRASES = [
    "online course", "video lessons", "lifetime access", "enrol in our course", "enroll in our course",
    "buy now", "course fee", "course price", "buy course", "self-paced", "masterclass", "e-book",
    "ebook", "webinar", "coaching classes", "live classes", "mock test series", "test series",
    "study material", "download our",
]

# Email patterns that are placeholders, templates or developer addresses.
JUNK_EMAIL = (
    "example.", "yourdomain", "your-email", "yourname", "sentry", "wixpress", "domain.com",
    "email.com", "test@", "noreply", "no-reply", "donotreply", "@2x.",
)

# Free email providers. An address on these counts only if it is shown on a contact page.
WEBMAIL = {
    "gmail.com", "yahoo.com", "yahoo.co.in", "outlook.com", "hotmail.com", "rediffmail.com",
    "live.com", "icloud.com", "ymail.com",
}

# Large online platforms, not local agencies. They are listed for review and do not count toward the target.
BIG_PLATFORMS = ["upgrad.com", "leverageedu.com", "shiksha.com", "collegedunia.com", "idp.com",
                 "careers360.com", "embibe.com"]

# Common contact and about page addresses, tried when the homepage does not link to one.
CONTACT_PATHS = ["/contact", "/contact-us", "/contact.html", "/contact-us.html", "/about", "/about-us", "/about.html"]
# Not placement agencies (government sites, document-writing services). Listed for review.
REVIEW_DOMAINS = ["study.mt", "soplor.com", "amityonline.com"]

# The same, spotted by the website's address or agency name (not by page text: real agencies offer SOP help too).
REVIEW_NAME_PATTERN = r"sop ?writ|soplor|essay ?writ|content ?writ|directory|government of|ministry of"

# A number in page text counts only with one of these words just before it (or when written with +91).
PHONE_CONTEXT_PATTERN = r"\b(phone|ph|call|tel|telephone|mobile|mob|whatsapp|helpline|contact)\b"

# Countries whose full number is only 10 digits or fewer, country code included.
SHORT_COUNTRY_CODES = ("65", "852", "45", "47")

# Online platforms, not local agencies.
BIG_PLATFORMS += ["leapscholar.com", "yocket.com", "unischolars.com", "terratern.com"]

# Visa and immigration firms, spotted by website address or agency name. Listed for review.
VISA_NAME_PATTERN = r"visa|immigra|migrat"

# Proof of an office in the city: (PIN code, STD code of its landlines). Other cities only need a mention.
CITY_PROOF = {
    "Bangalore": (r"56[0-2]", "80"),
    "Mumbai": (r"40[01]|410|421", "22"),
    "Delhi": (r"110|122|201|121", "11"),
    "Pune": (r"41[12]", "20"),
    "Goa": (r"403", "832"),
}

# Dubai: areas searched, web search region, and proof of an office (a 04 landline or a UAE address).
NEARBY_AREAS["Dubai"] = ["Deira ", "Bur Dubai", "Al Barsha", "Al Karama", "Dubai Marina", "Business Bay",
                         "Jumeirah Lake Towers", "Al Qusais", "Dubai Knowledge Park", "Sheikh Zayed Road"]
CITY_REGION = {"Dubai": "xa-en"}  # other cities use India's results
CITY_PROOF["Dubai"] = (r"(?<![\d+])(?:\+971[\s-]*(?:\(0\))?[\s-]*4|\(?04\)?)[\s-]*\d{3}[\s-]?\d{4}(?!\d)"
                       r"|dubai[\s,-]+(?:u\.?a\.?e\b|united arab emirates)|p\.?\s?o\.? box[^.]{0,30}dubai")
SKIP_HOSTS += ("edarabia", "dubizzle", "bayut")

# Searches phrased the way students type them. Run for the main city before the wider area searches.
STUDENT_QUERIES = [
    "study abroad without IELTS consultants in {city}",
    "study abroad with scholarship consultants {city}",
    "low cost study abroad consultants {city}",
    "free study abroad counselling {city}",
    "education loan study abroad consultants {city}",
    "MS in USA consultants {city}",
    "MBBS abroad consultants {city}",
    "masters in Germany consultants {city}",
    "study in UK September intake consultants {city}",
    "study in Canada after 12th consultants {city}",
    "study in Australia with PR pathway consultants {city}",
    "bachelors abroad after 12th consultants {city}",
    "study and work abroad consultants {city}",
    "study in Malta with part time work consultants {city}",
    "study in Malta without IELTS agency {city}",
    "study in Dubai and Europe admission consultants {city}",
    "SOP and university application help study abroad {city}",
    "which is the best consultancy for abroad studies in {city}",
]

# Type a country to search it level by level: the country, then each state, then each district city.
# Add places here to search them too.
COUNTRIES = {
    'India': {
        'Maharashtra': ['Mumbai', 'Pune', 'Nagpur', 'Nashik', 'Thane', 'Aurangabad', 'Kolhapur', 'Solapur', 'Amravati', 'Nanded', 'Sangli', 'Satara', 'Jalgaon', 'Ahmednagar'],
        'Gujarat': ['Ahmedabad', 'Surat', 'Vadodara', 'Rajkot', 'Anand', 'Mehsana', 'Gandhinagar', 'Bhavnagar', 'Jamnagar', 'Navsari', 'Bharuch', 'Kheda', 'Valsad'],
        'Punjab': ['Ludhiana', 'Jalandhar', 'Amritsar', 'Patiala', 'Bathinda', 'Mohali', 'Hoshiarpur', 'Moga', 'Sangrur', 'Kapurthala', 'Pathankot', 'Faridkot'],
        'Haryana': ['Gurgaon', 'Faridabad', 'Karnal', 'Ambala', 'Kurukshetra', 'Panipat', 'Hisar', 'Rohtak', 'Sonipat', 'Yamunanagar'],
        'Delhi': ['New Delhi', 'Dwarka', 'Rohini', 'Pitampura', 'Laxmi Nagar', 'South Delhi', 'Janakpuri'],
        'Uttar Pradesh': ['Lucknow', 'Noida', 'Ghaziabad', 'Kanpur', 'Agra', 'Varanasi', 'Prayagraj', 'Meerut', 'Bareilly', 'Gorakhpur', 'Aligarh', 'Moradabad'],
        'Karnataka': ['Bangalore', 'Mysore', 'Mangalore', 'Hubli', 'Belgaum', 'Udupi', 'Davangere', 'Gulbarga', 'Shimoga', 'Tumkur'],
        'Kerala': ['Kochi', 'Trivandrum', 'Kozhikode', 'Thrissur', 'Kottayam', 'Kannur', 'Kollam', 'Palakkad', 'Malappuram', 'Alappuzha', 'Pathanamthitta', 'Idukki', 'Kasaragod'],
        'Tamil Nadu': ['Chennai', 'Coimbatore', 'Madurai', 'Trichy', 'Salem', 'Tirunelveli', 'Erode', 'Vellore', 'Tiruppur', 'Thanjavur'],
        'Telangana': ['Hyderabad', 'Warangal', 'Karimnagar', 'Nizamabad', 'Khammam'],
        'Andhra Pradesh': ['Vijayawada', 'Visakhapatnam', 'Guntur', 'Nellore', 'Tirupati', 'Kurnool', 'Rajahmundry', 'Kakinada'],
        'West Bengal': ['Kolkata', 'Howrah', 'Siliguri', 'Durgapur', 'Asansol'],
        'Rajasthan': ['Jaipur', 'Jodhpur', 'Udaipur', 'Kota', 'Ajmer', 'Bikaner', 'Alwar', 'Sikar'],
        'Madhya Pradesh': ['Indore', 'Bhopal', 'Gwalior', 'Jabalpur', 'Ujjain'],
        'Bihar': ['Patna', 'Gaya', 'Muzaffarpur', 'Bhagalpur', 'Darbhanga'],
        'Jharkhand': ['Ranchi', 'Jamshedpur', 'Dhanbad', 'Bokaro'],
        'Odisha': ['Bhubaneswar', 'Cuttack', 'Rourkela', 'Sambalpur'],
        'Chhattisgarh': ['Raipur', 'Bhilai', 'Bilaspur'],
        'Uttarakhand': ['Dehradun', 'Haridwar', 'Haldwani', 'Roorkee'],
        'Himachal Pradesh': ['Shimla', 'Mandi', 'Kangra', 'Solan'],
        'Assam': ['Guwahati', 'Dibrugarh', 'Silchar', 'Jorhat'],
        'Jammu and Kashmir': ['Srinagar', 'Jammu'],
        'Goa': ['Panaji', 'Margao', 'Mapusa', 'Vasco da Gama'],
        'Chandigarh': ['Chandigarh'],
        'Puducherry': ['Puducherry'],
        'Tripura': ['Agartala'],
        'Meghalaya': ['Shillong'],
        'Manipur': ['Imphal'],
        'Mizoram': ['Aizawl'],
        'Nagaland': ['Dimapur', 'Kohima'],
        'Arunachal Pradesh': ['Itanagar'],
        'Sikkim': ['Gangtok'],
        'Ladakh': ['Leh'],
    },
    'Malta': {
        'Malta': ['Valletta', 'Sliema', "St Julian's", 'Msida', 'Birkirkara', 'Mosta', 'Qormi', 'Gzira'],
        'Gozo': ['Victoria Gozo'],
    },
    'UAE': {
        'Dubai': ['Deira', 'Bur Dubai', 'Business Bay', 'Al Barsha'],
        'Abu Dhabi': ['Al Ain'],
        'Sharjah': ['Al Nahda'],
        'Ajman': [],
        'Ras Al Khaimah': [],
        'Fujairah': [],
        'Umm Al Quwain': [],
    },
}
for _country, _states in COUNTRIES.items():
    NEARBY_AREAS[_country] = [p for s, cities in _states.items() for p in [s] + cities]
COUNTRY_DIAL_CODES = {"India": "+91", "Malta": "+356", "UAE": "+971"}
CITY_ALIASES["united arab emirates"] = "UAE"
CITY_REGION.update({"UAE": "xa-en", "Malta": "wt-wt"})

COUNTRY_TEMPLATES = [
    "best study abroad consultants in {area}", "study abroad consultants in {area}",
    "top overseas education consultancy {area}", "student visa and admission consultants {area}",
    "study abroad without IELTS consultants {area}",
]
MAX_COUNTRY_QUERIES = 12000
SEARCH_RETRY_WAITS = [60, 180, 600]  # seconds to wait when the search service stops answering

# ---- fixes ----
# Finance, lending and insurance businesses are not study-abroad agencies.
FINANCE_PHRASES = ["personal loan", "home loan", "credit card", "credit score", "forex", "remittance",
                   "money transfer", "mortgage", "insurance", "wealth management", "investment",
                   "stock broker", "fintech", "lending", "loan against", "business loan", "loan", "credit"]
# Chains and platforms: listed for review, not counted as local agencies.
REVIEW_DOMAINS += ["y-axis.com"]
BIG_PLATFORMS += ["applyboard.com"]
# Placeholder mailboxes.
JUNK_EMAIL = tuple(JUNK_EMAIL) + ("example@",)
# Office proof: full 6-digit postcode ranges, so Thane and Navi Mumbai do not count as Mumbai.
CITY_PROOF.update({
    "Mumbai": (r"400(?:0\d\d|10[0-4])", "22"),
    "Bangalore": (r"56[0-2]\d{3}", "80"),
    "Delhi": (r"(?:110|122|201|121)\d{3}", "11"),
    "Pune": (r"41[12]\d{3}", "20"),
    "Goa": (r"403\d{3}", "832"),
})
