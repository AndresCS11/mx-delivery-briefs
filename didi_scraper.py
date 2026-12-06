"""
DiDi market-intelligence collector for DiDi Mexico.

Same design as the Uber collector (uber_scraper.py), but self-contained: it
carries its own copy of the engine (HTTP session, feed and HTML fetchers,
Item schema, de-duplication, history, CSV export, LLM digest), so it runs
without the other scrapers. The DiDi-specific parts:
  * Keywords: DiDi and its products (DiDi Food, DiDi Card, DiDi Préstamos,
    DiDi Cuenta, DiDi Pay, DiDi Moto, DiDi Entrega) and the parent, DiDi Global /
    Didi Chuxing. Stories about people named Didi are filtered out.
  * Competitors flagged in the same story: Uber / Uber Eats, Rappi, Cabify,
    inDrive, and the fintechs DiDi Card competes with (Mercado Pago, Nu, Stori, Klar).
  * Topics: Uber's set, plus fintech (DiDi's financial services are a big part
    of its Mexico business) and china_parent (Beijing regulators, the parent's
    listing and results).
  * Sources: Mexico first, the global business press for the parent (Bloomberg,
    Reuters, SCMP, Caixin), TechCrunch's DiDi feeds. Other Latin American
    markets are in the registry, off by default.
  * A separate SQLite history (didi_intel.db), so "new" is tracked per collector.

Quick start:
    from didi_scraper import collect, export_csv, build_digest
    result = collect(max_age_days=14)
    export_csv(result.items, "didi_intel.csv")
    digest, refs = build_digest(result.new_items)

Command line:
    python didi_scraper.py --days 14 --new --csv didi_intel.csv
"""

from __future__ import annotations

import csv
import hashlib
import html as html_lib
import logging
import re
import sqlite3
import unicodedata
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


log = logging.getLogger("didi_intel")

# Browser-like headers for news sites (uber.com returns 406 without Accept)
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-MX,es;q=0.9,en;q=0.8",
}

DEFAULT_DB = Path(__file__).with_name("didi_intel.db")


# ---------------------------------------------------------------------------
# Keywords & topics
# ---------------------------------------------------------------------------

# \b keeps "Didier" out; the product names ("DiDi Food", "DiDi Card", ...) all start with "DiDi".
KEYWORD_RE = re.compile(r"\b(didi|didichuxing|xiaoju)\b", re.IGNORECASE)

# "Didi" is also a first name and a nickname ("elder sister" in Hindi/Bengali: Mamata
# Banerjee is "Didi" in Indian politics), a rapper (Didi B) and a place name.
# Drop stories about those, not the company.
NOISE_RE = re.compile(
    r"\bdidi[\s-]+(?:b|gregorius|hamann|conn|wong|benami|mahlangu|taylor|lazarus|o'?neil|huberman|romero)\b"
    r"|\b(?:actress|actor|singer|cantante|actriz|futbolista|beisbolista|mp|police|lata|lakhpati)\s+didi\b"
    r"|mamata|banerjee|\btmc\b|\bbjp\b|trinamool|lok sabha|rajya sabha|bengal|delimitation|didgori|maldiv",
    re.IGNORECASE,
)

# Competitors to flag in the same story (mobility, delivery and fintech).
COMPETITOR_RE = re.compile(
    r"\b(uber(?:\s*eats)?|rappi|cabify|indrive|ifood|pedidos\s*ya|bolt"
    r"|mercado\s*(?:libre|pago)|nubank|stori|klar)\b",
    re.IGNORECASE,
)

