#!/usr/bin/env python3
"""
Inspecte la base SQLite @ansvar/moroccan-law-mcp (articles structurés).

Prérequis:
    npm install @ansvar/moroccan-law-mcp
    # ou: npx -y @ansvar/moroccan-law-mcp (télécharge database.db)

Usage:
    python3 scripts/corpus-ingest/inspect-mcp-db.py
    python3 scripts/corpus-ingest/inspect-mcp-db.py --search "responsabilité"
    python3 scripts/corpus-ingest/inspect-mcp-db.py --db /path/to/database.db

Documentation: docs/CORPUS_MAROC_INGESTION.md §11
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys

DEFAULT_DB = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "node_modules",
    "@ansvar",
    "moroccan-law-mcp",
    "data",
    "database.db",
)


def find_db(explicit: str | None) -> str:
    if explicit and os.path.isfile(explicit):
        return explicit
    if os.path.isfile(DEFAULT_DB):
        return os.path.normpath(DEFAULT_DB)
    raise FileNotFoundError(
        "database.db introuvable. Exécutez: npm install @ansvar/moroccan-law-mcp"
    )


def print_stats(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    docs = cur.execute("SELECT COUNT(*) FROM legal_documents").fetchone()[0]
    prov = cur.execute("SELECT COUNT(*) FROM legal_provisions").fetchone()[0]
    defs = cur.execute("SELECT COUNT(*) FROM definitions").fetchone()[0]
    xref = cur.execute("SELECT COUNT(*) FROM cross_references").fetchone()[0]

    print(f"Documents:   {docs:,}")
    print(f"Provisions:  {prov:,}")
    print(f"Définitions: {defs:,}")
    print(f"Citations:   {xref:,} (graphe — vide si 0)")

    print("\nTop 10 textes par nombre d'articles:")
    rows = cur.execute("""
        SELECT COALESCE(d.short_name, '?'), COUNT(p.id), substr(d.title, 1, 55)
        FROM legal_documents d
        JOIN legal_provisions p ON p.document_id = d.id
        GROUP BY d.id ORDER BY COUNT(p.id) DESC LIMIT 10
    """).fetchall()
    for short, n, title in rows:
        print(f"  {n:5,} | {short:12} | {title}")


def search(conn: sqlite3.Connection, query: str, limit: int = 5) -> None:
    rows = conn.execute("""
        SELECT d.short_name, p.provision_ref, p.title,
               snippet(provisions_fts, 0, '>>>', '<<<', '...', 50)
        FROM provisions_fts f
        JOIN legal_provisions p ON p.id = f.rowid
        JOIN legal_documents d ON p.document_id = d.id
        WHERE provisions_fts MATCH ?
        LIMIT ?
    """, (query, limit)).fetchall()
    print(f"\nRecherche FTS '{query}' ({len(rows)} résultats):")
    for short, ref, title, snippet in rows:
        print(f"  {short or '?'} | {ref} | {title}")
        print(f"    {snippet[:120]}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspecte moroccan-law-mcp database.db")
    parser.add_argument("--db", help="Chemin vers database.db")
    parser.add_argument("--search", "-s", help="Recherche FTS dans les articles")
    args = parser.parse_args()

    try:
        db_path = find_db(args.db)
    except FileNotFoundError as e:
        print(f"ERREUR: {e}", file=sys.stderr)
        return 1

    size_mb = os.path.getsize(db_path) / 1024 / 1024
    print(f"Base: {db_path} ({size_mb:.1f} Mo)\n")

    conn = sqlite3.connect(db_path)
    print_stats(conn)
    if args.search:
        search(conn, args.search)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
