"""Auto-categorization engine.

Layered, cheap -> smart. For a given merchant name:
  1. Learned mappings   (what the user has labelled before)   -> handled in main.py via DB
  2. Brand database     (known apps/brands)
  3. Keyword rules      (cafe/restaurant -> Food, etc.)
  4. None               (caller asks the user to label)

Fully on-device-friendly: no network or LLM is involved — categorization is
pure local lookup, so transaction text never leaves the server either. The valid
categories must match the app/dashboard list.
"""
import re

CATEGORIES = [
    "Food", "Grocery", "Shopping", "Transport", "Entertainment",
    "Games", "Personal", "Bills", "Health", "Fuel", "Cash", "Transfer", "Other",
]

# NOTE: the phone app carries a Dart port of these tables and of the matching
# rules below (lib/services/merchant_classifier.dart) so it can label offline.
# Keep the two in step when adding brands or keywords.

# --- Layer 2: brand database (normalized brand fragment -> category) ---
# Fragments of 4 characters or fewer only match a WHOLE word (see _matches):
# matched as raw substrings, "vi" (Vodafone Idea) labelled every "Vishal",
# "Vinod" and "... Service" as Bills, and "ola" matched "Kolhapur".
BRAND_DB = {
    # Food delivery / restaurants
    "zomato": "Food", "swiggy": "Food", "eatsure": "Food", "faasos": "Food",
    "behrouz": "Food", "ovenstory": "Food", "dominos": "Food", "pizzahut": "Food",
    "kfc": "Food", "mcdonald": "Food", "mcdelivery": "Food", "mcd": "Food",
    "burgerking": "Food", "subway": "Food", "eatclub": "Food",
    "starbucks": "Food", "chaayos": "Food", "barbeque": "Food", "wow": "Food",
    "haldiram": "Food", "bikanervala": "Food", "theobroma": "Food",
    # Zomato Ltd renamed itself Eternal Ltd in 2025; bank SMS now say this.
    "eternal": "Food",
    # Grocery / quick commerce
    "blinkit": "Grocery", "grofers": "Grocery", "zepto": "Grocery",
    "instamart": "Grocery", "bigbasket": "Grocery", "dmart": "Grocery",
    "dunzo": "Grocery", "jiomart": "Grocery", "licious": "Grocery",
    # Shopping
    "amazon": "Shopping", "flipkart": "Shopping", "myntra": "Shopping",
    "ajio": "Shopping", "nykaa": "Shopping", "meesho": "Shopping",
    "tatacliq": "Shopping", "snapdeal": "Shopping", "decathlon": "Shopping",
    "ikea": "Shopping", "croma": "Shopping", "reliancedigital": "Shopping",
    # Transport / ride
    "uber": "Transport", "ola": "Transport", "olacabs": "Transport",
    "rapido": "Transport", "irctc": "Transport", "redbus": "Transport",
    "makemytrip": "Transport", "goibibo": "Transport", "indigo": "Transport",
    "vistara": "Transport",
    # Fuel
    "hpcl": "Fuel", "iocl": "Fuel", "bharatpetroleum": "Fuel", "bpcl": "Fuel",
    "indianoil": "Fuel", "shell": "Fuel", "petrol": "Fuel", "fuel": "Fuel",
    # Entertainment / streaming
    "netflix": "Entertainment", "spotify": "Entertainment", "hotstar": "Entertainment",
    "disney": "Entertainment", "jiocinema": "Entertainment", "primevideo": "Entertainment",
    "sonyliv": "Entertainment", "zee5": "Entertainment", "bookmyshow": "Entertainment",
    "pvr": "Entertainment", "inox": "Entertainment", "youtube": "Entertainment",
    # Games / app stores
    "googleplay": "Games", "playstore": "Games", "steam": "Games", "steamgames": "Games",
    "epicgames": "Games", "xbox": "Games", "playstation": "Games", "nintendo": "Games",
    "garena": "Games", "freefire": "Games", "pubg": "Games", "bgmi": "Games",
    "roblox": "Games", "supercell": "Games", "riotgames": "Games",
    # Bills / utilities / telecom
    "jio": "Bills", "myjio": "Bills", "airtel": "Bills", "vodafone": "Bills",
    "vi": "Bills", "bsnl": "Bills", "tatapower": "Bills", "adani": "Bills",
    "electricity": "Bills", "mahavitaran": "Bills", "gas": "Bills",
    "broadband": "Bills", "actfibernet": "Bills", "airfiber": "Bills",
    "googlecloud": "Bills",
    # Health
    "pharmeasy": "Health", "1mg": "Health", "netmeds": "Health", "apollo": "Health",
    "practo": "Health", "medplus": "Health", "wellness": "Health", "pharmacy": "Health",
    "cultfit": "Health", "healthkart": "Health",
}

