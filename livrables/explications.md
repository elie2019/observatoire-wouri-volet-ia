# Explications — Volet IA, pas à pas (pour débutant)

Ce document explique **tout ce qui a été produit**, dans l'ordre où l'enseignant l'attend, puis
liste les **questions probables de la soutenance avec leurs réponses**.

## 0. À faire AVANT la soutenance (15 min)
1. Ouvrir `.env` et remplacer `E0000` par **ton matricule** dans `USER_AGENT`.
2. Ouvrir `sorties/grille_verification_15.csv` dans Excel ; pour chacune des 15 fiches, ouvrir l'URL
   et vérifier à l'œil 2-3 champs, puis écrire **OK** dans la colonne `controle_visuel_page`
   (c'est la « vérification manuelle » demandée : tu dois l'avoir faite toi-même).
3. Lancer une fois : `cd "C:\Users\hp\Desktop\scrapping de données\Volet_IA_CERTFR"` puis
   `python main.py --vider` (≈ 1 s si le cache est présent, sinon ≈ 4 min 30).
4. Relire ce document, surtout les sections 4 (le code) et 8 (questions).

## 1. L'idée générale en une phrase
Le CERT-FR publie chaque jour des **avis de sécurité** (« tel logiciel a une faille, voici les
risques et le correctif »). Ce sont des pages Web écrites pour des humains. Notre travail :
les transformer en **tableau de données propre et fiable**, pour que l'observatoire puisse dire
chaque matin « attention, un logiciel de notre inventaire est touché ».

**Analogie de terrain** : c'est comme recopier les fiches de rappel constructeur des engins de
chantier dans un tableur. On définit d'abord les colonnes (le *schéma*), on recopie avec une
méthode fixe (les *règles*), puis on **contrôle** quelques fiches pour savoir combien d'erreurs
on fait (la *justesse*).

## 2. Le schéma de la chaîne
`requête HTTP → page HTML → règles d'extraction → dictionnaire → validation Pydantic → JSONL + SQLite → évaluation`

| Étape | Fichier | Ce qui se passe |
|---|---|---|
| 1. Collecte | `collecte.py` | on télécharge la liste des avis, puis chaque avis (HTML + JSON) |
| 2. Extraction | `extraction.py` | on lit le HTML et on sort les champs avec des règles |
| 3. Validation | `schema.py` | Pydantic vérifie que chaque champ a la bonne forme |
| 4. Stockage | `main.py` | on écrit `avis.jsonl` et la base `observatoire.db` |
| 5. Évaluation | `evaluation.py` | on compare nos champs à la vérité terrain, champ par champ |

## 3. Les notions à connaître
| Mot | Explication simple |
|---|---|
| **Scraping** | programme qui lit des pages Web à la place d'un humain |
| **robots.txt** | fichier où le site dit ce que les robots ont le droit de visiter. Celui du CERT-FR interdit `/pdf`, `/tar`, `/js`, `/fonts`, `/fiche/` mais **autorise `/avis/`** |
| **User-Agent** | la « carte de visite » envoyée à chaque requête : `ObservatoireWouri/1.0 (+MATRICULE; contact)` |
| **429 / Retry-After** | « trop de requêtes, revenez dans N secondes » : on attend N secondes |
| **Pydantic** | bibliothèque qui décrit la forme attendue d'une donnée et refuse ce qui ne colle pas |
| **JSON Lines** | un objet JSON par ligne : facile à ajouter, à relire ligne par ligne |
| **SQLite** | base de données dans un seul fichier, interrogeable en SQL |
| **Vérité terrain** | la « bonne réponse » à laquelle on compare. Ici : l'export JSON officiel de chaque avis |
| **Justesse d'un champ** | nombre de fiches où le champ est correct / nombre de fiches vérifiées |
| **Extraction par règles** | on écrit nous-mêmes les règles (« prendre les `<li>` sous le titre *Risques* »). Opposé : extraction par LLM (on demande à une IA de remplir le schéma) |
| **Etalab 2.0** | licence ouverte de l'État français : réutilisation libre si on cite la source |

## 4. Le code, fichier par fichier
### 4.1 `schema.py` — le schéma Pydantic
La classe `AvisCertFR` liste les champs. Les 5 demandés par le sujet : `reference`, `produits`,
`risques`, `cves`, `correctif`. J'ai ajouté `titre`, les deux dates et `url` pour l'analyse et la
fiche de jeu de données (période couverte).

Les **validateurs** (fonctions décorées par `@valide(...)`) :
- `reference_valide` : la référence doit ressembler à `CERTFR-2026-AVI-1631` (expression régulière
  `^CERTFR-\d{4}-AVI-\d{3,5}$` : `\d{4}` = 4 chiffres).
