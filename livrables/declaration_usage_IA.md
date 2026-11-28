# Déclaration d'usage d'outils d'IA — Volet IA

**Outil utilisé** : Claude (Anthropic), assistant de programmation, le 28 novembre 2026.

## Demandes faites
1. Analyser le sujet du TP et l'archive du site, puis réaliser le volet IA approfondi
   (schéma Pydantic, collecte et extraction par règles de ≥ 50 avis CERT-FR, vérification de 15
   fiches, justesse par champ, analyse des échecs, fiche de jeu de données).
2. Rédiger les livrables du volet (rapport, fiche, carnet de bord) et un document d'explications
   pas à pas avec des questions probables de soutenance.

## Résultats conservés
- Code : `schema.py`, `collecte.py`, `extraction.py`, `evaluation.py`, `main.py`, `robustesse.py`
  (générés par l'IA, exécutés sur mon poste).
- Données : `data/avis.jsonl`, `data/observatoire.db`, brut dans `data/brut/` (produits par
  l'exécution réelle du code, pas par l'IA).
- Documents : rapport, fiche de jeu de données, carnet de bord, explications.docx.

## Vérifications effectuées
- Exécution réelle de la chaîne : 60 avis, 0 rejet, 126 requêtes, 0 réponse 429.
- Mesure automatique de la justesse contre l'export JSON officiel du CERT-FR ; le bug « produits
  à 0 % » a été détecté par cette mesure et corrigé.
- Cas CERTFR-2026-AVI-1621 vérifié sur la page : la CVE-2026-43600 est bien citée dans l'avis.
- Relance depuis une base vide (`--vider`) : résultats identiques.
- À compléter par moi : contrôle visuel des 15 fiches (colonne `controle_visuel_page` de
  `sorties/grille_verification_15.csv`) et relecture du code pour pouvoir l'expliquer et le modifier.

## Limites de l'usage
L'IA n'a pas eu accès à ma fiche personnelle (`fiche.env`) ; aucune donnée d'un autre étudiant
n'a été utilisée. Les chiffres du rapport proviennent des fichiers produits par le code.