# --- Layer 3: keyword rules (word in the merchant name -> category) ---
# First matching rule wins, so order matters (a "cafe" in a "mart" is Food).
# Same length rule as brands: keywords of 4 characters or fewer match a whole
# word (plus a plural "s") — so "bus" no longer matches "business", "mart" no
# longer matches "Smart Pune", "tea" no longer matches "steam".
KEYWORD_RULES = [
    (("cafe", "kafe", "restaurant", "resto", "hotel", "kitchen", "foods", "food",
      "bakery", "bakers", "cake", "biryani", "pizza", "burger", "dhaba", "bhojan",
      "sweets", "sweet", "juice", "tea", "chai", "coffee", "dairy", "milk",
      "canteen", "mess", "eatery", "diner", "snacks", "chinese", "tiffin",
      "ice cream", "icecream", "dosa", "idli", "caterer", "caterers", "catering",
      "roll", "delight", "delights", "veg", "momos", "pav", "vada", "misal",
      "thali", "bhel", "chaat", "frankie", "shawarma", "kulfi", "falooda",
      "lassi", "paratha"), "Food"),
    (("mart", "supermart", "store", "stores", "grocery", "kirana", "supermarket",
      "provision", "general stores", "bazaar", "bazar", "vegetables",
      "vegetable", "fruits", "trader", "traders", "trading"), "Grocery"),
    (("pharma", "medical", "medicals", "medico", "clinic", "hospital",
      "chemist", "drug", "diagnostic", "pathology", "lab", "dental", "care",
      "health", "fitness", "gym"), "Health"),
    (("petrol", "fuel", "filling", "petroleum", "gas station"), "Fuel"),
    (("travels", "tours", "transport", "cab", "taxi", "auto", "parking",
      "toll", "metro", "railway", "bus"), "Transport"),
    (("game", "games", "gamers", "gaming", "esports", "playstore",
      "play store"), "Games"),
    (("cinema", "movies", "multiplex", "theatre", "entertainment"), "Entertainment"),
    (("salon", "spa", "boutique", "fashion", "garments", "footwear",
      "electronics", "mobile", "mobiles", "hardware", "furniture", "xerox",
      "stationery", "stationers", "printers", "opticals", "jewellers",
      "tailor", "collection"), "Shopping"),
    (("electricity", "power", "water", "recharge", "broadband", "dth",
      "insurance", "telecom"), "Bills"),
]

_SHORT = 4  # fragments/keywords this short must match a whole word


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _matches(fragment: str, words: list[str], norm: str, brand: bool = False) -> bool:
    """Does a brand fragment / keyword occur in this merchant name?

    Multi-word keywords ("ice cream") match with or without the space. Short
    ones must be a whole word (or its plural); longer ones may sit inside a
    word ("onewordstore", "dominospizza")."""
    frag = normalize(fragment)
    if not frag:
        return False
    if " " in fragment.strip() or len(frag) > _SHORT:
        return frag in norm
    # For short BRANDS, the last word of a long name may be a bank truncation
    # ("MASTER PRUTHVIRAJ VI" is "...VIJAY", not Vi the telco). Keywords are
    # exempt: a trailing "CAFE" or "VEG" is how shop names really end.
    candidates = words[:-1] if brand and len(words) >= 3 else words
    return any(w == frag or w == frag + "s" for w in candidates)


def _truncated_keyword(words: list[str]) -> str | None:
    """Banks cut payee names at ~16–20 characters, which often cuts the very word
    that names the business: "Hardcastle Restauran", "SHREE GANPATI TRAD". If
    the LAST word is the start of a known keyword, use that keyword's category."""
    if len(words) < 2 or len(words[-1]) < 4:
        return None
    tail = words[-1]
    for keywords, category in KEYWORD_RULES:
        for kw in keywords:
            k = normalize(kw)
            if len(k) > len(tail) and k.startswith(tail):
                return category
    return None


def match_brand(merchant: str) -> str | None:
    words = _words(merchant)
    norm = "".join(words)
    if not norm:
        return None
    if norm in BRAND_DB:
        return BRAND_DB[norm]
    for fragment, category in BRAND_DB.items():
        if _matches(fragment, words, norm, brand=True):
            return category
    return None


def match_keyword(merchant: str) -> str | None:
    words = _words(merchant)
    norm = "".join(words)
    if not norm:
        return None
    for keywords, category in KEYWORD_RULES:
        for kw in keywords:
            if _matches(kw, words, norm):
                return category
    return _truncated_keyword(words)


async def categorize(merchant: str, raw_sms: str | None = None) -> tuple[str | None, str]:
    """Returns (category, source) from local lookup only — brand DB then keyword
    rules; no network/LLM. Learned mappings are checked in main.py first; an
    unmatched merchant returns (None, "none") so the user is asked to label it.
    Kept async for call-site compatibility. `raw_sms` is currently unused (the
    on-device app already parses); retained for a possible future local heuristic.
    """
    cat = match_brand(merchant)
    if cat:
        return cat, "brand"
    cat = match_keyword(merchant)
    if cat:
        return cat, "keyword"
    return None, "none"