- `liste_propre` : enlève les espaces en trop, les vides et les doublons.
- `au_moins_un_produit` : un avis sans produit affecté est suspect → **rejet**.
- `cves_valides` : chaque CVE doit avoir la forme `CVE-2026-12345`, on trie et dédoublonne.

Pourquoi le petit bloc `try/except ImportError` en haut ? Pydantic 2 appelle le décorateur
`field_validator`, Pydantic 1 l'appelle `validator`. Sur ton PC, Windows bloque la DLL de
Pydantic 2, donc on utilise Pydantic 1.10 en pur Python. Le code marche avec les deux.

### 4.2 `collecte.py` — la collecte polie
- `ClientPoli.__init__` : une `requests.Session()` (réutilise la connexion), le User-Agent, lecture
  du robots.txt avec `urllib.robotparser`.
- `_attendre` : garantit **au moins 2 s** entre deux requêtes.
- `get` : avant chaque requête, `can_fetch` vérifie le robots.txt. Puis jusqu'à 4 essais :
  - erreur réseau ou code 5xx → attente `2**essai + hasard` (1er essai 2 s, puis 4, 8, 16 s :
    **attente exponentielle** ; le hasard évite que tous les robots reviennent en même temps) ;
  - 429 → on attend la durée de `Retry-After` ;
  - 4xx (ex. 404) → `raise_for_status()` lève une erreur, l'avis est journalisé et ignoré ;
  - `r.encoding = "utf-8"` : sans cela les accents deviennent « Ã© ».
- `lister_avis` : suit `/avis/page/1/`, `/avis/page/2/`… ; **s'arrête** quand une page n'apporte
  aucun avis nouveau ou quand on en a assez ; **borne de sécurité** de 20 pages.
- `telecharger` : enregistre la page HTML et le JSON de chaque avis dans `data/brut/`. Si le
  fichier existe déjà, pas de nouvelle requête (**cache**) : on ne charge pas le serveur pour rien.

### 4.3 `extraction.py` — les règles
- `_table_meta` : lit le tableau « Gestion du document » (`div.meta-table`) → référence, titre, dates.
- `date_fr` : transforme « 27 novembre 2026 » en vraie date (dictionnaire `MOIS`).
- `_h2` + `_contenu_section` : trouvent le titre `<h2>` d'une section, puis prennent tout ce qui
  suit jusqu'au `<h2>` suivant. **C'est ici qu'était le bug** (voir § 6).
- `_elements_liste` : récupère les `<li>` d'une section (Risques, Systèmes affectés).
- CVE : expression régulière `CVE-\d{4}-\d{4,}` sur le texte de l'`<article>` (pas tout le site).
- `lire_reference_json` : lit l'export JSON officiel. **Il ne sert qu'à noter nos règles.**

