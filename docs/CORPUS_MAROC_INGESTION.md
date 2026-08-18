# Corpus juridique marocain — Guide d'ingestion

_Document de référence pour construire et maintenir la base juridique Juria._
_Dernière validation : 2026-08-18 (tests exécutés depuis l'environnement Cloud Agent)._

---

## Objectif

Ce guide recense **toutes les sources officielles**, **les méthodes d'acquisition qui fonctionnent** (testées), et **le pipeline cible** pour alimenter Juria. Aucune API publique n'existe : l'acquisition repose sur scraping HTML, endpoints internes, téléchargement PDF direct, et datasets open source.

**Couverture visée :**

| Couche | Contenu |
|--------|---------|
| Législation | Codes, dahirs, décrets, lois organiques |
| Bulletin Officiel | Numéros BO FR + AR depuis 1912 |
| Jurisprudence | Arrêts Cour de cassation |
| Réglementation sectorielle | AMMC, BAM, Office des Changes |

---

## Vue d'ensemble des sources

| Priorité | Source | URL | Volume estimé | Statut test |
|----------|--------|-----|---------------|-------------|
| **P0** | SGG — Ajax BO | `sgg.gov.ma` | 4 891 BO FR + 7 801 BO AR | ✅ Validé |
| **P0** | SGG — Textes consolidés | `sgg.gov.ma/textesconsolides.aspx` | ~65 PDF | ✅ Validé |
| **P0** | Adala (Ministère Justice) | `adala.justice.gov.ma` | Codes + lois (PDF) | ✅ Validé |
| **P0** | HuggingFace Cassation | `OpenDataMoroccanLaw/morocco-cassation-court-decisions` | 29 000+ arrêts | ✅ Validé |
| **P1** | AMMC | `ammc.ma` | Recueil consolidé PDF | ✅ Validé |
| **P1** | Bank Al-Maghrib | `bkam.ma` | Recueil + circulaires | ✅ Validé |
| **P1** | Office des Changes | `oc.gov.ma/fr/reglementations` | Circulaires PDF | ✅ Validé |
| **P2** | Juriscassation CSPJ | `juriscassation.cspj.ma` | Portail live | ⚠️ Bloqué IP (backup HF) |

---

## 1. SGG — Bulletin Officiel (endpoint Ajax)

### Endpoint

```
GET https://www.sgg.gov.ma/DesktopModules/MVC/TableListBO/BO/AjaxMethod
```

### Prérequis

1. Charger la page HTML correspondante pour obtenir un **`__RequestVerificationToken`** frais.
2. Envoyer une requête GET avec les headers DNN obligatoires.

### Headers obligatoires

| Header | Description |
|--------|-------------|
| `ModuleId` | ID du module TableListBO (voir tableau ci-dessous) |
| `TabId` | ID de l'onglet DNN |
| `RequestVerificationToken` | Token extrait du HTML (`input[name="__RequestVerificationToken"]`) |
| `X-Requested-With` | `XMLHttpRequest` |
| `Referer` | URL de la page source |
| `Accept` | `application/json, text/javascript, */*; q=0.01` |

### Modules testés (2026-08-18)

| Module | TabId | Page source | Contenu | Entrées |
|--------|-------|-------------|---------|---------|
| **2873** | 775 | `/BulletinOfficiel.aspx` | BO édition FR (traduction officielle) | **4 891** |
| **3111** | 847 | `/arabe/BulletinOfficiel.aspx` | BO édition AR (originale) | **7 801** |
| **3076** | 797 | `/BulletinOfficiel.aspx` | ECI (conventions internationales) | **21** |

> **Note :** le module **3110** (page AR) ne retourne que 21 entrées ECI. Utiliser **3111** pour le catalogue BO arabe complet.

### Format de réponse

```json
[
  {
    "BoId": 14718,
    "BoNum": "7526",
    "BoDate": "/Date(1784156400000)/",
    "BoUrl": "/BO/FR/2873/2026/BO_7526_Fr.pdf"
  }
]
```

| Champ | Description |
|-------|-------------|
| `BoId` | ID interne SGG |
| `BoNum` | Numéro du bulletin (ex. `7526`, `7522-bis`) |
| `BoDate` | Date .NET `/Date(ms)/` — convertir en ISO |
| `BoUrl` | Chemin relatif ou URL absolue du PDF |

### Patterns URL PDF

```
/BO/FR/{moduleId}/{année}/BO_{num}_Fr.pdf          ← BO récents FR
/BO/AR/{moduleId}/{année}/BO_{num}_Ar.pdf          ← BO récents AR
/BO/bo_fr/1912/bo_{num}_fr.pdf                     ← Archives FR
/BO/bo_ar/1913/BO_{num}_ar.PDF                     ← Archives AR
/BO/FR/{moduleId}/{année}/ECI_{num}_Fr.pdf         ← Conventions internationales
```

Préfixer par `https://www.sgg.gov.ma` si le chemin est relatif.

### Conversion date .NET

```python
import re, datetime

def dotnet_date(s: str) -> str:
    ms = int(re.search(r"\d+", s).group())
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.UTC).strftime("%Y-%m-%d")
```

### Script de test

Voir `scripts/corpus-ingest/test-sgg-ajax.py` — exécuter :

```bash
python3 scripts/corpus-ingest/test-sgg-ajax.py
```

### Résultats du dernier test (2026-08-18)

| Édition | HTTP | Entrées | Plus récent | PDF test |
|---------|------|---------|-------------|----------|
| BO FR | 200 | 4 891 | #7526 — 2026-07-15 | ✅ 1,4 Mo, 57 pages |
| BO AR | 200 | 7 801 | #7534 — 2026-08-12 | ✅ (testé séparément) |
| ECI | 200 | 21 | #21 — 2025-10-06 | — |

### Pièges connus

- Token **expiré** → 500/503. Toujours extraire un token **frais** par session.
- Requêtes sans headers `ModuleId`/`TabId`/`RequestVerificationToken` → échec.
- `urllib` peut parfois subir `Connection reset` — réessayer avec backoff ou `curl`.
- Le listing Ajax renvoie **tout le catalogue en une requête** (~600 Ko JSON pour FR).

---

## 2. SGG — Textes consolidés

### Méthode

Scrape HTML statique + téléchargement PDF direct. **Pas de JavaScript requis.**

### URL

```
https://www.sgg.gov.ma/textesconsolides.aspx
```

### Extraction

```python
import re, urllib.request

html = urllib.request.urlopen("https://www.sgg.gov.ma/textesconsolides.aspx").read().decode()
pdfs = re.findall(r'href=["\']([^"\']*textesconsolides/[^"\']+\.pdf)["\']', html, re.I)
# Exemple : https://www.sgg.gov.ma/Portals/1/textesconsolides/64_14.pdf
```

### Résultat test

- **65 PDF** listés
- Exemple `64_14.pdf` : 600 Ko, 7 pages, texte arabe extractible (PyMuPDF)

---

## 3. Adala — Portail juridique (Ministère de la Justice)

### Méthode

**SSR Next.js** : les pages embarquent un JSON `__NEXT_DATA__` avec métadonnées et chemins PDF.

### URLs utiles

| Usage | URL |
|-------|-----|
| Recherche | `https://adala.justice.gov.ma/fr/search?term={query}&page={n}` |
| Catégorie | `https://adala.justice.gov.ma/fr/resources/{id}` |
| PDF | `https://adala.justice.gov.ma/api/{path}` |

### Extraction métadonnées

```python
import json, re, urllib.request

url = "https://adala.justice.gov.ma/fr/search?term=code&page=1"
html = urllib.request.urlopen(url).read().decode()
data = json.loads(re.search(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
    html, re.S
).group(1))
results = data["props"]["pageProps"]["searchResult"]
# results["total"], results["data"][] → name, path, type, language
```

### Téléchargement PDF

```bash
# wget avec reprise — plus fiable que curl/urllib seuls
wget -c -O "code_commerce.pdf" \
  "https://adala.justice.gov.ma/api/uploads/2024/03/01/Code%20de%20commerce_compressed-1709282723074.pdf"
```

> **Piège :** `urllib`/`curl` sans reprise peuvent échouer avec `IncompleteRead`. Préférer **`wget -c`**.

### IDs de ressources utiles

| ID | Contenu |
|----|---------|
| 415 | Matière civile (COC, procédure civile, etc.) |
| 411 | Lois et législations nationales |
| 338 | Références légales et réglementaires |

Parcourir récursivement `/fr/resources/{id}` pour cartographier l'arbre complet.

### Résultat test

- Recherche `term=code` : **25 codes** (15 par page)
- `Code de commerce` : **1,1 Mo, 262 pages**, texte FR extractible
- Catégorie « Matière civile » : **11 fichiers**

---

## 4. Jurisprudence — Cour de cassation

### Option A — Dataset HuggingFace (recommandé pour démarrer)

```
https://huggingface.co/datasets/OpenDataMoroccanLaw/morocco-cassation-court-decisions
```

Licence **CC BY 4.0** — domaine public (Loi 2-00, art. 8a).

```bash
# Télécharger un shard Parquet
curl -L -o cassation.parquet \
  "https://huggingface.co/api/datasets/OpenDataMoroccanLaw/morocco-cassation-court-decisions/parquet/default/train/0.parquet"
```

**Champs :** `docket_number`, `decision_number`, `date`, `chamber`, `bench`, `text`, `has_preamble`, `source`

**Résultat test :** shard 0 = **29 000 arrêts**, 82 Mo.

### Option B — Portail CSPJ (live)

```
https://juriscassation.cspj.ma
```

Endpoints documentés par [juriscassation-api](https://github.com/slapash/juriscassation-api) :

| Endpoint | Méthode | Usage |
|----------|---------|-------|
| `/Decisions/RechercheDecisionsRes` | POST | Recherche AR (`Sujet=ا` comme wildcard) |
| `/Decisions/GetArret?encryptedId=...` | GET | Téléchargement PDF |

> **Piège :** certains environnements subissent `Connection reset` (filtrage IP). Utiliser HF en backup, ou scraper depuis un serveur au Maroc.

---

## 5. AMMC — Marchés financiers

### Recueil consolidé (PDF direct)

```
https://www.ammc.ma/sites/default/files/pieces-jointes/Recueil_AMMC_VF_%20Septembre%202025..pdf
```

**Résultat test :** 8,5 Mo, PDF interactif avec liens hypertextes entre textes.

### Page recueil

```
https://www.ammc.ma/fr/node/37969
```

---

## 6. Bank Al-Maghrib

### Recueil législatif (PDF direct)

```
https://www.bkam.ma/fr/content/download/814412/8935685/Recueil des textes législatifs et réglementaires de BAM _ VF.pdf
```

**Résultat test :** 13 Mo.

### Circulaires et réglementation

Scraper les liens depuis :

```
https://www.bkam.ma/Reglementation
https://www.bkam.ma/fr/Supervision-bancaire/Recueil-des-textes-legislatifs-et-reglementaires
```

---

## 7. Office des Changes

### Page réglementations

```
https://www.oc.gov.ma/fr/reglementations
```

Scraper les liens PDF :

```
https://www.oc.gov.ma/sites/default/files/reglementation/pdf/{année-mois}/{fichier}.pdf
```

**Résultat test :** `Circulaire 3-2025.pdf` — 710 Ko.

---

## 8. SGG — Moteur de recherche sommaires BO

Pages de recherche dans les sommaires (titres indexés, pas le contenu intégral) :

```
https://www.sgg.gov.ma/Legislation/rechercheSommairesBO.aspx          (FR)
https://www.sgg.gov.ma/arabe/Legislation/rechercheSommairesBO.aspx  (AR)
```

Utile pour retrouver un texte par mot-clé dans les titres de BO publiés.

---

## Pipeline cible Juria

```
┌─────────────┐    ┌──────────────┐    ┌─────────────┐    ┌──────────────┐
│  Crawlers   │───▶│   Storage    │───▶│ Extraction  │───▶│  Supabase    │
│  (Python)   │    │  PDF bruts   │    │ PDF/OCR/AR  │    │  + embeddings│
└─────────────┘    └──────────────┘    └─────────────┘    └──────────────┘
```

### Tables SQL suggérées

```sql
-- Textes légaux
legal_texts (id, source, title, type, language)
legal_versions (text_id, valid_from, valid_to, content, bo_number, bo_date, pdf_url, content_hash)
legal_citations (from_version_id, to_version_id, citation_type)

-- Jurisprudence
court_decisions (id, docket_number, decision_number, date, chamber, text, source)

-- Métadonnées ingestion
corpus_ingest_runs (id, source, started_at, items_total, items_ok, items_failed)
corpus_ingest_log (run_id, item_ref, status, error, fetched_at)
```

### Edge Functions existantes à réutiliser

- `embed-articles` — génération embeddings OpenAI
- `vector-search` — recherche sémantique

### Ordre d'implémentation recommandé

| Phase | Actions | Couverture |
|-------|---------|------------|
| **1** | Ajax SGG BO + download PDF + Adala crawler + HF Cassation | ~90 % de la valeur |
| **2** | SGG textes consolidés + AMMC + BAM + OC recueils | Réglementation sectorielle |
| **3** | Veille quotidienne (diff BO) + OCR AR + versionnement temporel | Différenciation produit |

---

## Checklist reprise du travail

Quand on reprend le corpus sur Juria :

- [ ] Exécuter `python3 scripts/corpus-ingest/test-sgg-ajax.py` pour valider l'endpoint SGG
- [ ] Télécharger le catalogue BO FR (4 891) et AR (7 801) via Ajax
- [ ] Lancer le crawler Adala (`/fr/resources/*` + recherche par termes juridiques)
- [ ] Importer le dataset HuggingFace Cassation (29 000 arrêts)
- [ ] Télécharger les 65 PDF SGG textes consolidés
- [ ] Télécharger recueils AMMC, BAM, OC
- [ ] Extraire texte des PDF (PyMuPDF ; OCR Tesseract AR pour BO arabes scannés)
- [ ] Chunker + embedder via `embed-articles`
- [ ] Peupler `legal_texts` / `legal_versions` / `articles_juridiques`
- [ ] Configurer cron veille BO (comparer `BoNum` le plus récent quotidiennement)

---

## Scripts disponibles

| Script | Description |
|--------|-------------|
| `scripts/corpus-ingest/test-sgg-ajax.py` | Test endpoint Ajax SGG (3 modules + download PDF) |

---

## Références internes Juria

- `docs/AUDIT_COMITE_2026-07.md` — § corpus, roadmap P0/P1
- `supabase/functions/embed-articles/` — pipeline embeddings existant
- `base-juridique.html` — UI actuelle (`articles_juridiques_legacy`)
- `RLS_IMPLEMENTATION_GUIDE.md` — sécurité multi-tenant

---

## Historique des validations

| Date | Test | Résultat |
|------|------|----------|
| 2026-08-18 | SGG Ajax BO FR (ModuleId 2873) | 200 — 4 891 entrées |
| 2026-08-18 | SGG Ajax BO AR (ModuleId 3111) | 200 — 7 801 entrées |
| 2026-08-18 | SGG Ajax ECI (ModuleId 3076) | 200 — 21 entrées |
| 2026-08-18 | SGG PDF BO #7526 | 1,4 Mo, 57 pages |
| 2026-08-18 | Adala Code de commerce | 1,1 Mo, 262 pages |
| 2026-08-18 | HuggingFace Cassation shard 0 | 29 000 arrêts |
| 2026-08-18 | AMMC recueil | 8,5 Mo |
| 2026-08-18 | BAM recueil | 13 Mo |
| 2026-08-18 | OC Circulaire 3-2025 | 710 Ko |
| 2026-08-18 | SGG textes consolidés | 65 PDF listés |
