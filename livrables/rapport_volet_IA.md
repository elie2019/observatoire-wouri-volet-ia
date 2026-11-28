# Rapport — Volet IA (version approfondie IABD)
Observatoire du SI de la Librairie Wouri · Scraping de données M1 · KEYCE 2026-2027

## 1. Objectif
Transformer les avis de sécurité du CERT-FR, publiés en pages Web, en **jeu de données structuré et
évalué** qui alimente l'observatoire (rubrique « vulnérabilités critiques » du rapport quotidien).
Le sujet demande : un schéma Pydantic (référence, produits, risques, CVE, correctif), une extraction
par règles d'**au moins 50 avis**, la **vérification manuelle de 15 fiches**, la **justesse de chaque
champ**, l'**analyse des cas d'échec** et une **fiche de jeu de données** complète.

## 2. Cadrage de la source (rappel mission 1)
| Élément | CERT-FR |
|---|---|
| Type de collecte | Pages Web HTML (`/avis/page/N/` puis `/avis/<référence>/`) + export JSON par avis (`/avis/<réf>/json/`) |
| robots.txt | `User-agent: *` — Disallow : `/pdf`, `/tar`, `/js`, `/fonts`, `/fiche/`. **`/avis/` est autorisé**, pas de `Crawl-delay` |
| Licence | Licence Ouverte Etalab 2.0 : réutilisation libre, y compris commerciale, **avec mention de la source** |
| Limite de débit | Aucune publiée → délai de politesse de **2 s** entre requêtes, une seule connexion |
| Données personnelles (loi 2024/017) | Aucune : avis techniques (produits, CVE). Seule donnée personnelle : notre propre contact dans le User-Agent |
| Rythme retenu | 1 collecte par jour (le matin) ; les avis déjà en cache ne sont pas re-téléchargés |

## 3. Schéma Pydantic (`schema.py`)
| Champ | Type | Règle de validation |
|---|---|---|
| `reference` | str | motif `CERTFR-AAAA-AVI-NNNN` |
| `produits` | list[str] | nettoyés, dédoublonnés, **au moins 1** |
| `risques` | list[str] | nettoyés, dédoublonnés |
| `cves` | list[str] | motif `CVE-AAAA-NNNN+`, majuscules, triées, uniques |
| `correctif` | str \| None | texte de la section « Solutions » |
| `titre` | str | non vide |
| `date_premiere_version`, `date_derniere_version` | date | conversion de « 27 novembre 2026 » |
| `url` | str | adresse de la page |

Un avis qui ne respecte pas le schéma est **rejeté et journalisé** (`data/rejets.jsonl` + table `rejets`).

## 4. Méthode
1. **Collecte** (`collecte.py`) : pagination `/avis/page/1..N/` avec condition d'arrêt (page sans
   nouvel avis) et borne de sécurité (20 pages) ; respect du robots.txt (`urllib.robotparser`),
   User-Agent `ObservatoireWouri/1.0 (+MATRICULE; contact)`, `timeout=20`, délai 2 s, `Retry-After`
   sur 429, reprise avec attente exponentielle + aléa sur 5xx (4 essais). Le **brut** (HTML et JSON)
   est conservé dans `data/brut/` : on peut rejouer l'extraction hors ligne.
2. **Extraction par règles** (`extraction.py`) : BeautifulSoup. Table « Gestion du document » →
   référence, titre, dates ; liste `<li>` sous le `<h2>` « Risques » et « Systèmes affectés » ;
   section « Solutions » → correctif ; expression régulière `CVE-\d{4}-\d{4,}` dans le corps de
   l'article (pas dans l'en-tête ni le pied de page).
3. **Validation** Pydantic → `data/avis.jsonl` + SQLite `data/observatoire.db` (tables normalisées
   `avis`, `avis_produit`, `avis_risque`, `avis_cve`), avec la date de collecte.
4. **Vérité terrain** : l'export JSON officiel de chaque avis, publié par le CERT-FR lui-même.
   Il ne sert **pas** à extraire, seulement à **noter** les règles.
5. **Évaluation** (`evaluation.py`) : 15 fiches tirées au hasard (graine 42, reproductible) ;
   comparaison champ par champ : égalité exacte pour les textes courts et dates, **égalité
   d'ensembles** pour les listes (l'ordre n'a pas de sens), similarité ≥ 0,90 pour le correctif
   (texte libre, mise en forme différente entre HTML et Markdown). Chaque fiche est ensuite
   **contrôlée à l'œil sur la page** (colonne `controle_visuel_page` de la grille, à cocher OK/KO
   en ouvrant l'URL) ; tout désaccord est arbitré sur la page (cas de § 6.2).

## 5. Résultats
- **60 avis** collectés (CERTFR-2026-AVI-1581 à 1640), **0 rejet**, période du **20 au 27 novembre 2026**.
- Collecte en ligne : **126 requêtes** (6 pages de liste + 60 HTML + 60 JSON), **0 réponse 429**,
  0 erreur, ≈ 4 min 30 s. Relance hors ligne : 0 requête.
- Contenu : 475 lignes produit, 8 642 liens avis↔CVE (6 133 CVE distinctes ; certains avis
  Linux/Microsoft en citent des centaines), 11 avis sans CVE.

