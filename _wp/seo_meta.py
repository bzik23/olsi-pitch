# -*- coding: utf-8 -*-
"""Read / set Yoast SEO tags on olsi.co.il through WP REST, then verify on the LIVE page.

  python _wp/seo_meta.py get  https://www.olsi.co.il/software-development/
  python _wp/seo_meta.py set  https://www.olsi.co.il/software-development/ --title "..." --desc "..."
  python _wp/seo_meta.py set  <url> --noindex 1        (1 = noindex, 0 = index)
  python _wp/seo_meta.py set  <url> --focuskw "..." --canonical "https://..." --og-title "..." --og-desc "..."

Works for HE, /en/ and /ru/ pages and posts (resolved by the exact URL, because the
three languages share the same slug). Credentials: see olsi_auth.py / CLAUDE.md.
Run with PYTHONUTF8=1 on Windows so Hebrew prints.
"""
import argparse, base64, html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from olsi_auth import USER, APPPW

SITE = "https://www.olsi.co.il"
UA = {"User-Agent": "Mozilla/5.0 (olsi-seo-meta)"}
AUTH = "Basic " + base64.b64encode(("%s:%s" % (USER, APPPW)).encode()).decode()
FIELDS = {
    "title": "_yoast_wpseo_title",
    "desc": "_yoast_wpseo_metadesc",
    "focuskw": "_yoast_wpseo_focuskw",
    "noindex": "_yoast_wpseo_meta-robots-noindex",
    "canonical": "_yoast_wpseo_canonical",
    "og_title": "_yoast_wpseo_opengraph-title",
    "og_desc": "_yoast_wpseo_opengraph-description",
}


def req(method, path, data=None, auth=True):
    url = path if path.startswith("http") else SITE + path
    body = json.dumps(data).encode("utf-8") if data is not None else None
    r = urllib.request.Request(url, data=body, method=method, headers=dict(UA))
    if auth:
        r.add_header("Authorization", AUTH)
    if body:
        r.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit("HTTP %s on %s: %s" % (e.code, url, e.read().decode("utf-8", "replace")[:400]))


def norm(u):
    return urllib.parse.unquote(u).rstrip("/").lower()


def resolve(url):
    path = urllib.parse.urlparse(url).path.strip("/")
    slug = path.split("/")[-1] if path else ""
    if not slug or slug in ("en", "ru"):  # front pages
        front = {"": "home", "en": "en", "ru": "ru"}[slug]
        cands = [("pages", p) for p in req("GET", "/wp-json/wp/v2/pages?slug=%s&context=edit&_fields=id,link,meta" % front)]
    else:
        cands = []
        for t in ("pages", "posts"):
            cands += [(t, p) for p in req("GET", "/wp-json/wp/v2/%s?slug=%s&context=edit&status=publish,draft,private&_fields=id,link,meta"
                                          % (t, urllib.parse.quote(slug)))]
    for t, p in cands:
        if norm(p["link"]) == norm(url):
            return t, p
    raise SystemExit("No page/post found for %s (candidates: %s)" % (url, [p["link"] for _, p in cands]))


def live(url):
    """Anonymous fetch, NO cache-busting query - exactly what Google / a visitor gets."""
    h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8", "replace")
    def grab(rx):
        m = re.search(rx, h, re.S)
        return html.unescape(m.group(1)).strip() if m else None
    return {
        "title": grab(r"<title>(.*?)</title>"),
        "desc": grab(r'<meta name="description" content="([^"]*)"'),
        "robots": grab(r"<meta name=['\"]robots['\"] content=['\"]([^'\"]*)['\"]"),
        "og_title": grab(r'<meta property="og:title" content="([^"]*)"'),
    }


def show(t, p, url):
    m = p.get("meta", {})
    print("%s id=%s  %s" % (t[:-1], p["id"], p["link"]))
    print("  Yoast:")
    for k, key in FIELDS.items():
        print("    %-10s %s" % (k, m.get(key, "(not exposed - is snippet 211 active?)")))
    print("  LIVE (anonymous, no cache bypass):")
    for k, v in live(url).items():
        print("    %-10s %s" % (k, v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["get", "set"])
    ap.add_argument("url")
    ap.add_argument("--title"); ap.add_argument("--desc"); ap.add_argument("--focuskw")
    ap.add_argument("--noindex", choices=["0", "1"]); ap.add_argument("--canonical")
    ap.add_argument("--og-title", dest="og_title"); ap.add_argument("--og-desc", dest="og_desc")
    a = ap.parse_args()
    t, p = resolve(a.url)
    if a.cmd == "get":
        return show(t, p, a.url)
    meta = {FIELDS[k]: getattr(a, k) for k in FIELDS if getattr(a, k) is not None}
    if not meta:
        raise SystemExit("Nothing to set.")
    if "–" in json.dumps(meta, ensure_ascii=False) or "—" in json.dumps(meta, ensure_ascii=False):
        raise SystemExit("Long dash found - use a plain hyphen (-). (house rule)")
    print("Before:"); show(t, p, a.url)
    req("POST", "/wp-json/wp/v2/%s/%s" % (t, p["id"]), {"meta": meta})
    time.sleep(4)
    _, p2 = resolve(a.url)
    print("\nAfter:"); show(t, p2, a.url)
    lv = live(a.url)
    bad = []
    if a.title and lv["title"] != a.title:
        bad.append("title")
    if a.desc and lv["desc"] != a.desc:
        bad.append("desc")
    if bad:
        print("\n!! LIVE does not match yet for: %s. Wait 1-2 min and run `get` again (SeoEdge cache)." % ", ".join(bad))
        sys.exit(2)
    print("\nOK - live page matches.")


if __name__ == "__main__":
    main()