### 4.4 `evaluation.py` — mesurer la justesse
- `echantillon` : tire 15 avis au hasard avec la graine 42 → toujours les mêmes 15 (reproductible).
- `comparer_champ` :
  - textes courts et dates : égalité exacte (après mise en minuscules et nettoyage des espaces) ;
  - listes : on compare des **ensembles** (l'ordre ne compte pas) et on note les éléments
    manquants et en trop ;
  - correctif : texte long mis en forme différemment en HTML et en JSON → similarité ≥ 0,90
    (`SequenceMatcher` de `difflib`).
- Sorties : `grille_verification_15.csv` (15 fiches × 8 champs = 120 lignes) et
  `justesse_par_champ.csv`.

### 4.5 `main.py` — le chef d'orchestre
Options : `--vider` (repart d'une base vide, exigé à la soutenance), `--hors-ligne`,
`--rafraichir`, `--nombre`. Il lit le `.env`, enchaîne collecte → extraction → validation →
stockage → évaluation et affiche un résumé. Un avis refusé par Pydantic va dans
`data/rejets.jsonl` et dans la table `rejets` : **rien n'est perdu en silence**.

### 4.6 `robustesse.py`
Les 60 avis datent d'une seule semaine. Pour vérifier que les règles tiennent sur d'anciens
formats, on teste 12 avis de 2016, 2021, 2023 et début 2026 → 12/12.

## 5. Les résultats à retenir par cœur
- **60 avis** (CERTFR-2026-AVI-1581 à 1640), du **20 au 27 novembre 2026**, **0 rejet**.
- **126 requêtes** (6 pages de liste + 60 HTML + 60 JSON), **0 réponse 429**, ≈ 4 min 30.
- Justesse sur les 15 fiches : **100 %** sur 7 champs, **93,3 %** sur `cves` (14/15).
- Sur les 60 : 100 % partout sauf `cves` 98,3 % (59/60).
- Après arbitrage manuel du seul désaccord : 100 %.
- Robustesse : 12/12 sur les avis anciens.

## 6. Les cas d'échec (le cœur de la note « approfondie »)
1. **Produits à 0 %** à la 1re exécution. Sur la page, « Résumé » et « Solutions » sont dans un
   `<div>` qui contient leur `<h2>`. Ma règle « lire jusqu'au prochain `<h2>` frère » ne voyait pas
   ces `<h2>` cachés dans un `<div>` et ajoutait le résumé et le correctif aux produits.
   **Pydantic n'a rien vu** (la liste n'était pas vide, juste fausse). Correction : s'arrêter aussi
   sur un élément qui **contient** un `<h2>`. → Morale : *valider le format ne suffit pas, il faut
   mesurer la justesse.*
2. **CVE en trop dans AVI-1621** : la page dit « CVE-2026-43600 est activement exploitée » dans
   Solutions, mais la liste officielle JSON ne la contient pas. Vérification sur la page : la CVE
   concerne bien l'avis. → *la vérité terrain peut elle-même se tromper* ; d'où le contrôle manuel.
3. **Encodage** : « Ã© » au lieu de « é » → forcer l'UTF-8.
4. **Fragilités prévisibles** : section renommée, produits rédigés en phrases, risque
   « Non spécifié par l'éditeur » (11 avis), correctif générique.

## 7. Démonstration conseillée (3 minutes)
1. `python main.py --vider --hors-ligne` → montrer le résumé (60 avis, tableau de justesse).
2. Ouvrir `sorties/justesse_par_champ.csv` puis `grille_verification_15.csv`.
3. Ouvrir la page de CERTFR-2026-AVI-1621 et montrer la phrase sur CVE-2026-43600.
4. Requête SQL dans la base (par ex. avec `python -c`) :
   `SELECT risque, COUNT(*) FROM avis_risque GROUP BY risque ORDER BY 2 DESC;`
   → en tête : exécution de code à distance (32), déni de service (32), atteinte à la confidentialité (32).

## 8. Questions probables de l'enseignant et réponses
**Q1. Pourquoi extraire du HTML par règles alors qu'il existe un export JSON ?**
Le sujet demande de remplir le schéma **par règles** : c'est l'exercice. Le JSON officiel m'a
servi de vérité terrain pour **mesurer** mes règles. En production, je prendrais le JSON en premier
(plus stable) et le HTML en secours.

**Q2. Qu'est-ce que la justesse d'un champ, et comment la calcules-tu ?**
Nombre de fiches où le champ extrait est égal à la référence, divisé par le nombre de fiches
vérifiées. Ex. `cves` : 14 justes sur 15 = 93,3 %. Pour les listes, je compare des ensembles.

**Q3. Pourquoi 15 fiches tirées au hasard et pas les 15 premières ?**
Les 15 premières seraient les plus récentes, peut-être du même éditeur : biais. Le tirage aléatoire
avec une graine (42) donne un échantillon représentatif **et** reproductible.

**Q4. Pourquoi comparer les listes comme des ensembles ?**
Le HTML et le JSON ne listent pas les risques dans le même ordre (exemple Xen : ordre différent).
L'ordre n'a pas de sens métier ; un ensemble ignore l'ordre et les doublons.

**Q5. Pourquoi un seuil de 0,90 pour le correctif ?**
C'est un texte libre : en HTML il y a des liens, en JSON du Markdown (`[texte](lien)`). Une égalité
stricte compterait faux un texte identique pour un humain. 0,90 tolère la mise en forme sans
accepter un autre texte.

**Q6. Que fait Pydantic si un champ est faux ?**
Il lève une `ValidationError` ; je l'attrape, j'écris l'avis dans `rejets.jsonl` et dans la table
`rejets`, et je continue. Un avis n'arrête jamais toute la collecte.

**Q7. Montre où tu respectes le robots.txt et le débit.**
`collecte.py`, `ClientPoli.get` : `can_fetch` avant chaque requête ; `_attendre` impose 2 s ;
429 → `Retry-After` ; 5xx → attente exponentielle, 4 essais maximum.

**Q8. Pourquoi 2 secondes ?**
Le CERT-FR ne publie ni limite ni Crawl-delay ; c'est un service public. 2 s = 30 requêtes/min,
largement supportable, et la collecte tient en 4-5 min. Si le robots.txt ajoute un Crawl-delay,
le code prend automatiquement la plus grande valeur.

**Q9. Combien de requêtes envoies-tu ? Combien de 429 ?**
126 requêtes, 0 réponse 429. Une relance n'envoie que les avis nouveaux grâce au cache.

**Q10. Y a-t-il des données personnelles ?**
Non : les avis parlent de logiciels et de CVE. Au sens de la loi camerounaise n° 2024/017, la seule
donnée personnelle est mon contact dans le User-Agent, que je choisis de donner.

**Q11. Quelle est la licence et qu'est-ce qu'elle t'autorise ?**
Licence Ouverte Etalab 2.0 : copier, modifier, rediffuser, même commercialement, **à condition de
citer la source** (CERT-FR) et la date de mise à jour.

**Q12. Si le site change sa structure HTML, que casse ?**
Les libellés des `<h2>` (« Risques », « Systèmes affectés », « Solution »), la classe
`meta-table`, le motif des liens `/avis/CERTFR-…/` et l'URL `/avis/page/N/`. Tout est regroupé
dans `extraction.py` et `collecte.py` ; la mesure de justesse détecterait la casse immédiatement
(un champ chute à 0 %, comme pour le bug des produits).

**Q13. Modifie le délai à 3 secondes.** → dans `.env` : `DELAI_SECONDES=3`. Aucun code à changer.

**Q14. Ajoute un champ « résumé ».** →
dans `schema.py` : `resume: Optional[str] = None` ; dans `extraction.py`, dans le dictionnaire
retourné : `"resume": " ".join(b.get_text(" ", strip=True) for b in _contenu_section(_h2(soup, "Résumé")))`
(puis ajouter la colonne dans la table SQL si on veut la stocker).

**Q15. Ajoute un filtre : seulement les avis avec « exécution de code arbitraire ».** →
`SELECT DISTINCT reference FROM avis_risque WHERE risque LIKE '%code arbitraire%';`

**Q16. Pourquoi JSON Lines et SQLite en même temps ?**
JSONL = sauvegarde brute, ligne par ligne, facile à relire et à versionner ; SQLite = analyses en
SQL (comptages, jointures avec l'inventaire). Les listes sont dans des tables séparées
(`avis_cve`…) : une ligne par CVE, pour pouvoir faire des jointures.

**Q17. Pourquoi garder le brut (HTML/JSON) ?**
Pour pouvoir corriger une règle et **ré-extraire sans re-télécharger** (c'est exactement ce que
j'ai fait après le bug des produits), et pour prouver d'où viennent les données.

**Q18. Ton observatoire repart-il d'une base vide ?**
Oui : `python main.py --vider` supprime la base et les JSONL, recrée les tables et refait tout
sans intervention manuelle.

**Q19. Pourquoi pas de comparaison avec un LLM ?**
Facultatif. Les règles font déjà 100 % après arbitrage ; un LLM coûte, n'est pas déterministe et
peut inventer des CVE. Si je la faisais : **même échantillon de 15**, même schéma Pydantic en
sortie, même grille. Le LLM serait utile surtout pour les produits rédigés en phrases.

**Q20. Quelles sont les limites de ton jeu de données ?**
Une seule semaine ; produits en texte libre (pas éditeur/version séparés) ; pas de gravité CVSS ;
vérité terrain publiée par la même source ; 15 fiches = petit échantillon.

**Q21. Comment ce volet sert-il l'observatoire Wouri ?**
On croise `avis_produit` avec l'inventaire du SI (ex. « Apache », « PHP ») : si un logiciel de
l'inventaire apparaît dans un avis récent, il remonte dans la rubrique « vulnérabilités
critiques » du rapport quotidien, avec ses CVE à vérifier dans la NVD.

**Q22. Comment la Librairie / le CERT-FR pourrait détecter ta collecte ?**
User-Agent unique et déclaré, rythme régulier d'une requête toutes les 2 s, parcours séquentiel
page HTML puis `/json/`. On pourrait me limiter par IP (429) : mon code le respecte.

**Q23. Pourquoi Pydantic 1.10 et pas 2 ?**
La stratégie de sécurité de Windows sur mon poste bloque la DLL compilée de Pydantic 2
(`_pydantic_core`). Je n'ai pas contourné cette protection : j'ai pris la version pur Python, et le
code reste compatible avec Pydantic 2.

**Q24. Qu'as-tu fait avec l'IA et qu'as-tu vérifié ?** → voir `declaration_usage_IA.md` : l'IA a
généré le code et les documents ; j'ai exécuté, vérifié les chiffres, contrôlé les 15 fiches et
le cas AVI-1621.

## 9. Glossaire express des expressions régulières utilisées
| Motif | Lecture |
|---|---|
| `\d` | un chiffre |
| `\d{4}` | exactement 4 chiffres |
| `\d{4,}` | au moins 4 chiffres |
| `^ … $` | du début à la fin du texte |
| `\s+` | un ou plusieurs espaces |