### Justesse par champ
| Champ | Échantillon 15 fiches | Tous (60) | Après contrôle manuel (15) |
|---|---|---|---|
| reference | 15/15 (100 %) | 100 % | 100 % |
| titre | 15/15 (100 %) | 100 % | 100 % |
| date_premiere_version | 15/15 (100 %) | 100 % | 100 % |
| date_derniere_version | 15/15 (100 %) | 100 % | 100 % |
| produits | 15/15 (100 %) | 100 % | 100 % |
| risques | 15/15 (100 %) | 100 % | 100 % |
| **cves** | **14/15 (93,3 %)** | **98,3 %** | 15/15 (voir § 6.2) |
| correctif | 15/15 (100 %) | 100 % | 100 % |

**Robustesse** (`robustesse.py`) : 12 avis anciens (2016, 2021, 2023, début 2026) → 12/12 sur tous
les champs. Les règles tiennent sur 10 ans d'historique du site.

## 6. Analyse des cas d'échec
### 6.1 Échec systématique détecté et corrigé : « produits » à 0 %
Première exécution : `produits` = **0/60**. Les sections « Résumé » et « Solutions » sont dans un
`<div>` qui **contient** leur `<h2>` ; la règle « lire les frères jusqu'au prochain `<h2>` » ne
s'arrêtait donc pas et avalait le résumé et le correctif dans la liste des produits.
Correction : s'arrêter aussi sur un frère qui *contient* un `<h2>`. Après correction : 100 %.
**Leçon** : sans mesure de justesse, ce bug serait passé inaperçu (aucun rejet Pydantic : la liste
n'était pas vide, elle était fausse). Validation de format ≠ validation de contenu.

### 6.2 Désaccord avec la vérité terrain : CERTFR-2026-AVI-1621 (cves)
La règle extrait `CVE-2026-43600`, absente de la liste officielle de l'export JSON. Contrôle de la
page : la section Solutions indique « *Palo Alto Networks indique que la vulnérabilité
CVE-2026-43600 est activement exploitée* ». La CVE concerne bien l'avis : c'est la **vérité terrain
qui est incomplète**, pas la règle. Leçon : une référence « officielle » n'est pas infaillible ;
c'est pour cela que le contrôle manuel est indispensable. Après arbitrage manuel : 15/15.
Contrepartie : la règle « toute CVE citée dans l'article » pourrait aussi capter une CVE citée pour
*comparaison* (faux positif possible, non observé ici).

### 6.3 Encodage (« Ã© » à la place de « é »)
Le serveur n'annonce pas toujours le charset ; `requests` suppose alors ISO-8859-1 et les accents
sont abîmés. Correction : `r.encoding = "utf-8"` avant de lire `r.text`.

### 6.4 Fragilités connues (non observées sur l'échantillon, mais prévisibles)
| Cas | Effet | Parade |
|---|---|---|
| Titre de section renommé (« Systèmes concernés ») | liste vide → rejet Pydantic | liste de synonymes, alerte si taux de rejet > 5 % |
| Produits rédigés en prose (`affected_systems_content`) | une seule ligne longue | découpage par phrases, ou LLM |
| Risque « Non spécifié par l'éditeur » (11 avis) | valeur bouche-trou comptée comme risque | normaliser en `None` pour l'analyse |
| Correctif générique « Se référer au bulletin de l'éditeur » | champ juste mais peu informatif | extraire aussi les liens éditeur (section Documentation) |
| Nouvelle structure HTML du site | règles cassées | utiliser l'export JSON en premier, HTML en secours |

## 7. Comparaison avec une extraction par LLM (facultative)
Non réalisée. Justification : les règles atteignent déjà 100 % après arbitrage ; un LLM ajouterait
un coût, une dépendance réseau et une sortie non déterministe. Protocole prévu s'il est fait :
**même échantillon de 15 fiches**, même schéma Pydantic en sortie (sortie JSON contrainte), même
grille de justesse ; regarder surtout `produits` (cas de la prose) et les hallucinations de CVE.

## 8. Réponses aux questions du sujet (partie qui concerne ce volet)
- **Q3 — requêtes et 429** : 126 requêtes vers le CERT-FR pour 60 avis, 0 réponse 429 (le site Wouri
  n'est pas sollicité par ce volet).
- **Q5 — comment détecter/limiter notre collecte** : notre User-Agent est déclaratif et unique ; le
  rythme régulier (1 requête / 2 s) et le parcours séquentiel `/avis/<réf>/` puis `/json/` sont
  reconnaissables dans les journaux ; limitation possible par débit par IP (429 + Retry-After),
  que notre code respecte.
- **Q6 — dépendance à la structure** : `_table_meta` (classe `meta-table`), les libellés des `<h2>`
  (« Risques », « Systèmes affectés », « Solution »), le motif des liens `/avis/CERTFR-…/` et
  l'URL de pagination `/avis/page/N/`. Tout est regroupé dans `extraction.py` et `collecte.py`.

## 9. Limites
Une seule semaine d'avis dans le jeu principal ; vérité terrain publiée par la même source que les
pages (pas indépendante) ; échantillon de 15 fiches (intervalle de confiance large) ; le contrôle à
l'œil est fait par une seule personne.
