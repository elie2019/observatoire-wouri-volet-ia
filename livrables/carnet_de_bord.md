# Carnet de bord — Volet IA

| # | Étape | Erreur / constat | Cause | Correction |
|---|---|---|---|---|
| 1 | Installation | `ImportError: DLL load failed while importing _pydantic_core : une stratégie de contrôle d'application a bloqué ce fichier` | Windows bloque les DLL non signées (pydantic 2, lxml, python-docx) | Pydantic 1.10 en pur Python (`--no-binary pydantic`), code compatible v1/v2 ; parseur `html.parser` au lieu de `lxml` |
| 2 | Repérage | robots.txt lu : `/avis/` autorisé, pas de Crawl-delay | — | délai de politesse 2 s fixé dans `.env` |
| 3 | Repérage | Les accents s'affichent « Ã© » | `requests` suppose ISO-8859-1 quand le charset n'est pas annoncé | `r.encoding = "utf-8"` |
| 4 | Repérage | Chaque avis a un bouton « Json » | export officiel | utilisé comme **vérité terrain** pour mesurer la justesse, pas pour extraire |
| 5 | 1re exécution | `ModuleNotFoundError: No module named 'collecte'` | lancé avec `python -I` (mode isolé, n'ajoute pas le dossier du script) | lancer `python main.py` normalement |
| 6 | 1re exécution | `.env` ignoré | fichier écrit avec un BOM UTF-8 (`﻿USER_AGENT`) | lecture en `utf-8-sig` |
| 7 | Évaluation | **`produits` à 0/60** alors qu'aucun rejet Pydantic | « Résumé » et « Solutions » sont dans un `<div>` contenant leur `<h2>` : la règle ne s'arrêtait pas | s'arrêter aussi sur un frère qui contient un `<h2>` → 100 % |
| 8 | Évaluation | `cves` faux sur CERTFR-2026-AVI-1621 | CVE-2026-43600 citée dans Solutions (« activement exploitée ») mais absente de la liste JSON officielle | arbitrage manuel : la règle a raison, la vérité terrain est incomplète |
| 9 | Robustesse | pages d'archives 1300, 1600, 1795 sans avis | nombre de pages de la liste inférieur à prévu | 12 avis testés au lieu de 21 ; noté dans les limites |
| 11 | Outillage | `charset_normalizer` compilé installé → `import requests` échoue | DLL bloquée par la stratégie Windows | réinstallé en pur Python (`--no-binary charset_normalizer`) |
| 12 | Outillage | Chromium de Playwright : `BrowserType.launch: spawn UNKNOWN` | exécutable non signé bloqué | utiliser le navigateur signé du poste : `p.chromium.launch(channel="msedge")` |
| 13 | Outillage | Git for Windows : fenêtre « git.exe - Bad Image » | DLL de Git bloquée par la stratégie Windows | Git désinstallé ; dépôt à créer sur un poste autorisé (commandes dans le README) |
| 10 | Stockage | table `collectes` vidée par `--vider` | la base est supprimée à chaque test « base vide » | statistiques de la collecte en ligne gardées dans `logs/observatoire.log` |
