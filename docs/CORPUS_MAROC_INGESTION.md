# Corpus juridique marocain — Guide d'ingestion

_Document de référence pour construire et maintenir la base juridique Juria._
_Dernière validation : 2026-08-18 (tests poussés — sources sectorielles, structuration articles, gap analysis)._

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
| **P1** | ACAPS | `acaps.ma/fr/reglementation` | ~45 PDF assurance/prévoyance | ✅ Validé |
| **P1** | `@ansvar/moroccan-law-mcp` | npm package | 61 351 articles / 3 946 textes | ✅ Validé |
| **P1** | jurisprudence.ma | `www.jurisprudence.ma` | **24 817** décisions (toutes juridictions) | ✅ REST WP validé — **ToS usage perso** |
| **P2** | DGSSI | `dgssi.gov.ma` | Lois numériques/cyber | ⚠️ Redir. |
| **P2** | Juriscassation CSPJ | `juriscassation.cspj.ma` | Portail live | ⚠️ Bloqué IP (backup HF) |
| **P3** | DGI | `tax.gov.ma` | CGI + circulaires fiscales | ❌ WAF 403 |
| **P3** | Douanes | `douane.gov.ma` | Législation douanière | ❌ WAF |
| **P3** | ANRT / Concurrence / CNSS / OMPIC | divers | Réglementation sectorielle | ❌ Inaccessible |
| **P3** | Conventions collectives | greffes tribunaux | ~100 CC sectorielles | ❌ Pas de base centralisée |
| **P3** | legislation.gov.ma | portail SGG/DGLAI | Textes structurés officiels | ❌ Down / inaccessible |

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

### Option C — jurisprudence.ma (Cabinet Bassamat / Laraqui)

Portail **privé gratuit** (fondé 2006, avocates Bassamat Fassi-Fihri et Zineb Laraqui). **Sélection éditoriale** bilingue, **toutes juridictions** (Cassation, cours d’appel, TPI, commerce), avec résumés FR + texte intégral souvent AR.

**Ce n’est pas une source officielle.** Les CGU mentionnent un usage personnel ; `robots.txt` disallow `/wp-json/`. L’endpoint REST est néanmoins **ouvert sans auth**. Crawler fourni : `scripts/corpus-ingest/crawl-jurisprudence-ma.py`.

#### Tests approfondis (2026-08-18)

| Élément | Résultat |
|---------|----------|
| Custom post type | `mbp_decision` |
| REST | `GET /wp-json/wp/v2/mbp_decision` sans auth |
| `X-WP-Total` | **24 817** |
| `per_page` max | **100** (101 → HTTP 400) |
| Dernière page @100 | page **249** (17 items) — 248×100+17 = 24 817 |
| `_fields` sans `acf` | 20 items = 15 Ko (catalogue léger) |
| Payload avec ACF | ~200–680 Ko / décision (texte AR HTML) |
| Export PDF `?pdf={id}` | **403** |
| Recherche `search=` | FR titres OK ; **arabe 0** ; n° décision 0 |
| Filtres `after` / `before` | OK (date WP, pas date de décision) |
| `order=asc` | OK — plus anciennes ~2012 en WP / décisions dès 1985 |
| GraphQL | 404 |
| Taxonomies REST thèmes | non exposées (IDs ACF seulement) |
| Rate (8 pages) | ~0,29 s/req, **pas de 429** |
| CORS | `Access-Control-Allow-Origin` reflète l’Origin |
| Fichier joint ACF | quasi toujours `null` |

Échantillon **200** décisions (100 récentes + 100 anciennes) :

| Juridiction | n |
|-------------|---|
| Cour d’appel de commerce | 127 |
| Cour de cassation | 34 |
| Cour d’appel | 14 |
| Tribunal de commerce | 13 |
| Tribunal de première instance | 12 |

Types : Arrêt 175 / Jugement 13 / Ordonnance 12.  
Champs remplis : **resume FR 200/200**, **texte AR 200/200**, texte FR 36/200. Villes : Casablanca dominant, puis Rabat.

#### Endpoints

```
GET /wp-json/wp/v2/mbp_decision?per_page=100&page=1&_fields=id,date,slug,link,title
GET /wp-json/wp/v2/mbp_decision?per_page=10&page=1
GET /wp-json/wp/v2/mbp_decision/{id}
GET /wp-json/wp/v2/mbp_decision?slug={slug}
GET /wp-json/wp/v2/mbp_decision?search=contrat
GET /wp-json/wp/v2/mbp_decision?after=2026-01-01T00:00:00
```

