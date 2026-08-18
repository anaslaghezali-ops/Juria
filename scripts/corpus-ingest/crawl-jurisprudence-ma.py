#!/usr/bin/env python3
"""
Crawler jurisprudence.ma — WordPress REST `mbp_decision`.

Usage:
    python3 scripts/corpus-ingest/crawl-jurisprudence-ma.py --probe
    python3 scripts/corpus-ingest/crawl-jurisprudence-ma.py --catalog -o /tmp/jma_ids.jsonl
    python3 scripts/corpus-ingest/crawl-jurisprudence-ma.py --full --limit 50 -o /tmp/jma_sample.jsonl
    python3 scripts/corpus-ingest/crawl-jurisprudence-ma.py --full --delay 0.4 -o /tmp/jma_full.jsonl

API:
    GET https://www.jurisprudence.ma/wp-json/wp/v2/mbp_decision
    X-WP-Total: 24817  |  per_page max: 100  |  last page @100: 249

Docs: docs/CORPUS_MAROC_INGESTION.md §4 option C
"""

from __future__ import annotations

import argparse
import json
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from typing import Any

BASE = "https://www.jurisprudence.ma/wp-json/wp/v2/mbp_decision"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


class _Strip(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._buf: list[str] = []

    def handle_data(self, data: str) -> None:
        self._buf.append(data)

    def text(self) -> str:
        return " ".join("".join(self._buf).split())


def strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    p = _Strip()
    try:
        p.feed(raw)
        p.close()
    except Exception:
        return raw
    return p.text()


def http_get(url: str, timeout: int = 90, retries: int = 4) -> tuple[int, dict[str, str], bytes]:
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; JuriaCorpus/1.0; +https://github.com/anaslaghezali-ops/Juria)",
        "Accept": "application/json",
    }
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
                return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
        except urllib.error.HTTPError as e:
            body = e.read()
            if e.code in (429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(2 ** attempt)
                last_err = e
                continue
            return e.code, {k.lower(): v for k, v in e.headers.items()}, body
        except Exception as e:
            last_err = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"GET failed {url}: {last_err}")


def fetch_page(
    page: int,
    per_page: int,
    fields: str | None,
    order: str = "desc",
) -> tuple[list[dict], int]:
    params: dict[str, Any] = {"page": page, "per_page": per_page, "orderby": "date", "order": order}
    if fields:
        params["_fields"] = fields
    url = BASE + "?" + urllib.parse.urlencode(params)
    status, headers, body = http_get(url)
    if status == 400:
        return [], 0
    if status != 200:
        raise RuntimeError(f"HTTP {status} page={page}: {body[:200]!r}")
    total = int(headers.get("x-wp-total") or "0")
    data = json.loads(body)
    if not isinstance(data, list):
        raise RuntimeError(f"Unexpected payload page={page}")
    return data, total


def normalize(item: dict) -> dict:
    acf = item.get("acf") or {}
    title = item.get("title") or {}
    if isinstance(title, dict):
        title = title.get("rendered") or ""
    date_dec = str(acf.get("date_de_decision") or "")
    iso_dec = ""
    if len(date_dec) == 8 and date_dec.isdigit():
        iso_dec = f"{date_dec[:4]}-{date_dec[4:6]}-{date_dec[6:8]}"
    return {
        "source": "jurisprudence.ma",
        "id": item.get("id"),
        "slug": item.get("slug"),
        "url": item.get("link"),
        "title": strip_html(title),
        "wp_date": (item.get("date") or "")[:10],
        "wp_modified": (item.get("modified") or "")[:19],
        "juridiction": acf.get("juridiction") or "",
        "ville": acf.get("ville") or "",
        "pays": acf.get("pays") or "",
        "type_decision": acf.get("type_de_decision") or "",
        "chambre": acf.get("chambre") or "",
        "numero_decision": acf.get("numero_de_decision") or "",
        "numero_dossier": acf.get("numero_de_dossier") or "",
        "date_decision": iso_dec or date_dec,
        "theme_id": acf.get("themes"),
        "sous_theme_id": acf.get("sous_theme"),
        "resume_fr": strip_html(acf.get("resume_en_francais")),
        "resume_ar": strip_html(acf.get("resume_en_arabe")),
        "texte_ar": strip_html(acf.get("version_arabe_de_la_decision")),
        "texte_fr": strip_html(acf.get("version_francaise_de_la_decisin")),
        "has_fichier": bool(acf.get("fichier_de_la_decision")),
    }


