"""Observatoire Wouri — Volet IA : avis CERT-FR -> données structurées et évaluées.

Usage :
    python main.py                 # collecte (cache réutilisé) + extraction + évaluation
    python main.py --vider         # repart d'une base vide (supprime la base SQLite et les JSONL)
    python main.py --rafraichir    # re-télécharge les pages même si elles sont en cache
    python main.py --hors-ligne    # aucune requête : travaille sur data/brut uniquement
    python main.py --nombre 80     # nombre d'avis visés (50 minimum demandés)
"""
import argparse
import json
import logging
import os
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from collecte import BASE, ClientPoli, lister_avis, telecharger
from evaluation import CHAMPS, echantillon, evaluer
from extraction import extraire_depuis_html, lire_reference_json
from schema import AvisCertFR, en_dict

ICI = Path(__file__).resolve().parent
DATA, SORTIE, LOGS = ICI / "data", ICI / "sorties", ICI / "logs"
BRUT = DATA / "brut"
BASE_SQLITE = DATA / "observatoire.db"


def charger_env(chemin=ICI / ".env"):
    """Lecteur .env minimal (CLE=valeur), sans dépendance externe."""
    if chemin.exists():
        for ligne in chemin.read_text(encoding="utf-8-sig").splitlines():
            if "=" in ligne and not ligne.lstrip().startswith("#"):
                k, v = ligne.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


SQL = """
CREATE TABLE IF NOT EXISTS avis(
  reference TEXT PRIMARY KEY, titre TEXT, date_premiere_version TEXT,
  date_derniere_version TEXT, correctif TEXT, url TEXT, date_collecte TEXT);
CREATE TABLE IF NOT EXISTS avis_produit(reference TEXT, produit TEXT);
CREATE TABLE IF NOT EXISTS avis_risque(reference TEXT, risque TEXT);
CREATE TABLE IF NOT EXISTS avis_cve(reference TEXT, cve TEXT);
CREATE TABLE IF NOT EXISTS rejets(reference TEXT, erreur TEXT, date_collecte TEXT);
CREATE TABLE IF NOT EXISTS collectes(debut TEXT, fin TEXT, avis_valides INTEGER,
  rejets INTEGER, requetes INTEGER, reponses_429 INTEGER, erreurs INTEGER);
"""


def stocker(con, avis: dict, date_collecte: str):
    r = avis["reference"]
    con.execute("INSERT OR REPLACE INTO avis VALUES (?,?,?,?,?,?,?)",
                (r, avis["titre"], avis["date_premiere_version"], avis["date_derniere_version"],
                 avis["correctif"], avis["url"], date_collecte))
    for table, col, cle in (("avis_produit", "produit", "produits"),
                            ("avis_risque", "risque", "risques"), ("avis_cve", "cve", "cves")):
        con.execute(f"DELETE FROM {table} WHERE reference=?", (r,))
        con.executemany(f"INSERT INTO {table}(reference,{col}) VALUES (?,?)",
                        [(r, x) for x in avis[cle]])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--nombre", type=int, default=60)
    p.add_argument("--vider", action="store_true")
    p.add_argument("--rafraichir", action="store_true")
    p.add_argument("--hors-ligne", action="store_true")
    a = p.parse_args()

    for d in (DATA, SORTIE, LOGS, BRUT):
        d.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s",
                        handlers=[logging.FileHandler(LOGS / "observatoire.log", encoding="utf-8"),
                                  logging.StreamHandler()])
    log = logging.getLogger("main")
    charger_env()
    ua = os.environ.get("USER_AGENT", "ObservatoireWouri/1.0 (+E0000; contact@example.org)")
    debut = datetime.now(timezone.utc).isoformat(timespec="seconds")

    if a.vider:
        for f in (BASE_SQLITE, DATA / "avis.jsonl", DATA / "rejets.jsonl"):
            f.unlink(missing_ok=True)
        log.info("base vidée")

    # 1. Collecte -------------------------------------------------------------
    stats = {"requetes": 0, "reponses_429": 0, "erreurs": 0}
    if a.hors_ligne:
        refs = sorted(f.stem for f in (BRUT / "html").glob("*.html"))[-a.nombre:]
    else:
        client = ClientPoli(ua, delai=float(os.environ.get("DELAI_SECONDES", "2")))
        refs = telecharger(client, lister_avis(client, a.nombre), BRUT, a.rafraichir)
        stats = client.stats
    log.info("%d avis disponibles en brut", len(refs))

    # 2. Extraction par règles + validation Pydantic + stockage ---------------
    con = sqlite3.connect(BASE_SQLITE)
    con.executescript(SQL)
    extraits, references, rejets = {}, {}, 0
    with open(DATA / "avis.jsonl", "w", encoding="utf-8") as fj, \
         open(DATA / "rejets.jsonl", "w", encoding="utf-8") as fr:
        for ref in refs:
            url = f"{BASE}/avis/{ref}/"
            brut = extraire_depuis_html((BRUT / "html" / f"{ref}.html").read_text(encoding="utf-8"), url)
            try:
                avis = en_dict(AvisCertFR(**brut))
            except Exception as e:                 # ValidationError -> rejet journalisé
                rejets += 1
                msg = str(e).replace("\n", " ")
                log.warning("rejet %s : %s", ref, msg)
                fr.write(json.dumps({"reference": ref, "erreur": msg, "brut": brut,
                                     "date_collecte": debut}, ensure_ascii=False, default=str) + "\n")
                con.execute("INSERT INTO rejets VALUES (?,?,?)", (ref, msg, debut))
                continue
            avis["date_collecte"] = debut
            fj.write(json.dumps(avis, ensure_ascii=False) + "\n")
            stocker(con, avis, debut)
            extraits[ref] = avis
            chemin_json = BRUT / "json" / f"{ref}.json"
            if chemin_json.exists():
                references[ref] = lire_reference_json(chemin_json.read_text(encoding="utf-8"), url)

    # 3. Évaluation ------------------------------------------------------------
    ech = echantillon(list(references), 15)
    tableau, echecs, n_ech, n_tous = evaluer(extraits, references, ech, SORTIE)
    with open(SORTIE / "echecs.jsonl", "w", encoding="utf-8") as f:
        for e in echecs:
            f.write(json.dumps(e, ensure_ascii=False, default=str) + "\n")

    fin = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con.execute("INSERT INTO collectes VALUES (?,?,?,?,?,?,?)",
                (debut, fin, len(extraits), rejets, stats["requetes"], stats["reponses_429"],
                 stats["erreurs"]))
    con.commit()

    # 4. Résumé console ------------------------------------------------------------
    dates = sorted(v["date_premiere_version"] for v in extraits.values())
    print("\n=== Résumé ===")
    print(f"Avis valides : {len(extraits)} | rejets : {rejets} | requêtes : {stats['requetes']} "
          f"| 429 : {stats['reponses_429']}")
    if dates:
        print(f"Période couverte (1re version) : {dates[0]} -> {dates[-1]}")
    print(f"Échantillon vérifié ({n_ech}) : {', '.join(ech)}")
    print(f"{'champ':24} {'échantillon':>12} {'tous (' + str(n_tous) + ')':>12}")
    for t in tableau:
        print(f"{t['champ']:24} {t['justesse_echantillon_%']:>11}% {t['justesse_tous_%']:>11}%")
    print("Échecs par champ :", dict(Counter(e["champ"] for e in echecs)))
    con.close()


if __name__ == "__main__":
    main()
