"""Schéma Pydantic d'un avis de sécurité du CERT-FR (Volet IA).

Compatible Pydantic 1.10 et 2.x : seul le décorateur de validation change de nom.
"""
import re
from datetime import date
from typing import List, Optional

from pydantic import BaseModel

try:  # Pydantic 2
    from pydantic import field_validator as _validateur

    def valide(*champs):
        return _validateur(*champs)
except ImportError:  # Pydantic 1.10 (version pur Python, utilisée sur ce poste)
    from pydantic import validator as _validateur

    def valide(*champs):
        return _validateur(*champs, allow_reuse=True)


RE_REFERENCE = re.compile(r"^CERTFR-\d{4}-AVI-\d{3,5}$")
RE_CVE = re.compile(r"^CVE-\d{4}-\d{4,}$")


def normaliser_texte(s: str) -> str:
    """Espaces multiples, insécables et retours à la ligne -> un seul espace."""
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()


class AvisCertFR(BaseModel):
    # --- les 5 champs demandés par le sujet ---
    reference: str                      # ex. CERTFR-2026-AVI-1631
    produits: List[str]                 # section « Systèmes affectés »
    risques: List[str]                  # section « Risques »
    cves: List[str] = []                # identifiants CVE cités
    correctif: Optional[str] = None     # section « Solutions »
    # --- champs de contexte utiles à l'analyse ---
    titre: str
    date_premiere_version: date
    date_derniere_version: Optional[date] = None
    url: str

    @valide("reference")
    def reference_valide(cls, v):
        v = normaliser_texte(v)
        if not RE_REFERENCE.match(v):
            raise ValueError(f"référence mal formée : {v!r}")
        return v

    @valide("titre")
    def titre_non_vide(cls, v):
        v = normaliser_texte(v)
        if not v:
            raise ValueError("titre vide")
        return v

    @valide("produits", "risques")
    def liste_propre(cls, v):
        # nettoie, retire les vides et les doublons en gardant l'ordre
        vus, sortie = set(), []
        for x in v:
            x = normaliser_texte(x)
            if x and x not in vus:
                vus.add(x)
                sortie.append(x)
        return sortie

    @valide("produits")
    def au_moins_un_produit(cls, v):
        if not v:
            raise ValueError("aucun produit affecté extrait")
        return v

    @valide("cves")
    def cves_valides(cls, v):
        propres = sorted({normaliser_texte(x).upper() for x in v})
        mauvaises = [x for x in propres if not RE_CVE.match(x)]
        if mauvaises:
            raise ValueError(f"CVE mal formées : {mauvaises}")
        return propres

    @valide("correctif")
    def correctif_propre(cls, v):
        v = normaliser_texte(v) if v else None
        return v or None


def en_dict(modele: BaseModel) -> dict:
    """model_dump() en v2, dict() en v1, dates en texte ISO."""
    d = modele.model_dump() if hasattr(modele, "model_dump") else modele.dict()
    for k, val in d.items():
        if isinstance(val, date):
            d[k] = val.isoformat()
    return d
