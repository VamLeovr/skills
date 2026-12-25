#!/usr/bin/env python3
"""Single-source URL normalization, purity, portal-reprint, and 6-tier grading policy.

Shared by harvest_gemini_url.py, prep_audit.py, merge_ledger.py, and validate_report.py.
Python 3.9+ standard library only.
"""

from __future__ import annotations

import re
import urllib.parse

SHORTENER_HOSTS: set[str] = {
    "t.co",
    "bit.ly",
    "goo.gl",
    "tinyurl.com",
    "ow.ly",
    "rb.gy",
    "is.gd",
    "buff.ly",
    "lnkd.in",
    "s.id",
    "dwz.cn",
    "url.cn",
}

OPAQUE_HOSTS: set[str] = {
    "vertexaisearch.cloud.google.com",
    *SHORTENER_HOSTS,
}

# Matches google.com, www.google.com, google.co.uk, google.com.hk, google.de, etc.
GOOGLE_REDIRECT_HOST_RE = re.compile(
    r"^(?:www\.)?google\.(?:com|co\.[a-z]{2}|com\.[a-z]{2}|[a-z]{2,3})$",
    re.IGNORECASE,
)

# Bare pseudo-homepages such as /index.html, /default.aspx, /home.htm
PSEUDO_HOMEPAGE_PATH_RE = re.compile(
    r"^/(?:index|default|home|main)(?:\.(?:html?|htm|php|aspx?|jsp|shtml))?$",
    re.IGNORECASE,
)

# Domain-agnostic structural detectors for site-search and section/pagination listing pages
SEARCH_HOST_PREFIXES: tuple[str, ...] = ("so.", "search.", "find.")
SEARCH_PATH_RE = re.compile(r"(?:^|/)(?:s|search|query)/?$", re.IGNORECASE)
SEARCH_QUERY_KEYS: set[str] = {"q", "qt", "query", "keyword", "keywords", "wd", "k", "s"}
PAGINATED_LISTING_RE = re.compile(
    r"/(?:index|list|page)_\d+\.(?:s?html?|htm|php|aspx?|jsp)$",
    re.IGNORECASE,
)
GENERIC_LISTING_FILE_RE = re.compile(
    r"/(?:index|default|list|tz|more)\.(?:s?html?|htm|php|aspx?|jsp)$",
    re.IGNORECASE,
)
LONG_NUMERIC_ID_RE = re.compile(r"\d{8,}")
FULL_DATE_TOKEN_RE = re.compile(r"(?:19|20)\d{2}[-/._]?(?:0[1-9]|1[0-2])[-/._]?(?:0[1-9]|[12]\d|3[01])")
YEAR_OR_ID_SEG_RE = re.compile(r"(?:19|20)\d{2}|\d{6,}")

# Dot-free canonical suffixes matched via exact equality OR ".<suffix>"
# (.edu / .edu.cn are classified under RESEARCH / 学术与智库 instead of government A-DIRECT)
AUTHORITY_SUFFIXES: tuple[str, ...] = (
    "gov",
    "gov.cn",
    "gov.uk",
    "gov.au",
    "gov.sg",
    "gov.jp",
    "mil",
    "int",
    "europa.eu",
)

ACADEMIC_SUFFIXES: tuple[str, ...] = (
    "edu",
    "edu.cn",
    "ac.uk",
    "ac.cn",
)

AUTHORITY_DOMAINS: set[str] = {
    # US / EU / Global regulators, courts, exchanges & central banks
    "sec.gov",
    "federalregister.gov",
    "congress.gov",
    "govinfo.gov",
    "supremecourt.gov",
    "justice.gov",
    "bis.doc.gov",
    "lda.gov",
    "federalreserve.gov",
    "ecb.europa.eu",
    "bankofengland.co.uk",
    "boj.or.jp",
    "hkma.gov.hk",
    "mas.gov.sg",
    "rba.gov.au",
    "snb.ch",
    "bankofcanada.ca",
    "banque-france.fr",
    "bundesbank.de",
    "eur-lex.europa.eu",
    "europa.eu",
    "hkexnews.hk",
    "hkex.com.hk",
    "wto.org",
    "un.org",
    # PRC ministries, exchanges, grids, judiciary & central bank
    "gov.cn",
    "sse.com.cn",
    "szse.cn",
    "bse.cn",
    "cninfo.com.cn",
    "csrc.gov.cn",
    "pbc.gov.cn",
    "safe.gov.cn",
    "nfra.gov.cn",
    "ndrc.gov.cn",
    "mofcom.gov.cn",
    "miit.gov.cn",
    "stats.gov.cn",
    "mof.gov.cn",
    "mohrss.gov.cn",
    "chinatax.gov.cn",
    "nea.gov.cn",
    "sasac.gov.cn",
    "moj.gov.cn",
    "npc.gov.cn",
    "audit.gov.cn",
    "gxzf.gov.cn",
    "csg.cn",
    "sgcc.com.cn",
    "gzpec.cn",
    "gxpec.com.cn",
    "nbs.gov.cn",
    "court.gov.cn",
}