def cmd_probe() -> int:
    status, headers, body = http_get(BASE + "?per_page=1&_fields=id")
    total = int(headers.get("x-wp-total") or "0")
    pages_100 = int(headers.get("x-wp-totalpages") or "0")
    print("jurisprudence.ma REST probe")
    print(f"  HTTP {status}")
    print(f"  X-WP-Total: {total}")
    print(f"  X-WP-TotalPages (per_page=1): {pages_100}")
    print("  per_page max: 100  →  pages @100:", (total + 99) // 100 if total else "?")

    # last page
    last = (total + 99) // 100
    items, _ = fetch_page(last, 100, "id")
    print(f"  last page {last}: {len(items)} items (expected remainder)")

    # sample mix
    recent, _ = fetch_page(1, 20, None, order="desc")
    old, _ = fetch_page(1, 20, None, order="asc")
    sample = [normalize(x) for x in recent + old]
    juris = Counter(s["juridiction"] or "?" for s in sample)
    types = Counter(s["type_decision"] or "?" for s in sample)
    print(f"\n  Sample {len(sample)} (20 newest + 20 last-page):")
    print("  Juridictions:", dict(juris.most_common()))
    print("  Types:", dict(types))
    print(
        "  resume_fr:",
        sum(1 for s in sample if s["resume_fr"]),
        "| texte_ar:",
        sum(1 for s in sample if s["texte_ar"]),
        "| texte_fr:",
        sum(1 for s in sample if s["texte_fr"]),
    )
    if sample:
        s0 = sample[0]
        print(f"\n  Example: [{s0['id']}] {s0['title'][:80]}")
        print(f"    {s0['juridiction']} | {s0['type_decision']} | {s0['date_decision']} | {s0['numero_decision']}")
        print(f"    resume_fr {len(s0['resume_fr'])} chars | texte_ar {len(s0['texte_ar'])} chars")
    return 0


def iter_pages(per_page: int, fields: str | None, delay: float, limit: int | None):
    page = 1
    seen = 0
    total = None
    while True:
        items, tot = fetch_page(page, per_page, fields)
        if total is None:
            total = tot
            print(f"Total announced: {total}", file=sys.stderr)
        if not items:
            break
        for it in items:
            yield it
            seen += 1
            if limit and seen >= limit:
                return
        if page * per_page >= (total or 0):
            break
        page += 1
        if delay:
            time.sleep(delay)


def write_jsonl(records, path: str) -> int:
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
            if n % 50 == 0:
                print(f"  … {n} écrits", file=sys.stderr)
    print(f"Écrit {n} lignes → {path}", file=sys.stderr)
    return n


def main() -> int:
    p = argparse.ArgumentParser(description="Crawler REST jurisprudence.ma")
    p.add_argument("--probe", action="store_true", help="Stats + échantillon, sans fichier")
    p.add_argument("--catalog", action="store_true", help="IDs + titres seulement (léger)")
    p.add_argument("--full", action="store_true", help="Décisions complètes (ACF + textes)")
    p.add_argument("--limit", type=int, default=0, help="Arrêter après N enregistrements")
    p.add_argument("--delay", type=float, default=0.35, help="Pause entre pages (s)")
    p.add_argument("-o", "--out", help="Fichier JSONL de sortie")
    args = p.parse_args()

    if args.probe or not (args.catalog or args.full):
        return cmd_probe()

    if not args.out:
        print("ERREUR: --out requis avec --catalog / --full", file=sys.stderr)
        return 1

    limit = args.limit or None
    if args.catalog:
        fields = "id,date,modified,slug,link,title"
        recs = (
            {
                "id": it["id"],
                "slug": it.get("slug"),
                "url": it.get("link"),
                "date": (it.get("date") or "")[:10],
                "modified": (it.get("modified") or "")[:19],
                "title": strip_html((it.get("title") or {}).get("rendered") if isinstance(it.get("title"), dict) else it.get("title")),
            }
            for it in iter_pages(100, fields, args.delay, limit)
        )
        write_jsonl(recs, args.out)
        return 0

    recs = (normalize(it) for it in iter_pages(10, None, args.delay, limit))
    write_jsonl(recs, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