# Topic -> regex (Spanish + English), matched on accent-stripped lower-case text.
TOPICS = {
    "pricing_promos": r"tarifa|precio|descuento|promocion|cupon|didi club|pon tu precio|suscripcion|comision"
                      r"|pricing|price|fare|discount|promo|fee|subscription",
    "regulation_legal": r"regulaci|regular\b|\bley\b|reforma|imss|plataformas digitales|impuesto|\bsat\b"
                        r"|autorizaci|permiso|sancion|semovi|congreso|senado|legisla|cofece|antimonopolio"
                        r"|sin autorizacion|demanda|juez|tribunal|suprema corte|condusef|cnbv"
                        r"|regulat|\blaw\b|legislat|court|lawsuit|antitrust|\btax|ban\b",
    "drivers_couriers": r"repartidor|conductor|chofer|socio|trabajador|motociclista|driver|courier|gig worker"
                        r"|paro|protesta|huelga|strike",
    "food_delivery": r"didi food|\bfood\b|delivery|entrega|comida|restaurante|pedido|supermercado|grocery",
    "mobility": r"viaje|movilidad|taxi|\bmoto\b|didi moto|\brides?\b|ride-hailing|aeropuerto|airport|robotaxi"
                r"|autonom|self-driving|driverless|vehiculo electrico|\bev\b",
    "fintech": r"didi card|didi prestamos|didi cuenta|didi pay|didi ahorro|paga despues|prestamo|credito"
               r"|tarjeta|banco|bancari|fintech|sofipo|billetera|wallet|lending|loan|credit card|payments?",
    "financials": r"ingreso|ganancia|utilidad|resultados|trimestr|\baccion(es)?\b|revenue|earnings|quarter"
                  r"|profit|loss|guidance|stock|shares|listing|\bipo\b|hong kong|nyse|\badr\b|valuation|gmv",
    "china_parent": r"china|chino|beijing|pekin|didi global|didi chuxing|chuxing|xiaoju|\bcac\b"
                    r"|ciberseguridad|cybersecurity|cheng wei|jean liu|softbank|tencent",
    "expansion_product": r"lanza|nueva funcion|expansion|ciudad|llega a|launch|new feature|expan|partnership"
                         r"|alianza|acuerdo|adquisi|acquisi|deal|inteligencia artificial|\bia\b|\bai\b",
    "competition": r"compet|rival|cuota de mercado|participacion de mercado|market share|frente a\b|\bvs\b",
    "safety_incidents": r"seguridad|asalto|\brobo|asesina|homicidio|secuestr|desaparec|feminicidio|acoso"
                        r"|denuncia|accidente|choque|multa|safety|assault|murder|kill|robbery|kidnap|crash"
                        r"|harass|\bfine[sd]?\b",
}
TOPIC_RES = {k: re.compile(v, re.IGNORECASE) for k, v in TOPICS.items()}


