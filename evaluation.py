"""Mesure de la justesse champ par champ : extraction par règles vs vérité terrain.

Vérité terrain = export JSON officiel de chaque avis, contrôlé à l'œil sur la page
pour l'échantillon de 15 fiches (grille_verification_15.csv).
"""
import csv
import random
from difflib import SequenceMatcher

from schema import normaliser_texte

CHAMPS = ["reference", "titre", "date_premiere_version", "date_derniere_version",
          "produits", "risques", "cves", "correctif"]
SEUIL_CORRECTIF = 0.90   # textes libres : on tolère des différences de mise en forme


def _norm(v):
    if v is None:
        return None
    if isinstance(v, list):
        return sorted({normaliser_texte(x).lower() for x in v if normaliser_texte(x)})
    return normaliser_texte(str(v)).lower()


def comparer_champ(champ, extrait, attendu):
    """Renvoie (juste: bool, détail: str)."""
    a, b = _norm(extrait), _norm(attendu)
    if champ == "correctif":
        if not a and not b:
            return True, "absent des deux côtés"
        if not a or not b:
            return False, "correctif manquant d'un côté"
        ratio = SequenceMatcher(None, a, b).ratio()
        return ratio >= SEUIL_CORRECTIF, f"similarité {ratio:.2f}"
    if isinstance(b, list) or isinstance(a, list):
        a, b = a or [], b or []
        manquants, en_trop = sorted(set(b) - set(a)), sorted(set(a) - set(b))
        if not manquants and not en_trop:
            return True, f"{len(b)} élément(s) identiques"
        return False, f"manquants={manquants} en_trop={en_trop}"
    return a == b, "identique" if a == b else f"extrait={a!r} attendu={b!r}"


def echantillon(refs, n=15, graine=42):
    refs = sorted(refs)
    return sorted(random.Random(graine).sample(refs, min(n, len(refs))))


def evaluer(extraits: dict, references: dict, refs_echantillon: list, dossier_sortie):
    """extraits / references : {ref: dict}. Écrit la grille et renvoie les scores."""
    lignes, scores_ech, scores_tous, echecs = [], {c: 0 for c in CHAMPS}, {c: 0 for c in CHAMPS}, []
    communs = sorted(set(extraits) & set(references))
    for ref in communs:
        for champ in CHAMPS:
            juste, detail = comparer_champ(champ, extraits[ref].get(champ), references[ref].get(champ))
            scores_tous[champ] += juste
            if not juste:
                echecs.append({"reference": ref, "champ": champ, "detail": detail,
                               "extrait": extraits[ref].get(champ),
                               "attendu": references[ref].get(champ)})
            if ref in refs_echantillon:
                scores_ech[champ] += juste
                lignes.append({"reference": ref, "url": extraits[ref]["url"], "champ": champ,
                               "valeur_extraite": _court(extraits[ref].get(champ)),
                               "valeur_verite_terrain": _court(references[ref].get(champ)),
                               "verdict": "JUSTE" if juste else "FAUX", "detail": detail,
                               "controle_visuel_page": ""})
    with open(dossier_sortie / "grille_verification_15.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(lignes)

    n_ech, n_tous = len([r for r in refs_echantillon if r in communs]), len(communs)
    tableau = [{"champ": c,
                "justes_echantillon": f"{scores_ech[c]}/{n_ech}",
                "justesse_echantillon_%": round(100 * scores_ech[c] / n_ech, 1) if n_ech else 0,
                "justes_tous": f"{scores_tous[c]}/{n_tous}",
                "justesse_tous_%": round(100 * scores_tous[c] / n_tous, 1) if n_tous else 0}
               for c in CHAMPS]
    with open(dossier_sortie / "justesse_par_champ.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(tableau[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(tableau)
    return tableau, echecs, n_ech, n_tous


def _court(v, n=300):
    s = " | ".join(v) if isinstance(v, list) else ("" if v is None else str(v))
    return s if len(s) <= n else s[:n] + "…"