ACADEMIC_DOMAINS: set[str] = {
    "arxiv.org",
    "nber.org",
    "ssrn.com",
    "nature.com",
    "science.org",
    "ieee.org",
    "acm.org",
    "thelancet.com",
    "nejm.org",
    "cell.com",
    "pnas.org",
    "springer.com",
    "sciencedirect.com",
    "wiley.com",
    "oup.com",
    "cambridge.org",
    "aeaweb.org",
    "jstor.org",
    "brookings.edu",
    "piie.com",
    "rand.org",
    "csis.org",
    "cepr.org",
    "bruegel.org",
    "chathamhouse.org",
    "iiss.org",
    "cfr.org",
    "carnegieendowment.org",
    "nifd.cn",
}

RESEARCH_DOMAINS: set[str] = {
    # Brokerage research & institutional PDF hosts
    "pdf.dfcfw.com",
    "hibor.com.cn",
    "research.cicc.com",
    "cicc.com",
    "citics.com",
    "htsc.com.cn",
    "gf.com.cn",
    "gtja.com",
    "swhysc.com",
    "cmschina.com",
    "csc108.com",
    "guosen.com.cn",
    "orientsec.com.cn",
    "ebscn.com",
    "goldmansachs.com",
    "morganstanley.com",
    "jpmorgan.com",
    "ubs.com",
    "blackrock.com",
    # Intl orgs, top macro/industry think tanks & PE/VC research
    "imf.org",
    "elibrary.imf.org",
    "bis.org",
    "worldbank.org",
    "oecd.org",
    "iea.org",
    "irena.org",
    "bnef.com",
    "scgc.com.cn",
    "cec.org.cn",
    "eppei.com",
    "caict.ac.cn",
    "ccidgroup.com",
    "mckinsey.com",
    "bcg.com",
    "bain.com",
    "rhg.com",
    "merics.org",
    "sequoiacap.com",
    "a16z.com",
    "hillhouseinvestment.com",
    "semianalysis.com",
    "economicprinciples.org",
    *ACADEMIC_DOMAINS,
}

SECONDARY_DOMAINS: set[str] = {
    "reuters.com",
    "bloomberg.com",
    "ft.com",
    "wsj.com",
    "nytimes.com",
    "apnews.com",
    "cbsnews.com",
    "cnn.com",
    "caixin.com",
    "xinhuanet.com",
    "news.cn",
    "people.com.cn",
    "cnenergynews.cn",
    "cpnn.com.cn",
    "bbc.com",
    "bbc.co.uk",
    "economist.com",
    "washingtonpost.com",
    "cnbc.com",
    "nikkei.com",
    "scmp.com",
    "theinformation.com",
    "yicai.com",
    "stcn.com",
    "21jingji.com",
    "cls.cn",
    "thepaper.cn",
}

PORTAL_REPRINT_DOMAINS: set[str] = {
    "sina.com.cn",
    "sina.cn",
    "sina.com",
    "sohu.com",
    "163.com",
    "qq.com",
    "baijiahao.baidu.com",
    "mbd.baidu.com",
    "ifeng.com",
    "toutiao.com",
    "hexun.com",
    "jrj.com.cn",
    "zhihu.com",
    "eastmoney.com",
}

EXCHANGE_DOMAINS: set[str] = {
    "sec.gov",
    "sse.com.cn",
    "szse.cn",
    "bse.cn",
    "cninfo.com.cn",
    "hkexnews.hk",
    "hkex.com.hk",
}

