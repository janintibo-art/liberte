"""La recherche sur Internet, quand Tibo l'a ouverte à Liberté et dit oui : des titres, des adresses et des extraits.

Aucune page n'est lue ici : lire une page est le travail de liberte_internet.py, avec ses propres précautions.
Moteurs, dans l'ordre (sans clé par défaut) :
  1. Brave Search (si une clé gratuite est notée dans les réglages : le plus fiable)
  2. SearXNG (si l'adresse d'une instance est notée)
  3. DuckDuckGo (page HTML, sans clé)
  4. Wikipédia (secours : toujours disponible)
"""

import html as html_mod
import re
from typing import Dict, List, Tuple
from urllib.parse import parse_qs, unquote, urlparse

import requests

from src.backend import settings

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/126.0 Safari/537.36")
DDG_HTML_URL = "https://html.duckduckgo.com/html/"
DDG_LITE_URL = "https://lite.duckduckgo.com/lite/"
WIKI_API = "https://{lang}.wikipedia.org/w/api.php"
BRAVE_URL = "https://api.search.brave.com/res/v1/web/search"
TIMEOUT = 12


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    return re.sub(r"\s+", " ", html_mod.unescape(text)).strip()


# ------------------------------------------------------------------ moteurs
def _ddg_url(href: str) -> str:
    href = html_mod.unescape(href)
    if href.startswith("//"):
        href = "https:" + href
    q = parse_qs(urlparse(href).query)
    if "uddg" in q:
        return unquote(q["uddg"][0])
    return href


def parse_ddg_html(page: str) -> List[Dict]:
    results = []
    links = re.findall(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, re.S)
    if not links:
        links = re.findall(r'<a[^>]+href="([^"]+)"[^>]+class="result__a"[^>]*>(.*?)</a>', page, re.S)
    snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</(?:a|div|td)>', page, re.S)
    for i, (href, title) in enumerate(links):
        url = _ddg_url(href)
        if not url.startswith("http") or "duckduckgo.com/y.js" in url:
            continue
        results.append({"title": _clean(title), "url": url,
                        "snippet": _clean(snippets[i]) if i < len(snippets) else ""})
    return results


def parse_ddg_lite(page: str) -> List[Dict]:
    results = []
    links = re.findall(r"<a[^>]+href=\"([^\"]+)\"[^>]+class=['\"]result-link['\"][^>]*>(.*?)</a>", page, re.S)
    snippets = re.findall(r"class=['\"]result-snippet['\"][^>]*>(.*?)</td>", page, re.S)
    for i, (href, title) in enumerate(links):
        url = _ddg_url(href)
        if url.startswith("http") and "duckduckgo.com/y.js" not in url:
            results.append({"title": _clean(title), "url": url,
                            "snippet": _clean(snippets[i]) if i < len(snippets) else ""})
    return results


def search_ddg(query: str, n: int) -> List[Dict]:
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.6"}
    for url, parser in ((DDG_HTML_URL, parse_ddg_html), (DDG_LITE_URL, parse_ddg_lite)):
        try:
            r = requests.post(url, data={"q": query, "kl": "fr-fr"}, headers=headers, timeout=TIMEOUT)
            if r.status_code == 200:
                res = parser(r.text)
                if res:
                    return res[:n]
        except Exception:
            continue
    return []


def search_wikipedia(query: str, n: int, lang: str = "fr") -> List[Dict]:
    try:
        r = requests.get(WIKI_API.format(lang=lang), params={
            "action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": n,
            "utf8": 1}, headers={"User-Agent": "Liberte/1.0"}, timeout=TIMEOUT)
        items = r.json().get("query", {}).get("search", [])
    except Exception:
        return []
    base = WIKI_API.format(lang=lang).replace("/w/api.php", "/wiki/")
    return [{"title": it.get("title", ""), "url": base + it.get("title", "").replace(" ", "_"),
             "snippet": _clean(it.get("snippet", ""))} for it in items]


def search_searxng(query: str, n: int, base: str) -> List[Dict]:
    try:
        r = requests.get(base.rstrip("/") + "/search", params={"q": query, "format": "json", "language": "fr"},
                         headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        items = r.json().get("results", [])
    except Exception:
        return []
    return [{"title": it.get("title", ""), "url": it.get("url", ""), "snippet": _clean(it.get("content", ""))}
            for it in items if it.get("url")][:n]


def search_brave(query: str, n: int, key: str) -> List[Dict]:
    try:
        r = requests.get(BRAVE_URL, params={"q": query, "count": n, "search_lang": "fr"},
                         headers={"X-Subscription-Token": key, "Accept": "application/json"}, timeout=TIMEOUT)
        items = (r.json().get("web") or {}).get("results", [])
    except Exception:
        return []
    return [{"title": _clean(it.get("title", "")), "url": it.get("url", ""),
             "snippet": _clean(it.get("description", ""))} for it in items if it.get("url")][:n]


def search(query: str, n: int = 5) -> Tuple[List[Dict], str]:
    """(résultats, nom du moteur utilisé)"""
    query = (query or "").strip()[:300]
    if settings.get("offline_mode"):
        return [], "Hors ligne"
    if not query:
        return [], ""
    brave = (settings.get("brave_key") or "").strip()
    if brave:
        res = search_brave(query, n, brave)
        if res:
            return res, "Brave"
    searx = (settings.get("searxng_url") or "").strip()
    if searx:
        res = search_searxng(query, n, searx)
        if res:
            return res, "SearXNG"
    res = search_ddg(query, n)
    if res:
        return res, "DuckDuckGo"
    res = search_wikipedia(query, n) or search_wikipedia(query, n, "en")
    return res, "Wikipédia" if res else ""