def _strip_accents(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


# ---------------------------------------------------------------------------
# Source registry
# ---------------------------------------------------------------------------

@dataclass
class Source:
    name: str
    kind: str                    # "gnews" | "rss" | "html"
    url: str = ""                # for rss / html
    site: str = ""               # for gnews: restrict to a domain
    query: str = ""          
    lang: str = "es-419"         # gnews language
    country: str = "MX"          # gnews edition
    article_pattern: str = ""    # for html: regex the link path must match
    title_pattern: str = ""      # optional regex the title must match
    require_keyword: bool = True # set False for feeds that are already Uber-only
    enabled: bool = True



DIDI_QUERY = 'DiDi OR "DiDi Food" OR "DiDi Card"'
# In English, a bare "Didi" mostly finds Indian politics and music: name the company.
DIDI_GLOBAL_QUERY = '"DiDi Global" OR "Didi Chuxing" OR "DiDi Food" OR "DiDi ride-hailing" OR "DiDi Mexico"'


def _gn(name, site="", lang="es-419", country="MX", query=DIDI_QUERY, enabled=True):
    return Source(name, "gnews", site=site, lang=lang, country=country, query=query, enabled=enabled)


SOURCES: list[Source] = [
    # --- Broad news: Mexico first, then the global parent --------------------
    _gn("gnews_mx"),
    _gn("gnews_mx_vs_uber", query="DiDi Uber México"),
    _gn("gnews_mx_regulation", query='DiDi ("plataformas digitales" OR repartidores OR conductores) reforma'),
    _gn("gnews_mx_fintech", query='"DiDi Card" OR "DiDi Préstamos" OR "DiDi Cuenta" OR "DiDi Pay"'),
    _gn("gnews_mx_food", query='"DiDi Food"'),
    _gn("gnews_global", lang="en-US", country="US", query=DIDI_GLOBAL_QUERY),
    # --- Mexican business press ---------------------------------------------
    _gn("el_financiero", site="elfinanciero.com.mx"),
    _gn("el_economista", site="eleconomista.com.mx"),
    _gn("expansion", site="expansion.mx"),
    _gn("forbes_mx", site="forbes.com.mx"),
    _gn("el_universal", site="eluniversal.com.mx"),
    _gn("milenio", site="milenio.com"),
    _gn("xataka_mx", site="xataka.com.mx"),
    _gn("bloomberg_linea", site="bloomberglinea.com"),
    # --- Global finance / tech (mostly the parent, DiDi Global) -------------
    _gn("bloomberg", site="bloomberg.com", lang="en-US", country="US", query=DIDI_GLOBAL_QUERY),
    _gn("reuters", site="reuters.com", lang="en-US", country="US", query=DIDI_GLOBAL_QUERY),
    _gn("cnbc", site="cnbc.com", lang="en-US", country="US", query=DIDI_GLOBAL_QUERY),
    _gn("scmp", site="scmp.com", lang="en-US", country="US", query=DIDI_GLOBAL_QUERY),
    _gn("caixin", site="caixinglobal.com", lang="en-US", country="US", query=DIDI_GLOBAL_QUERY),
    _gn("rest_of_world", site="restofworld.org", lang="en-US", country="US", query=DIDI_GLOBAL_QUERY),
    Source("techcrunch", "rss", url="https://techcrunch.com/tag/didi/feed/", require_keyword=False),
    Source("techcrunch_chuxing", "rss", url="https://techcrunch.com/tag/didi-chuxing/feed/", require_keyword=False),
    # --- Official ------------------------------------------------------------
    # DiDi Mexico's newsroom: off, because its listing shows COVID-era posts with no
    # dates, and the page splits words into letters ("Conduc t ore s").
    Source("didi_newsroom_mx", "html", url="https://web.didiglobal.com/mx/newsroom/",
           article_pattern=r"^/mx/newsroom/[a-z0-9-]+/?$", require_keyword=False, enabled=False),
    # --- Other DiDi markets in Latin America (off by default: Mexico focus) --
    _gn("gnews_br", lang="pt-BR", country="BR", query='DiDi OR "99Food" OR "app 99"', enabled=False),
    _gn("gnews_co", country="CO", enabled=False),
    _gn("gnews_cl", country="CL", enabled=False),
    _gn("gnews_pe", country="PE", enabled=False),
    _gn("gnews_ar", country="AR", enabled=False),
    _gn("gnews_cr", country="CR", enabled=False),
]


def get_source(name):
    return next(s for s in SOURCES if s.name == name)


# ---------------------------------------------------------------------------
# Item schema
# ---------------------------------------------------------------------------


@dataclass
class Item:
    source: str
    title: str
    url: str
    published: str = ""          # ISO 8601, UTC; empty if the source gives no date
    publisher: str = ""
    summary: str = ""
    lang: str = ""
    country: str = ""
    topics: list[str] = field(default_factory=list)
    competitors: list[str] = field(default_factory=list)
    also_in: list[str] = field(default_factory=list)  # other sources carrying the same story
    content: str = ""            # article text, filled by add_article_contents()
    is_new: bool = True          # not seen in a previous run (SQLite history)
    first_seen: str = ""

    @property
    def key(self):
        return _normalise_title(self.title)

    @property
    def id(self):
        return hashlib.sha1(self.key.encode("utf-8")).hexdigest()[:16]

    @property
    def date(self):
        return datetime.fromisoformat(self.published) if self.published else None


def _normalise_title(title):
    text = _strip_accents(title).lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _parse_date(text):
    if not text:
        return None
    try:
        dt = parsedate_to_datetime(text)  # RSS: "Tue, 01 Dec 2026 02:44:00 GMT"
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))  # Atom
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


_MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_MONTH_RX = "|".join(sorted(_MONTHS, key=len, reverse=True))
_TEXT_DATE_RES = [
    re.compile(rf"(?P<d>\d{{1,2}}) de (?P<m>{_MONTH_RX}) de (?P<y>20\d\d)", re.IGNORECASE),  # 13 de enero de 2026
    re.compile(rf"(?P<m>{_MONTH_RX}) (?P<d>\d{{1,2}}), (?P<y>20\d\d)", re.IGNORECASE),       # January 13, 2026
]


def _parse_text_date(text):
    """Find a human-written date ("13 de enero de 2026", "January 13, 2026") in text."""
    for rx in _TEXT_DATE_RES:
        m = rx.search(text or "")
        if m:
            try:
                return datetime(int(m["y"]), _MONTHS[m["m"].lower()], int(m["d"]), tzinfo=timezone.utc)
            except ValueError:
                continue
    return None


def _html_to_text(html):
    return BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


def _make_session():
    session = requests.Session()
    session.headers.update(HEADERS)
    retry = Retry(total=3, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504],
                  allowed_methods=["GET"])
    adapter = HTTPAdapter(max_retries=retry, pool_maxsize=16)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


_session = _make_session()


def _get(url, timeout=20):
    response = _session.get(url, timeout=timeout)
    response.raise_for_status()
    return response


# ---------------------------------------------------------------------------
# Fetchers: each returns a list of Item for one source
# ---------------------------------------------------------------------------


def _gnews_url(src, max_age_days):
    query = f"({src.query}) site:{src.site}" if src.site else src.query
    if max_age_days:
        query += f" when:{max_age_days}d"
    lang = src.lang if src.lang.endswith("-419") else src.lang.split("-")[0]
    return (
        f"https://news.google.com/rss/search?q={quote_plus(query)}"
        f"&hl={src.lang}&gl={src.country}&ceid={src.country}:{lang}"
    )


def _clean_link(link):
    """Unwrap Bing News redirect links to the publisher's URL."""
    if "bing.com" in link and "url=" in link:
        return parse_qs(urlparse(link).query).get("url", [link])[0]
    return link


def _parse_feed(content, src):
    """Parse RSS 2.0 or Atom into Items."""
    root = ET.fromstring(content)
    atom = "{http://www.w3.org/2005/Atom}"
    lang = src.lang if src.kind == "gnews" else ""
    country = src.country if src.kind == "gnews" else ""
    items = []
    for node in root.iter("item"):
        title = (node.findtext("title") or "").strip()
        publisher = (node.findtext("source") or "").strip()
        if publisher:
            title = title.removesuffix(f" - {publisher}")  # Google News appends the outlet
        date = _parse_date(node.findtext("pubDate"))
        summary = "" if src.kind == "gnews" else _html_to_text(node.findtext("description"))
        items.append(Item(
            source=src.name, title=title, url=_clean_link((node.findtext("link") or "").strip()),
            published=date.isoformat() if date else "", publisher=publisher,
            summary=summary[:500], lang=lang, country=country,
        ))
    for node in root.iter(f"{atom}entry"):
        link = node.find(f"{atom}link")
        date = _parse_date(node.findtext(f"{atom}published") or node.findtext(f"{atom}updated"))
        items.append(Item(
            source=src.name, title=(node.findtext(f"{atom}title") or "").strip(),
            url=link.get("href", "") if link is not None else "",
            published=date.isoformat() if date else "",
            summary=_html_to_text(node.findtext(f"{atom}summary"))[:500],
        ))
    return items


def _card_date(link, pattern):
    """
    Date shown next to an article link on a listing page. Walks up from the
    link while the container still holds only this one article, so a date
    from a neighbouring card is never picked up.
    """
    href = link["href"]
    node = link
    for _ in range(6):
        node = node.parent
        if node is None:
            return None
        hrefs = {a["href"] for a in node.find_all("a", href=True)
                 if not pattern or pattern.search(urlparse(urljoin("https://x", a["href"])).path)}
        if len(hrefs - {href}) > 0:
            return None
        found = _parse_text_date(node.get_text(" ", strip=True))
        if found:
            return found
    return None


