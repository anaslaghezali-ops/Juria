# Corpus ingest — scripts d'acquisition

Scripts pour construire et valider le corpus juridique marocain de Juria.

**Documentation complète :** [`docs/CORPUS_MAROC_INGESTION.md`](../../docs/CORPUS_MAROC_INGESTION.md)

## Scripts

| Script | Description |
|--------|-------------|
| `test-sgg-ajax.py` | Valide l'endpoint Ajax SGG (BO FR/AR/ECI) avec token frais |
| `inspect-mcp-db.py` | Stats + recherche FTS sur la base `@ansvar/moroccan-law-mcp` |
| `crawl-jurisprudence-ma.py` | Probe / catalogue IDs / scrape full REST `mbp_decision` |

## Usage rapide

```bash
# Test endpoint Ajax (sans téléchargement)
python3 scripts/corpus-ingest/test-sgg-ajax.py

# Test + téléchargement du dernier BO FR
python3 scripts/corpus-ingest/test-sgg-ajax.py --download

# Base articles structurés (61k articles)
npm install @ansvar/moroccan-law-mcp
python3 scripts/corpus-ingest/inspect-mcp-db.py
python3 scripts/corpus-ingest/inspect-mcp-db.py --search "contrat"

# jurisprudence.ma
python3 scripts/corpus-ingest/crawl-jurisprudence-ma.py --probe
python3 scripts/corpus-ingest/crawl-jurisprudence-ma.py --full --limit 50 -o /tmp/jma_sample.jsonl
```

## Prochaines étapes (à implémenter)

- `crawl-adala.py` — parcours arbre `/fr/resources/*` + download PDF
- `crawl-sgg-bo.py` — catalogue complet BO via Ajax + download batch
- `import-cassation-hf.py` — import dataset HuggingFace en Supabase
- `crawl-jurisprudence-ma.py` — **fait** (REST WordPress)
- `crawl-sectoriels.py` — AMMC, BAM, OC

Voir la checklist dans `docs/CORPUS_MAROC_INGESTION.md`.
