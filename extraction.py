"""Extraction PAR RÈGLES d'un avis CERT-FR à partir de sa page HTML.

Les règles s'appuient sur les titres de section (h2) et la table « Gestion du document ».
La lecture de l'export JSON officiel (lire_reference_json) sert UNIQUEMENT de vérité
terrain pour mesurer la justesse des règles : ce n'est pas la méthode d'extraction.
"""
import json
import re
from datetime import date
from typing import Optional

from bs4 import BeautifulSoup

MOIS = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
        "juillet": 7, "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
        "décembre": 12, "decembre": 12}
RE_DATE_FR = re.compile(r"(\d{1,2})(?:er)?\s+([a-zéèûô]+)\s+(\d{4})", re.I)
RE_CVE = re.compile(r"CVE-\d{4}-\d{4,}", re.I)


def date_fr(texte: str) -> Optional[date]:
    """« 27 novembre 2026 » ou « 1er mars 2026 » -> date(2026, 11, 27)."""
    m = RE_DATE_FR.search(texte or "")
    if not m or m.group(2).lower() not in MOIS:
        return None
    return date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1)))


def _h2(soup, libelle: str):
    """Trouve le <h2> dont le texte commence par `libelle` (insensible à la casse)."""
    for h in soup.find_all("h2"):
        if h.get_text(strip=True).lower().startswith(libelle.lower()):
            return h
    return None


def _contenu_section(h2) -> list:
    """Éléments frères qui suivent un <h2> jusqu'au <h2> suivant."""
    blocs = []
    for frere in h2.find_next_siblings():
        # on s'arrête au <h2> suivant, MÊME s'il est imbriqué dans un <div>
        # (c'est le cas des sections Résumé et Solutions : bug n°1 du carnet de bord)
        if frere.name == "h2" or frere.find("h2") is not None:
            break
        blocs.append(frere)
    return blocs


def _elements_liste(soup, libelle: str) -> list:
    """Règle : items <li> de la section ; sinon lignes de texte (<p>, <div>)."""
    h = _h2(soup, libelle)
    if h is None:
        return []
    items = []
    for bloc in _contenu_section(h):
        lis = bloc.find_all("li") if bloc.name != "li" else [bloc]
        if lis:
            items += [li.get_text(" ", strip=True) for li in lis]
        else:
            items += [t for t in bloc.get_text("\n", strip=True).split("\n") if t.strip()]
    return items


def _table_meta(soup) -> dict:
    meta = {}
    for tr in soup.select("div.meta-table tr"):
        th, td = tr.find("th"), tr.find("td")
        if th and td:
            meta[th.get_text(" ", strip=True)] = td.get_text(" ", strip=True)
    return meta


def extraire_depuis_html(html: str, url: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    meta = _table_meta(soup)

    # CVE : on cherche dans la Documentation ET dans le corps de l'avis (Résumé, Solutions…),
    # jamais dans l'en-tête/pied de page du site.
    article = soup.find("article") or soup
    cves = sorted({c.upper() for c in RE_CVE.findall(article.get_text(" "))})

    h_sol = _h2(soup, "Solution")
    correctif = None
    if h_sol is not None:
        correctif = " ".join(b.get_text(" ", strip=True) for b in _contenu_section(h_sol))

    return {
        "reference": meta.get("Référence", ""),
        "titre": meta.get("Titre", ""),
        "date_premiere_version": date_fr(meta.get("Date de la première version", "")),
        "date_derniere_version": date_fr(meta.get("Date de la dernière version", "")),
        "produits": _elements_liste(soup, "Systèmes affectés"),
        "risques": _elements_liste(soup, "Risque"),
        "cves": cves,
        "correctif": correctif,
        "url": url,
    }


# ---------------------------------------------------------------- vérité terrain (JSON)
def _section_markdown(md: str, titre: str) -> Optional[str]:
    m = re.search(rf"^##\s*{titre}[^\n]*\n(.*?)(?=^##\s|\Z)", md or "", re.S | re.M | re.I)
    if not m:
        return None
    texte = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", m.group(1))   # [texte](lien) -> texte
    texte = re.sub(r"[*_`#>]", "", texte)
    return texte.strip() or None


def lire_reference_json(texte_json: str, url: str) -> dict:
    d = json.loads(texte_json)
    produits = [a.get("description", "") for a in d.get("affected_systems", [])]
    if d.get("affected_systems_content"):
        produits += [l.lstrip("-* ").strip() for l in d["affected_systems_content"].splitlines()
                     if l.strip()]
    dates = sorted(r["revision_date"][:10] for r in d.get("revisions", []) if r.get("revision_date"))
    return {
        "reference": d.get("reference", ""),
        "titre": d.get("title", ""),
        "date_premiere_version": dates[0] if dates else None,
        "date_derniere_version": dates[-1] if dates else None,
        "produits": produits,
        "risques": [r.get("description", "") for r in d.get("risks", [])],
        "cves": [c.get("name", "") for c in d.get("cves", [])],
        "correctif": _section_markdown(d.get("content", ""), "Solution"),
        "url": url,
    }