_PUBLISHED_RES = [
    re.compile(r'"publishedAt"\s*:\s*"([^"]+)"'),
    re.compile(r'<meta[^>]+property="article:published_time"[^>]+content="([^"]+)"'),
    re.compile(r'"datePublished"\s*:\s*"([^"]+)"'),
    re.compile(r'<time[^>]+datetime="([^"]+)"'),
]


_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.DOTALL)  # og:title on uber.com is often just "Uber"


def _article_meta(url):
    """(date, title) read from the article page itself: a fallback for listing pages."""
    try:
        page = html_lib.unescape(_get(url).text)
    except Exception as e:
        log.info("No metadata for %s: %s", url, e)
        return None, ""
    date = None
    for rx in _PUBLISHED_RES:
        m = rx.search(page)
        if m and (date := _parse_date(m.group(1))):
            break
    m = _H1_RE.search(page)
    return date, (_html_to_text(m.group(1)) if m else "")


def _weak_title(title):
    """Listing titles that are a bare word ("Uber") or cut off ("La colaboración que..."). """
    return len(title.split()) < 3 or title.endswith(("...", "…"))


def _fetch_html(src):
    soup = BeautifulSoup(_get(src.url).content, "html.parser")
    domain = urlparse(src.url).netloc
    pattern = re.compile(src.article_pattern) if src.article_pattern else None
    items, by_url = [], {}
    for a in soup.find_all("a", href=True):
        href = urljoin(src.url, a["href"]).split("#")[0]
        if urlparse(href).netloc != domain:
            continue
        if pattern and not pattern.search(urlparse(href).path):
            continue
        title = a.get("title") or a.get_text(" ", strip=True)
        item = by_url.get(href)
        if item is None:
            if not title:  # e.g. an image link; the titled link to the same article comes later
                continue
            item = by_url[href] = Item(source=src.name, title=title, url=href)
            items.append(item)
        if not item.published and (dt := _card_date(a, pattern)):
            item.published = dt.isoformat()

    todo = [i for i in items if not i.published or _weak_title(i.title)]
    if todo:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for item, (date, title) in zip(todo, pool.map(lambda i: _article_meta(i.url), todo)):
                if not item.published and date:
                    item.published = date.isoformat()
                if title and _weak_title(item.title):
                    item.title = title
    return items


def fetch_source(src, max_age_days=None):
    """Fetch one source and return its raw Items (no filtering)."""
    if src.kind == "gnews":
        return _parse_feed(_get(_gnews_url(src, max_age_days)).content, src)
    if src.kind == "rss":
        return _parse_feed(_get(src.url).content, src)
    if src.kind == "html":
        return _fetch_html(src)
    raise ValueError(f"Unknown source kind: {src.kind}")


# ---------------------------------------------------------------------------
# Filtering, tagging, de-duplication
# ---------------------------------------------------------------------------


def _tag(item):
    text = _strip_accents(f"{item.title} {item.summary}").lower()
    item.topics = [topic for topic, rx in TOPIC_RES.items() if rx.search(text)]
    item.competitors = sorted({re.sub(r"\s+", "", m.lower()) for m in COMPETITOR_RE.findall(text)})
    return item


def _keep(item, src, cutoff):
    if not item.title or not item.url:
        return False
    if src.title_pattern and not re.search(src.title_pattern, item.title):
        return False
    if src.require_keyword and not KEYWORD_RE.search(f"{item.title} {urlparse(item.url).path}"):
        return False
    if NOISE_RE.search(item.title):
        return False
    if cutoff and item.date and item.date < cutoff:
        return False
    if cutoff and not item.date and src.kind == "html":
        log.info("Dropping undated %s item: %s", src.name, item.url)
        return False
    return True


def _similar(a, b, threshold=0.8):
    """Token Jaccard similarity: catches the same headline with small edits."""
    ta, tb = set(a.split()), set(b.split())
    if not ta or not tb:
        return False
    return len(ta & tb) / len(ta | tb) >= threshold