TRACKING_PARAMS: set[str] = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "utm_id",
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "spm",
    "from",
    "isappinstalled",
    "ref",
    "ref_src",
    "ref_url",
    "share_token",
    "vd_source",
}

GRADE_ORDER: tuple[str, ...] = (
    "A-DIRECT",
    "A-RESEARCH",
    "B-SECONDARY",
    "C-NOISY",
    "D-DOMAIN",
    "E-REDIRECT",
)


def host_matches(host: str, domain_set: set[str]) -> bool:
    h = (host or "").strip().lower().rstrip(".")
    if not h:
        return False
    return any(h == d or h.endswith("." + d) for d in domain_set)


def suffix_matches(host: str, suffixes: tuple[str, ...]) -> bool:
    h = (host or "").strip().lower().rstrip(".")
    if not h:
        return False
    for raw_suf in suffixes:
        suf = raw_suf.lstrip(".").lower()
        if h == suf or h.endswith("." + suf):
            return True
    return False


def is_google_redirect(url: str) -> bool:
    href = (url or "").strip()
    if not href.startswith(("http://", "https://")):
        return False
    parts = urllib.parse.urlsplit(href)
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        return False
    return bool(GOOGLE_REDIRECT_HOST_RE.match(host)) and parts.path.rstrip("/") == "/url"


def unwrap_url(raw_href: str) -> str:
    """Unwrap google.<tld>/url?q=... (or ?url=...) redirect wrappers up to 3 hops."""
    href = (raw_href or "").strip()
    for _ in range(3):
        if not href:
            break
        if is_google_redirect(href):
            parts = urllib.parse.urlsplit(href)
            qs = urllib.parse.parse_qs(parts.query)
            candidate = None
            for key in ("q", "url"):
                vals = qs.get(key)
                if vals and vals[0].strip().startswith(("http://", "https://")):
                    candidate = vals[0].strip()
                    break
            if candidate and candidate != href:
                href = candidate
                continue
        break
    return href


def normalize_url(url: str) -> str:
    """Normalize URL for deduplication & provenance matching while preserving meaningful path & query."""
    href = unwrap_url(url)
    if not href.startswith(("http://", "https://")):
        return href
    parts = urllib.parse.urlsplit(href)
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower().rstrip(".")
    port = parts.port
    netloc = host
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{host}:{port}"
    path = parts.path or ""
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    query_pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=False)
    filtered_pairs = [(k, v) for k, v in query_pairs if k.lower() not in TRACKING_PARAMS]
    query = urllib.parse.urlencode(filtered_pairs, doseq=True)
    return urllib.parse.urlunsplit((scheme, netloc, path, query, ""))


def is_opaque_or_shortener(url: str) -> bool:
    href = (url or "").strip()
    if not href.startswith(("http://", "https://")):
        return True
    parts = urllib.parse.urlsplit(href)
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        return True
    if host_matches(host, OPAQUE_HOSTS):
        return True
    if is_google_redirect(href):
        return True
    return False


def is_homepage_or_pseudo_homepage(url: str) -> bool:
    """Detect bare homepages (/, ?from=home, /#top) and pseudo-homepages (/index.html)."""
    href = (url or "").strip()
    if not href.startswith(("http://", "https://")):
        return False
    parts = urllib.parse.urlsplit(href)
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        return False
    query_pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=False)
    meaningful_query = [(k, v) for k, v in query_pairs if k.lower() not in TRACKING_PARAMS]
    if meaningful_query:
        return False
    path = parts.path or ""
    if path in ("", "/"):
        return True
    return bool(PSEUDO_HOMEPAGE_PATH_RE.match(path))


