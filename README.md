# Observatoire du SI de la Librairie Wouri — Volet IA (version approfondie IABD)

Transformer les **avis de sécurité du CERT-FR** (pages Web) en **données structurées, validées et
évaluées** : schéma Pydantic, extraction par règles d'au moins 50 avis, vérification de 15 fiches,
justesse par champ, analyse des échecs et fiche de jeu de données.

## Arborescence
| Fichier | Rôle |
|---|---|
| `schema.py` | Modèle Pydantic `AvisCertFR` (référence, produits, risques, CVE, correctif + titre, dates, url) |
| `collecte.py` | Client HTTP poli : robots.txt, User-Agent, délai 2 s, Retry-After (429), reprises 5xx, cache brut |
| `extraction.py` | Règles d'extraction HTML (BeautifulSoup) + lecture de l'export JSON officiel (vérité terrain) |
| `evaluation.py` | Comparaison champ par champ, échantillon de 15 fiches, justesse |
| `main.py` | Chaîne complète : collecte → extraction → validation → JSONL + SQLite → évaluation |
| `robustesse.py` | Mêmes règles sur des avis anciens (2016-2026) |
| `data/avis.jsonl`, `data/rejets.jsonl` | Avis validés / rejets Pydantic journalisés |
| `data/observatoire.db` | Base SQLite (tables `avis`, `avis_produit`, `avis_risque`, `avis_cve`, `rejets`, `collectes`) |
| `data/brut/` | Pages HTML et exports JSON bruts (conservés pour rejouer hors ligne) |
| `sorties/` | `grille_verification_15.csv`, `justesse_par_champ.csv`, `echecs.jsonl`, résultats de robustesse |
| `livrables/` | Rapport du volet IA, fiche de jeu de données, carnet de bord, déclaration d'usage de l'IA |

## Installation (Windows)
```
python -m pip install -r requirements.txt
copy .env.example .env      (puis mettre son matricule dans USER_AGENT)
```
> Sur ce poste, une stratégie de contrôle des applications bloque les DLL compilées
> (`pydantic_core`, `lxml`). On utilise donc Pydantic 1.10 en **pur Python**
> (`pip install "pydantic==1.10.21" --no-binary pydantic`) et le parseur `html.parser`.
> Le code est compatible Pydantic 1.10 et 2.x.

## Lancement
```
python main.py --vider              # repart d'une base vide, collecte 60 avis, évalue
python main.py --vider --hors-ligne # même chose sans réseau, depuis data/brut
python robustesse.py                # test sur avis anciens
```

## Requêtes SQL utiles
```sql
SELECT risque, COUNT(*) n FROM avis_risque GROUP BY risque ORDER BY n DESC;
SELECT a.reference, a.titre FROM avis a JOIN avis_cve c USING(reference) WHERE c.cve='CVE-2026-43600';
```

## Notes
- Source : CERT-FR (cert.cyber.gouv.fr), Licence Ouverte Etalab 2.0 — citer la source.
- `.env` est exclu par `.gitignore`. Git n'est pas installé sur le poste de développement :
  le dépôt se crée avec `git init && git add . && git commit -m "Volet IA"`.