def deduplicate(items):
    """
    Drop the same story carried by several sources. The first occurrence wins
    (sources earlier in the registry have priority); the others are recorded in
    `also_in`, which is a rough signal of how widely a story is covered.
    """
    kept, by_key, by_url = [], {}, {}
    for item in items:
        match = by_key.get(item.key) or by_url.get(item.url)
        if match is None:
            match = next((k for k in kept if _similar(k.key, item.key)), None)
        if match is not None:
            if item.source != match.source and item.source not in match.also_in:
                match.also_in.append(item.source)
            continue
        kept.append(item)
        by_key[item.key] = item
        by_url[item.url] = item
    return kept


# ---------------------------------------------------------------------------
# SQLite history
# ---------------------------------------------------------------------------


def _mark_history(items, db_path):
    """Set is_new / first_seen from the history database and record new items."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with sqlite3.connect(db_path) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS items (
                   id TEXT PRIMARY KEY, first_seen TEXT, source TEXT, title TEXT,
                   url TEXT, published TEXT, publisher TEXT, topics TEXT, competitors TEXT)"""
        )
        known = dict(db.execute("SELECT id, first_seen FROM items"))
        for item in items:
            if item.id in known:
                item.is_new, item.first_seen = False, known[item.id]
            else:
                item.is_new, item.first_seen = True, now
                db.execute(
                    "INSERT INTO items VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (item.id, now, item.source, item.title, item.url, item.published,
                     item.publisher, "; ".join(item.topics), "; ".join(item.competitors)),
                )


def load_history(db_path=DEFAULT_DB, days=None):
    """Read past items from the history database (newest first), e.g. for trend charts."""
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        query, args = "SELECT * FROM items", ()
        if days:
            query += " WHERE first_seen >= ?"
            args = ((datetime.now(timezone.utc) - timedelta(days=days)).isoformat(),)
        return [dict(r) for r in db.execute(query + " ORDER BY first_seen DESC", args)]


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


@dataclass
class CollectResult:
    items: list[Item]
    counts: dict[str, int]       # items kept per source, before de-duplication
    errors: dict[str, str]       # source name -> error message

    @property
    def new_items(self):
        return [i for i in self.items if i.is_new]

    def by_topic(self, topic):
        return [i for i in self.items if topic in i.topics]

    def summary(self):
        lines = [f"{len(self.items)} unique items, {len(self.new_items)} new"]
        for name, n in self.counts.items():
            lines.append(f"  {name:22} {n:3}" + (f"  ERROR: {self.errors[name]}" if name in self.errors else ""))
        return "\n".join(lines)


def collect(sources=None, max_age_days=14, workers=6, db_path=DEFAULT_DB, max_per_source=None):
    """
    Fetch every enabled DiDi source in parallel, then filter by keyword and
    date, tag topics and competitors, drop duplicates and mark what is new.
    sources: list of Source (default: SOURCES); max_age_days: drop older items;
    db_path: SQLite history file, None to skip; max_per_source: newest N per source.
    """
    sources = [s for s in (sources or SOURCES) if s.enabled]
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days) if max_age_days else None
    raw, errors = {}, {}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fetch_source, s, max_age_days): s for s in sources}
        for future in as_completed(futures):
            src = futures[future]
            try:
                raw[src.name] = future.result()
            except Exception as e:
                errors[src.name] = f"{type(e).__name__}: {e}"[:200]
                log.warning("%s failed: %s", src.name, errors[src.name])

    newest_first = lambda i: i.date.timestamp() if i.date else 0  # noqa: E731
    counts, ordered = {}, []
    for src in sources:  # registry order decides which source "owns" a duplicate
        kept = [_tag(i) for i in raw.get(src.name, []) if _keep(i, src, cutoff)]
        kept.sort(key=newest_first, reverse=True)
        if max_per_source:
            kept = kept[:max_per_source]
        counts[src.name] = len(kept)
        ordered.extend(kept)

    items = deduplicate(ordered)
    items.sort(key=newest_first, reverse=True)
    if db_path:
        _mark_history(items, db_path)
    return CollectResult(items, counts, errors)