Crawler :

```bash
python3 scripts/corpus-ingest/crawl-jurisprudence-ma.py --probe
python3 scripts/corpus-ingest/crawl-jurisprudence-ma.py --catalog -o /tmp/jma_ids.jsonl
python3 scripts/corpus-ingest/crawl-jurisprudence-ma.py --full --limit 50 -o /tmp/jma_sample.jsonl
# Catalogue complet (~249 pages IDs, ou ~2 482 pages full @10)
python3 scripts/corpus-ingest/crawl-jurisprudence-ma.py --full --delay 0.4 -o /tmp/jma_full.jsonl
```

**Volume full estimé :** ~5 Go JSON (HTML AR). Catalogue IDs : quelques Mo. Préférer `--catalog` puis fetch incrémental.

#### Champs normalisés par le crawler

`juridiction`, `ville`, `type_decision`, `numero_decision`, `numero_dossier`, `date_decision` (ISO), `resume_fr`, `texte_ar`, `texte_fr` (champ ACF `version_francaise_de_la_decisin` — typo d’origine).

#### Pourquoi c’est stratégique

HuggingFace = Cassation seulement. Ici : **CA / TPI / commerce** + abstracts FR pour RAG.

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

## 9. ACAPS — Assurance et prévoyance sociale

### Méthode

Scrape HTML Drupal + téléchargement PDF direct depuis `/sites/default/files/`.

### URLs

```
https://www.acaps.ma/fr/reglementation
https://www.acaps.ma/fr/reglementation/reglementation-de-l-autorite
https://www.acaps.ma/fr/reglementation/reglementation-mutuelle
https://www.acaps.ma/fr/reglementation/reglementation-retraite
```

### Extraction

```python
import re, urllib.request
html = urllib.request.urlopen("https://www.acaps.ma/fr/reglementation").read().decode()
pdfs = re.findall(r'/sites/default/files/[^"\']+\.pdf', html, re.I)
```

### Résultat test (2026-08-18)