def is_search_or_listing_page(url: str) -> bool:
    """Detect site-search pages and section/pagination listing pages without blocking CMS article IDs."""
    href = (url or "").strip()
    if not href.startswith(("http://", "https://")):
        return False
    parts = urllib.parse.urlsplit(href)
    host = (parts.hostname or "").lower().rstrip(".")
    path = parts.path or ""
    if not host:
        return False

    query_pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=False)
    meaningful_query = [(k, v) for k, v in query_pairs if k.lower() not in TRACKING_PARAMS]
    query_keys = {k.lower() for k, _ in meaningful_query}

    # 1. Site-search pages (e.g., so.ndrc.gov.cn/s?qt=..., example.gov/search?q=...)
    if host.startswith(SEARCH_HOST_PREFIXES) and (SEARCH_PATH_RE.search(path) or bool(query_keys & SEARCH_QUERY_KEYS)):
        return True
    if SEARCH_PATH_RE.search(path) and bool(query_keys & SEARCH_QUERY_KEYS):
        return True

    # 2. Explicit paginated listing files (e.g., /ywdt/hyzx/index_6.html, /list_2.htm)
    if PAGINATED_LISTING_RE.search(path):
        return True

    # 3. Shallow directory index paths (e.g., /xxgk/, /policy/tzgg/) with no date/ID/slug/query
    segs = [s for s in path.split("/") if s]
    if path.endswith("/") and 1 <= len(segs) <= 2 and not meaningful_query:
        last_seg = segs[-1]
        has_date_or_id = any(YEAR_OR_ID_SEG_RE.search(seg) for seg in segs)
        if not has_date_or_id and "-" not in last_seg and len(last_seg) <= 12:
            return True

    # 4. Generic listing filenames (/index.html, /tz.htm, /list.shtml) unless parent carries article ID/full date
    if GENERIC_LISTING_FILE_RE.search(path) and not meaningful_query:
        parent_path = "/".join(segs[:-1])
        if not LONG_NUMERIC_ID_RE.search(parent_path) and not FULL_DATE_TOKEN_RE.search(parent_path):
            return True

    return False


def is_portal_reprint(unwrapped_href: str) -> bool:
    """Return True if URL belongs to a commercial portal reprint domain (excluding institutional report PDFs)."""
    href = (unwrapped_href or "").strip()
    if not href.startswith(("http://", "https://")):
        return False
    parts = urllib.parse.urlsplit(href)
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        return False
    if host == "pdf.dfcfw.com" or host.endswith(".pdf.dfcfw.com"):
        return False
    if host == "data.eastmoney.com" and "/report/" in (parts.path or "").lower():
        return False
    return host_matches(host, PORTAL_REPRINT_DOMAINS)


def grade_url(unwrapped_href: str) -> str:
    """Deterministically grade an unwrapped URL into A-DIRECT..E-REDIRECT."""
    href = (unwrapped_href or "").strip()
    if is_opaque_or_shortener(href):
        return "E-REDIRECT"
    if is_homepage_or_pseudo_homepage(href):
        return "D-DOMAIN"
    if is_search_or_listing_page(href):
        return "C-NOISY"
    parts = urllib.parse.urlsplit(href)
    host = (parts.hostname or "").lower().rstrip(".")
    path = parts.path or ""
    if host == "data.eastmoney.com" and "/report/" in path.lower():
        return "A-RESEARCH"
    if host_matches(host, AUTHORITY_DOMAINS):
        return "A-DIRECT"
    if host_matches(host, RESEARCH_DOMAINS) or suffix_matches(host, ACADEMIC_SUFFIXES):
        return "A-RESEARCH"
    if suffix_matches(host, AUTHORITY_SUFFIXES):
        return "A-DIRECT"
    if host_matches(host, SECONDARY_DOMAINS):
        return "B-SECONDARY"
    return "C-NOISY"


def classify_url(unwrapped_href: str) -> str:
    """Classify an unwrapped URL into DIRECT_WEBPAGE, DOMAIN_ONLY, or OPAQUE_REDIRECT."""
    href = (unwrapped_href or "").strip()
    if is_opaque_or_shortener(href):
        return "OPAQUE_REDIRECT"
    if is_homepage_or_pseudo_homepage(href):
        return "DOMAIN_ONLY"
    return "DIRECT_WEBPAGE"


def infer_category_tag(url: str, grade: str) -> str:
    host = (urllib.parse.urlsplit((url or "").strip()).hostname or "").lower().rstrip(".")
    if host_matches(host, EXCHANGE_DOMAINS):
        return "主体公告"
    if grade == "A-DIRECT":
        return "监管与官报"
    if grade == "A-RESEARCH":
        if host_matches(host, ACADEMIC_DOMAINS) or suffix_matches(host, ACADEMIC_SUFFIXES):
            return "学术与智库"
        return "机构研报"
    if grade == "B-SECONDARY":
        return "权威媒体"
    if is_portal_reprint(url):
        return "行业转引·待核验"
    return "一手与行业披露"
