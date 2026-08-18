#!/usr/bin/env python3
"""
Test endpoint Ajax SGG — Bulletin Officiel Maroc.

Usage:
    python3 scripts/corpus-ingest/test-sgg-ajax.py
    python3 scripts/corpus-ingest/test-sgg-ajax.py --download   # télécharge le dernier BO FR

Documentation: docs/CORPUS_MAROC_INGESTION.md
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import ssl
import sys
import urllib.error
import urllib.request

AJAX_URL = "https://www.sgg.gov.ma/DesktopModules/MVC/TableListBO/BO/AjaxMethod"
BASE_URL = "https://www.sgg.gov.ma"

MODULES = [
    {
        "label": "BO FR (traduction officielle)",
        "page": f"{BASE_URL}/BulletinOfficiel.aspx",
        "module_id": "2873",
        "tab_id": "775",
    },
    {
        "label": "BO AR (édition originale)",
        "page": f"{BASE_URL}/arabe/BulletinOfficiel.aspx",
        "module_id": "3111",
        "tab_id": "847",
    },
    {
        "label": "ECI (conventions internationales)",
        "page": f"{BASE_URL}/BulletinOfficiel.aspx",
        "module_id": "3076",
        "tab_id": "797",
    },
]

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def dotnet_date(raw: str) -> str:
    ms = int(re.search(r"\d+", raw).group())
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.UTC).strftime("%Y-%m-%d")


def fetch_token(page_url: str) -> str:
    req = urllib.request.Request(page_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=45, context=CTX) as resp:
        html = resp.read().decode("utf-8", errors="replace")
    match = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', html)
    if not match:
        raise RuntimeError(f"RequestVerificationToken introuvable sur {page_url}")
    return match.group(1)


def call_ajax(page_url: str, module_id: str, tab_id: str, token: str) -> list[dict]:
    req = urllib.request.Request(
        AJAX_URL,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest",
            "ModuleId": module_id,
            "TabId": tab_id,
            "RequestVerificationToken": token,
            "Referer": page_url,
            "Origin": BASE_URL,
        },
    )
    with urllib.request.urlopen(req, timeout=60, context=CTX) as resp:
        return json.loads(resp.read().decode())


def resolve_pdf_url(bo_url: str) -> str:
    if bo_url.startswith("http"):
        return bo_url
    return f"{BASE_URL}{bo_url}" if bo_url.startswith("/") else f"{BASE_URL}/{bo_url}"


def download_pdf(bo_url: str, dest: str) -> int:
    pdf_url = resolve_pdf_url(bo_url)
    req = urllib.request.Request(pdf_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60, context=CTX) as resp:
        data = resp.read()
    with open(dest, "wb") as f:
        f.write(data)
    return len(data)


def run_tests(download: bool = False) -> int:
    ok = True
    bo_fr_latest: dict | None = None

    print("SGG Ajax — test avec token frais\n")

    for cfg in MODULES:
        print(f"{'=' * 60}")
        print(f"{cfg['label']}")
        print(f"Page: {cfg['page']}")

        try:
            token = fetch_token(cfg["page"])
            print(f"Token: {token[:16]}...{token[-8:]} (len={len(token)})")

            data = call_ajax(cfg["page"], cfg["module_id"], cfg["tab_id"], token)
            recent, oldest = data[0], data[-1]

            print(f"HTTP 200 — {len(data)} entrées")
            print(f"  Plus récent: BO #{recent['BoNum']} | {dotnet_date(recent['BoDate'])}")
            print(f"    {resolve_pdf_url(recent['BoUrl'])}")
            print(f"  Plus ancien: BO #{oldest['BoNum']} | {dotnet_date(oldest['BoDate'])}")
            print(f"    {resolve_pdf_url(oldest['BoUrl'])}")

            if cfg["module_id"] == "2873":
                bo_fr_latest = recent

        except urllib.error.HTTPError as e:
            ok = False
            body = e.read().decode("utf-8", errors="replace")[:200]
            print(f"ERREUR HTTP {e.code}: {body}")
        except Exception as e:
            ok = False
            print(f"ERREUR: {e}")

        print()

    if download and bo_fr_latest:
        dest = "bo_latest_fr.pdf"
        size = download_pdf(bo_fr_latest["BoUrl"], dest)
        print(f"PDF téléchargé: {dest} ({size:,} bytes)")

    print("=" * 60)
    print("RÉSULTAT:", "OK" if ok else "ÉCHEC")
    return 0 if ok else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Test endpoint Ajax SGG Bulletin Officiel")
    parser.add_argument("--download", action="store_true", help="Télécharger le dernier BO FR")
    args = parser.parse_args()
    sys.exit(run_tests(download=args.download))


if __name__ == "__main__":
    main()
