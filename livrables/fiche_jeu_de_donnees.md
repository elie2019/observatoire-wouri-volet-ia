# Fiche de jeu de données — Avis de sécurité CERT-FR structurés

| Rubrique | Contenu |
|---|---|
| **Nom** | `avis_certfr` — avis de sécurité du CERT-FR, extraits par règles |
| **Provenance** | CERT-FR (ANSSI), https://cert.cyber.gouv.fr/avis/ — pages HTML de chaque avis ; export JSON officiel (`/avis/<réf>/json/`) utilisé comme vérité terrain |
| **Licence** | Licence Ouverte / Open Licence **Etalab 2.0**. Réutilisation libre (copie, modification, usage commercial) à condition de **citer la source** (« CERT-FR ») et la date de dernière mise à jour |
| **Date de collecte** | 28 novembre 2026 (UTC), champ `date_collecte` dans chaque enregistrement |
| **Période couverte** | Avis publiés (1re version) du **20 au 27 novembre 2026** : CERTFR-2026-AVI-1581 à CERTFR-2026-AVI-1640 (60 avis). Jeu de robustesse : 12 avis de 2016, 2021, 2023, 2026 |
| **Volume** | 60 avis valides, 0 rejet ; 475 produits ; 8 642 liens avis–CVE (6 133 CVE distinctes) |
| **Formats** | `data/avis.jsonl` (1 avis par ligne) ; SQLite `data/observatoire.db` ; brut HTML/JSON dans `data/brut/` |
| **Méthode** | Extraction par règles (BeautifulSoup + expressions régulières), validation Pydantic, rejets journalisés |
| **Qualité mesurée** | 15 fiches vérifiées : 100 % sur 7 champs, 93,3 % sur `cves` avant arbitrage (1 CVE absente de la liste officielle mais citée dans l'avis) |

## Champs
| Champ | Type | Description | Exemple |
|---|---|---|---|
| `reference` | texte | identifiant unique de l'avis | `CERTFR-2026-AVI-1631` |
| `titre` | texte | objet de l'avis | `Multiples vulnérabilités dans Xen` |
| `date_premiere_version` | date ISO | publication initiale | `2026-11-27` |
| `date_derniere_version` | date ISO | dernière révision | `2026-11-27` |
| `produits` | liste de textes | systèmes affectés (produit + versions) | `Xen versions 4.19.x sans les derniers correctifs de sécurité` |
| `risques` | liste de textes | types d'impact | `Élévation de privilèges` |
| `cves` | liste de textes | CVE citées dans l'avis | `CVE-2026-119781` |
| `correctif` | texte ou vide | contenu de la section Solutions | `Se référer au bulletin de sécurité de l'éditeur…` |
| `url` | texte | page source | `https://cert.cyber.gouv.fr/avis/CERTFR-2026-AVI-1631/` |
| `date_collecte` | horodatage ISO | moment de la collecte | `2026-11-28T06:41:31+00:00` |

## Limites
- Une seule semaine dans le jeu principal : pas représentatif des variations saisonnières ni des
  anciens formats (testés seulement sur 12 avis).
- `produits` est du texte libre (« Xen versions 4.17.x sans les derniers correctifs ») : il n'est pas
  découpé en éditeur / produit / version ; le rapprochement avec un inventaire demande un traitement en plus.
- `correctif` est souvent générique (« Se référer au bulletin de l'éditeur »).
- 11 avis portent le risque « Non spécifié par l'éditeur » (valeur bouche-trou).
- Les CVE sont celles **citées** par l'avis : le champ ne donne ni la gravité (CVSS) ni l'exploitation ;
  il faut croiser avec la NVD.
- Instantané : un avis peut être révisé après la collecte (voir `date_derniere_version`).

## Usages permis
- Veille et priorisation des correctifs pour la Librairie Wouri ; croisement avec l'inventaire du SI,
  la NVD et endoflife.date.
- Enseignement, recherche, entraînement ou évaluation de modèles d'extraction d'information (LLM compris).
- Rediffusion autorisée par la licence Etalab 2.0 **avec mention de la source** ; ne pas présenter le
  jeu comme une publication officielle du CERT-FR, ni comme exhaustif.

## Usages déconseillés
- Conclure qu'un produit absent du jeu est sûr.
- Décider d'une mise à jour sans relire l'avis original et le bulletin de l'éditeur.
