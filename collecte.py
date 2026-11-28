"""Collecte polie des avis du CERT-FR (page HTML + export JSON de chaque avis).

Règles respectées : robots.txt, User-Agent identifiable, délai entre requêtes,
Retry-After sur 429, reprise avec attente croissante sur 5xx / erreur réseau,
timeout, conservation du brut sur disque (cache) pour pouvoir rejouer hors ligne.
"""
import json
import logging
import random
import re
import time
from pathlib import Path
from urllib import robotparser
from urllib.parse import urljoin

import requests

BASE = "https://cert.cyber.gouv.fr"
LISTE = BASE + "/avis/page/{n}/"
RE_LIEN_AVIS = re.compile(r'href="(/avis/(CERTFR-\d{4}-AVI-\d+)/)"')

log = logging.getLogger("collecte")


class ClientPoli:
    def __init__(self, user_agent: str, delai: float = 2.0, essais: int = 4):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = user_agent
        self.delai = delai
        self.essais = essais
        self.dernier = 0.0
        self.stats = {"requetes": 0, "reponses_429": 0, "erreurs": 0, "refus_robots": 0}
        self.robots = robotparser.RobotFileParser(BASE + "/robots.txt")
        self.robots.read()
        # Crawl-delay éventuel du robots.txt : on prend le plus grand des deux
        cd = self.robots.crawl_delay(user_agent)
        if cd:
            self.delai = max(self.delai, float(cd))

    def _attendre(self):
        reste = self.delai - (time.monotonic() - self.dernier)
        if reste > 0:
            time.sleep(reste)

    def get(self, url: str) -> requests.Response:
        if not self.robots.can_fetch(self.s.headers["User-Agent"], url):
            self.stats["refus_robots"] += 1
            raise PermissionError(f"robots.txt interdit : {url}")
        for essai in range(1, self.essais + 1):
            self._attendre()
            self.dernier = time.monotonic()
            self.stats["requetes"] += 1
            try:
                r = self.s.get(url, timeout=20)
            except requests.RequestException as e:
                self.stats["erreurs"] += 1
                attente = 2 ** essai + random.random()
                log.warning("réseau %s (essai %d) : %s -> pause %.1fs", url, essai, e, attente)
                time.sleep(attente)
                continue
            if r.status_code == 429:
                self.stats["reponses_429"] += 1
                attente = int(r.headers.get("Retry-After", "30"))
                log.warning("429 sur %s -> Retry-After %ss", url, attente)
                time.sleep(attente)
                continue
            if r.status_code >= 500:
                self.stats["erreurs"] += 1
                attente = 2 ** essai + random.random()
                log.warning("%s sur %s -> pause %.1fs", r.status_code, url, attente)
                time.sleep(attente)
                continue
            r.raise_for_status()           # 4xx définitive -> exception journalisée par l'appelant
            r.encoding = "utf-8"           # le serveur n'annonce pas toujours le charset
            return r
        raise RuntimeError(f"échec après {self.essais} essais : {url}")


def lister_avis(client: ClientPoli, nombre: int, pages_max: int = 20) -> list:
    """Suit la pagination /avis/page/N/ jusqu'à avoir `nombre` références."""
    refs = []
    for n in range(1, pages_max + 1):           # borne de sécurité
        r = client.get(LISTE.format(n=n))
        trouves = [ref for _, ref in RE_LIEN_AVIS.findall(r.text)]
        nouveaux = [x for x in dict.fromkeys(trouves) if x not in refs]
        if not nouveaux:                          # condition d'arrêt explicite
            break
        refs.extend(nouveaux)
        log.info("page %d : %d avis (total %d)", n, len(nouveaux), len(refs))
        if len(refs) >= nombre:
            break
    return refs[:nombre]


def telecharger(client: ClientPoli, refs: list, dossier_brut: Path, rafraichir=False) -> list:
    """Enregistre <ref>.html et <ref>.json dans data/brut ; réutilise le cache sinon."""
    (dossier_brut / "html").mkdir(parents=True, exist_ok=True)
    (dossier_brut / "json").mkdir(parents=True, exist_ok=True)
    ok = []
    for ref in refs:
        url = urljoin(BASE, f"/avis/{ref}/")
        cibles = {"html": (url, dossier_brut / "html" / f"{ref}.html"),
                  "json": (url + "json/", dossier_brut / "json" / f"{ref}.json")}
        try:
            for nature, (u, chemin) in cibles.items():
                if chemin.exists() and not rafraichir:
                    continue
                r = client.get(u)
                if nature == "json":
                    json.loads(r.text)            # vérifie que c'est bien du JSON
                chemin.write_text(r.text, encoding="utf-8")
            ok.append(ref)
        except Exception as e:                    # un avis en échec n'arrête pas la collecte
            log.error("avis %s ignoré : %s", ref, e)
    return ok