def add_article_contents(items, max_chars=2_000, workers=8):
    """
    Download the text of each article in place. Google News links are redirects
    that need a browser, so those items stay headline-only.
    """
    def fetch(item):
        try:
            soup = BeautifulSoup(_get(item.url).content, "html.parser")
            for tag in soup(["script", "style", "img", "input", "nav", "footer", "header"]):
                tag.decompose()
            body = soup.body or soup
            item.content = body.get_text("\n", strip=True)[:max_chars]
        except Exception as e:
            item.content = ""
            log.info("No content for %s: %s", item.url, e)

    todo = [i for i in items if "news.google.com" not in i.url]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(fetch, todo))
    return items


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------

CSV_FIELDS = ["id", "is_new", "first_seen", "published", "source", "publisher", "title", "url",
              "topics", "competitors", "also_in", "lang", "country", "summary"]


def export_csv(items, path):
    """
    Write items to CSV for Power BI / Excel. UTF-8 with BOM so accents display
    correctly in Excel; list fields are joined with "; ".
    """
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for item in items:
            row = asdict(item)
            row["id"] = item.id
            for key in ("topics", "competitors", "also_in"):
                row[key] = "; ".join(row[key])
            writer.writerow(row)
    return path


def build_digest(items, group_by="topic", with_content=True):
    """
    Markdown digest for an LLM prompt. Every item gets a short id like [S12]
    so the model can cite it; pass the returned refs to link_citations() to
    turn the ids back into links.

    group_by: "topic" (an item appears under its first topic) or "source"
    Returns (markdown, refs) where refs maps "S12" -> Item.
    """
    groups = {}
    for item in items:
        key = item.source if group_by == "source" else (item.topics[0] if item.topics else "other")
        groups.setdefault(key, []).append(item)

    refs, lines = {}, []
    for group, group_items in groups.items():
        lines.append(f"## {group}")
        for item in group_items:
            ref = f"S{len(refs) + 1}"
            refs[ref] = item
            meta = [item.publisher or item.source, item.published[:10] if item.published else ""]
            if item.country:
                meta.append(item.country)
            tags = []
            if item.topics:
                tags.append("topics: " + ", ".join(item.topics))
            if item.competitors:
                tags.append("competitors: " + ", ".join(item.competitors))
            if item.also_in:
                tags.append(f"also in {len(item.also_in)} other sources")
            new = "NEW " if item.is_new else ""
            lines.append(f"- [{ref}] {new}{item.title} ({', '.join(m for m in meta if m)})"
                         + (f" | {' | '.join(tags)}" if tags else ""))
            if with_content and (item.content or item.summary):
                lines.append(f"  {item.content or item.summary}".replace("\n", " ")[:2_000])
        lines.append("")
    return "\n".join(lines), refs


def link_citations(text, refs):
    """
    Replace [S12] ids in LLM output with Markdown links named after the publisher,
    followed by the item's publication date, e.g. ([El Financiero, Dec 3](url)).
    """
    def link(match):
        item = refs.get(match.group(1))
        if not item:
            return match.group(0)
        name = item.publisher or item.source
        when = item.date
        if when:
            name += f", {when:%b} {when.day}"
        return f"([{name}]({item.url}))"

    return re.sub(r"\[(S\d+)\]", link, text)


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Collect DiDi news for DiDi Mexico market intelligence")
    parser.add_argument("--days", type=int, default=14, help="maximum age of items in days")
    parser.add_argument("--new", action="store_true", help="only show items not seen in earlier runs")
    parser.add_argument("--csv", help="write the items to this CSV file")
    parser.add_argument("--no-history", action="store_true", help="don't read or write the SQLite history")
    parser.add_argument("--list-sources", action="store_true", help="list the source registry and exit")
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")

    if args.list_sources:
        for s in SOURCES:
            print(f"{'on ' if s.enabled else 'off'}  {s.kind:5}  {s.name:22} {s.site or s.url or s.query}")
        sys.exit()

    result = collect(max_age_days=args.days, db_path=None if args.no_history else DEFAULT_DB)
    print(result.summary(), "\n")
    items = result.new_items if args.new else result.items
    if args.csv:
        print(f"Wrote {len(items)} items to {export_csv(items, args.csv)}\n")
    print(build_digest(items, with_content=False)[0])
