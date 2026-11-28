"""Test de robustesse : les mêmes règles sur des avis ANCIENS (format potentiellement différent).

Les 60 avis principaux couvrent une seule semaine : un score de 100 % ne prouve pas que les
règles tiennent sur l'historique. On prend 3 avis sur plusieurs pages réparties dans les archives.
    python robustesse.py
Sorties : sorties/robustesse_justesse.csv, sorties/robustesse_echecs.jsonl
"""
import csv
import json
import logging
import os
from collections import Counter
from pathlib import Path

from collecte import BASE, LISTE, RE_LIEN_AVIS, ClientPoli, telecharger
from evaluation import CHAMPS, comparer_champ
from extraction import extraire_depuis_html, lire_reference_json
from main import charger_env
from schema import AvisCertFR, en_dict

ICI = Path(__file__).resolve().parent
BRUT = ICI / "data" / "brut_robustesse"
SORTIE = ICI / "sorties"
PAGES = [150, 400, 700, 1000, 1300, 1600, 1795]   # du plus récent au plus ancien


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    charger_env()
    client = ClientPoli(os.environ.get("USER_AGENT", "ObservatoireWouri/1.0"),
                        delai=float(os.environ.get("DELAI_SECONDES", "2")))
    refs_fichier = BRUT / "refs.json"
    if refs_fichier.exists():
        refs = json.loads(refs_fichier.read_text(encoding="utf-8"))
    else:
        refs = []
        for n in PAGES:
            trouves = list(dict.fromkeys(ref for _, ref in RE_LIEN_AVIS.findall(client.get(LISTE.format(n=n)).text)))
            refs += trouves[:3]
        BRUT.mkdir(parents=True, exist_ok=True)
        refs_fichier.write_text(json.dumps(refs), encoding="utf-8")
    refs = telecharger(client, refs, BRUT)

    justes, total, echecs, rejets = Counter(), 0, [], []
    for ref in refs:
        url = f"{BASE}/avis/{ref}/"
        brut = extraire_depuis_html((BRUT / "html" / f"{ref}.html").read_text(encoding="utf-8"), url)
        attendu = lire_reference_json((BRUT / "json" / f"{ref}.json").read_text(encoding="utf-8"), url)
        try:
            extrait = en_dict(AvisCertFR(**brut))
        except Exception as e:
            rejets.append({"reference": ref, "erreur": str(e).replace("\n", " ")})
            continue
        total += 1
        for c in CHAMPS:
            ok, detail = comparer_champ(c, extrait.get(c), attendu.get(c))
            justes[c] += ok
            if not ok:
                echecs.append({"reference": ref, "champ": c, "detail": detail})

    with open(SORTIE / "robustesse_justesse.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["champ", "justes", "justesse_%"])
        for c in CHAMPS:
            w.writerow([c, f"{justes[c]}/{total}", round(100 * justes[c] / total, 1) if total else 0])
    with open(SORTIE / "robustesse_echecs.jsonl", "w", encoding="utf-8") as f:
        for e in echecs + [dict(r, champ="REJET") for r in rejets]:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    print(f"Avis anciens testés : {len(refs)} | validés : {total} | rejetés : {len(rejets)} "
          f"| requêtes : {client.stats['requetes']}")
    for c in CHAMPS:
        print(f"  {c:24} {justes[c]}/{total}")
    for r in rejets:
        print("  REJET", r["reference"], r["erreur"][:200])


if __name__ == "__main__":
    main()