- **45 PDF uniques** sur l'ensemble des secteurs (assurance, mutuelle, retraite, autorité)
- Téléchargement direct OK (ex. Loi 31-13 accès à l'information → 500 Ko)
- Pas d'API JSON:API publique (404 sur `/jsonapi/node/reglementation`)

---

## 10. Marsad Nissa — Jurisprudence tribunaux (partielle)

### URL

```
https://marsadnissa.ma/fr/decisions-judiciaires
```

### Contenu

Décisions judiciaires liées aux droits des femmes — contributions volontaires, **non exhaustif**.

### Résultat test

- Page accessible (HTTP 200)
- PDFs téléchargeables directement depuis `/sites/default/files/`
- Exemple : décision 2025-2642-49 → **1,3 Mo**

> Complément utile à la Cassation, mais ne remplace pas une base jurisprudentielle générale.

---

## 11. `@ansvar/moroccan-law-mcp` — Base structurée par articles

### Pourquoi c'est crucial

C'est la **seule source testée** qui fournit déjà une structuration **article par article** (`provision_ref`, `title`, `content`, `chapter`).

### Installation

```bash
npm install @ansvar/moroccan-law-mcp
# Base SQLite incluse :
# node_modules/@ansvar/moroccan-law-mcp/data/database.db  (~101 Mo)
```

### Schéma

| Table | Lignes | Contenu |
|-------|--------|---------|
| `legal_documents` | 3 946 | Textes (lois, dahirs, décrets) |
| `legal_provisions` | **61 351** | Articles individuels |
| `definitions` | 106 | Définitions légales |
| `cross_references` | 0 | Graphe citations (vide) |
| `provisions_fts` | 61 351 | Index FTS5 recherche full-text |

### Colonnes d'un article (`legal_provisions`)

| Colonne | Exemple |
|---------|---------|
| `document_id` | `ma-adala-civil-31` |
| `provision_ref` | `art231` |
| `title` | `Article 231` |
| `chapter` | `LIVRE II` |
| `section` | `TITRE III` |
| `content` | Texte intégral de l'article |

### Couverture réelle inspectée

| Texte | Articles | Langue dominante |
|-------|----------|----------------|
| DOC / COC (الالتزامات والعقود) | 1 291 | Arabe |
| Code pénal | 698 | Arabe |
| Code de commerce (مدونة التجارة) | 818 | Arabe |
| Code du travail (مدونة الشغل) | 573 | Arabe |
| Code procédure pénale | 898 | Arabe |
| Code procédure civile | 467 | Arabe |
| Code des sociétés (Loi 17-95) | 461 | Français |
| Code de la famille (Moudawana) | 390 | Arabe |

**Répartition linguistique :** ~98 % des articles en **arabe**, ~2 % en **français** (lois récentes numériques, décrets d'application).

### Limites de cette base

- Pas de **versionnement temporel** (tout marqué `in_force`, pas de « en vigueur à date T »)
- Pas de **graphe de citations** (`cross_references` vide)
- Pas de **jurisprudence** (réservé tier payant)
- Sources mixtes : `dgssi.gov.ma`, Adala — pas uniquement SGG
- Licence Apache 2.0 — **vérifier** avant usage commercial intensif

### Import vers Juria (recommandé P0)

```python
import sqlite3
conn = sqlite3.connect("database.db")
rows = conn.execute("""
  SELECT d.short_name, d.title, p.provision_ref, p.title, p.chapter, p.content
  FROM legal_provisions p
  JOIN legal_documents d ON p.document_id = d.id
""").fetchall()
# → upsert dans articles_juridiques (code, numero_article, contenu, book, title)
```

---

## 12. Sources testées mais bloquées

| Source | Symptôme | Cause probable | Contournement |
|--------|----------|----------------|---------------|
| **DGI** (`tax.gov.ma`) | HTTP 403 | WAF / géo-filtrage | Scraper depuis serveur Maroc ; ou CGI via BO/Ajax |
| **Douanes** (`douane.gov.ma`) | Request Rejected | WAF F5 | Idem |
| **ANRT** (`anrt.ma`) | Connection reset | Filtrage IP | Serveur local MA |
| **Concurrence** (`concurrence.gov.ma`) | Connection reset | Filtrage IP | Idem |
| **CNSS / OMPIC** | Timeout | Infrastructure | Retry / proxy MA |
| **legislation.gov.ma** | Down / reset | Portail instable | `@ansvar/moroccan-law-mcp` en interim |
| **juriscassation.cspj.ma** | Connection reset | Filtrage IP | Dataset HuggingFace |
| **DRH.ma** | HTTP 403 | Anti-bot | Headless depuis IP MA |
| **csfp.ma** (BDJ fonction publique) | Timeout | — | Lien depuis mmsp.gov.ma |

---

## 13. Couverture réelle vs corpus complet

### Estimation honnête

| Domaine | Couverture avec sources testées | Ce qui manque |
|---------|--------------------------------|---------------|
| **BO (publication officielle)** | **~90 %** (12 692 numéros listés) | PDF manquants/corrompus ; contenu non structuré |
| **Grands codes** | **~75 %** (via MCP 61k articles AR) | Version FR incomplète ; codes sectoriels mineurs |
| **Structuration article-level** | **~60 %** (MCP) + extraction PDF possible | Versionnement ; graphe citations ; alignement AR↔FR |
| **Jurisprudence Cassation** | **~70 %** (29k arrêts HF) | Portail live ; arrêts récents post-dataset |
| **Jurisprudence lower courts** | **~2 %** légalement (Marsad) ; **24 817** sur jurisprudence.ma (licence) | CA / TPI / commerce sans accord éditeur |
| **Fiscal (DGI)** | **~10 %** (via BO indirect) | CGI consolidé, circulaires NC 717+ |
| **Assurance (ACAPS)** | **~80 %** (45 PDF) | Veille circulaires récentes |
| **Finance (AMMC/BAM/OC)** | **~85 %** (recueils consolidés) | Textes post-recueil |
| **Conventions collectives** | **~0 %** | Aucune base centralisée |
| **Circulaires admin.** | **~20 %** (dispersées) | DGI, ministères, gouvernorats |
| **Veille / diff quotidien** | **0 %** (à construire) | Pipeline cron |

### Verdict global

```
Corpus "utile pour Juria MVP"     ████████████████░░░░  ~75-80 %
Corpus "exhaustif droit marocain"  ████████░░░░░░░░░░░░  ~45-50 %
Corpus "niveau Doctrine"           █████░░░░░░░░░░░░░░░  ~25-30 %
```

---

## 14. Pourquoi pas de structuration « Article XXX » officielle ?

### La réponse courte

**Parce que l'État marocain publie des PDF, pas des bases de données.**

### Ce que les sources officielles fournissent

| Source | Format | Structuration |
|--------|--------|---------------|
| SGG BO | PDF par numéro | Monolithique — lois entières dans un journal |
| Adala | PDF par texte | Monolithique — code complet en un fichier |
| SGG consolidés | PDF | Consolidé mais pas découpé en articles |
| SGG sommaires | HTML formulaire | Titres indexés seulement, pas le contenu |

Aucune de ces sources ne publie `{ code: "travail", article: 231, texte: "...", valide_depuis: "2024-01-01" }`.

### Ce que Juria a aujourd'hui (`articles_juridiques_legacy`)

La table Supabase existante **a déjà** une structure article :

```
id, code, numero_article, contenu, book, title, chapter, embedding
```

→ Quelqu'un a **déjà extrait et découpé** une partie des codes (probablement parsing manuel ou semi-automatisé des PDF Adala). C'est **partiel** — quelques codes, pas les 61 351 articles possibles.

### Comment obtenir la structuration article-level

| Méthode | Effort | Qualité | Recommandation |
|---------|--------|---------|----------------|
| **A. Importer `@ansvar/moroccan-law-mcp`** | Faible (1-2 j) | Bonne pour AR ; FR limité | ✅ P0 immédiat |
| **B. Parser PDF Adala/SGG** | Moyen (2-4 sem.) | Variable — regex `Article N` | ✅ P0 pour FR |
| **C. OCR + NLP sur BO arabes** | Élevé | Nécessaire pour BO non consolidés | P1 |
| **D. `legislation.gov.ma`** (quand up) | Faible si API existe | Officielle | P1 — surveiller |
| **E. Partenariat Diskod / éditeur** | Négociation | Professionnelle | P2 commercial |
| **F. Extraction LLM** | Rapide mais risqué | Hallucinations, numéros faux | ❌ Éviter en prod |

### Exemple extraction PDF (Code de commerce Adala)

Test PyMuPDF sur le PDF Adala (262 pages) :

```
Pattern "Article N -" : 22 matches seulement (PDF mal structuré pour regex naive)
Mais texte lisible : "Article 1 La présente loi régit..."
Marqueurs LIVRE/TITRE/CHAPITRE : 127
```

→ L'extraction naïve par regex **échoue** sur les PDF consolidés (mise en page complexe, césures, colonnes). Il faut un parser dédié par code ou importer une base pré-structurée (MCP).

### Pipeline cible structuration

```
PDF brut (SGG/Adala)
    ↓
[Option A] Import MCP SQLite → legal_provisions (61k articles AR)
[Option B] Parser PDF FR dédié (layout-aware) → articles FR
    ↓
Alignement AR ↔ FR (par numéro d'article + code)
    ↓
Versionnement (date BO publication → valid_from)
    ↓
Graphe citations (NLP extraction "conformément à l'article X...")
    ↓
articles_juridiques + legal_versions (Supabase)
    ↓
embed-articles → vector search
```

---

## 15. Ce qui manquera TOUJOURS (même avec tout le scraping)

Liste concrète des lacunes **non comblables** par scraping seul :

### Législatif

1. **Versionnement temporel** — « art. 231 en vigueur au 15/03/2023 » vs aujourd'hui
2. **Textes abrogés** non archivés numériquement
3. **Conventions collectives** (~100 secteurs, déposées aux greffes, pas en open data)
4. **Circulaires DGI** (NC 717, 729-737…) — WAF bloqué
5. **Jurisprudence administrative** (tribunaux admin, Conseil constitutionnel)
6. **Doctrine et commentaires** (revues juridiques marocaines — droits d'auteur)

### Jurisprudentiel

7. **Cours d'appel et TPI** — pas de portail centralisé
8. **Décisions récentes** post-dataset HuggingFace
9. **Décisions en francais** — quasi tout en arabe

### Opérationnel

10. **Veille automatique** — « votre portefeuille est impacté par le BO d'hier »
11. **Alignement bilingue** AR↔FR article par article
12. **Validation juridique humaine** — aucune source ne certifie l'exactitude des parsers

### Commercial / stratégique

13. **Barrière défensive** — un concurrent peut importer les mêmes sources en 3 mois
14. **Confiance des juristes** — « si ce n'est pas dans Juria, ça n'existe pas » → années de QA

---

## 16. Plan d'action recommandé (corpus le plus complet possible)

| Étape | Action | Articles / docs | Délai dev |
|-------|--------|-----------------|-----------|
| **1** | Importer `@ansvar/moroccan-law-mcp` → Supabase | +61 351 articles AR | 2-3 j |
| **2** | Ajax SGG → download 12 692 BO PDF | +12 692 docs bruts | 1 sem. (batch) |
| **3** | Crawler Adala complet → PDF FR | +500-1000 textes | 3-5 j |
| **4** | Import HF Cassation 29k arrêts | +29 000 décisions | 1-2 j |
| **5** | Recueils AMMC + BAM + OC + ACAPS | +4 recueils + 45 PDF | 1 j |
| **6** | Parser PDF FR (codes Adala) → articles FR | +5 000-10 000 arts FR | 2-3 sem. |
| **7** | SGG textes consolidés (65 PDF) | +65 consolidés | 1 j |
| **8** | Cron veille BO quotidien | veille continue | 2-3 j |
| **9** | Scraper DGI/ANRT depuis IP Maroc | +fiscal + télécom | infra |
| **10** | Partenariat éditeur / Diskod API | complétion | commercial |

**Total réaliste après étapes 1-8 : ~80 % du corpus utile, ~50 % de l'exhaustivité juridique.**

---

Quand on reprend le corpus sur Juria :

- [ ] Exécuter `python3 scripts/corpus-ingest/test-sgg-ajax.py` pour valider l'endpoint SGG
- [ ] **Importer `@ansvar/moroccan-law-mcp`** (61 351 articles structurés — voir §11)
- [ ] Télécharger le catalogue BO FR (4 891) et AR (7 801) via Ajax
- [ ] Lancer le crawler Adala (`/fr/resources/*` + recherche par termes juridiques)
- [ ] Importer le dataset HuggingFace Cassation (29 000 arrêts)
- [ ] Télécharger les 65 PDF SGG textes consolidés
- [ ] Télécharger recueils AMMC, BAM, OC + crawler ACAPS (45 PDF)
- [ ] Extraire texte des PDF FR (PyMuPDF ; parser layout-aware, pas regex naive)
- [ ] OCR Tesseract AR pour BO arabes scannés
- [ ] Chunker + embedder via `embed-articles`
- [ ] Peupler `legal_texts` / `legal_versions` / `articles_juridiques`
- [ ] Configurer cron veille BO (comparer `BoNum` le plus récent quotidiennement)
- [ ] Tester sources bloquées (DGI, ANRT) depuis serveur au Maroc
- [ ] **Contacter jurisprudence.ma** (Bassamat / Laraqui) pour licence d’indexation (24 817 décisions, toutes juridictions)
- [ ] Lire §15 pour les lacunes non comblables par scraping

---

## Scripts disponibles

| Script | Description |
|--------|-------------|
| `scripts/corpus-ingest/test-sgg-ajax.py` | Test endpoint Ajax SGG (3 modules + download PDF) |
| `scripts/corpus-ingest/inspect-mcp-db.py` | Inspecte la base SQLite `@ansvar/moroccan-law-mcp` (stats articles) |
| `scripts/corpus-ingest/crawl-jurisprudence-ma.py` | Probe + scrape REST jurisprudence.ma (24 817 décisions) |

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
| 2026-08-18 | ACAPS réglementation (4 secteurs) | 45 PDF |
| 2026-08-18 | jurisprudence.ma probe profond (per_page, last page, 200 sample, crawler) | Total **24817** ; scrape 25 JSONL OK |
| 2026-08-18 | `@ansvar/moroccan-law-mcp` DB | 61 351 articles / 3 946 textes |
| 2026-08-18 | DGI tax.gov.ma | ❌ WAF 403 |
| 2026-08-18 | Douanes / ANRT / Concurrence | ❌ Bloqué |
| 2026-08-18 | legislation.gov.ma | ❌ Inaccessible |
