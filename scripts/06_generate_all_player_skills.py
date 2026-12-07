#!/usr/bin/env python3
"""
Step 1 (Full Player Skills):
  1. Parse db_tenacity.rdb -> data/states.json (tick intervals, state names/tooltips, fValue[20])
  2. Generate all 42 {{Arbre de compétence}} files -> output/personnages/arbres/
  3. Generate all 609 Modèle:Compétence/* files -> output/personnages/modeles/
     merging Client FR 2021 exact numbers + existing FR wiki effects + US wiki effects (post-2021 aware).
  4. Write output/personnages/MANIFEST.md summarizing everything generated.
"""

import json
import re
import struct
import unicodedata
from pathlib import Path

RDB_DIR = Path(__file__).resolve().parent.parent / "extracted/rdb"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OUT_ARBRES = Path(__file__).resolve().parent.parent / "output/personnages/arbres"
OUT_MODELES = Path(__file__).resolve().parent.parent / "output/personnages/modeles"
OUT_PAGES = Path(__file__).resolve().parent.parent / "output/personnages/pages"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("'", " ").replace("’", " ").replace("-", " ")
    return " ".join(s.split())


def safe_filename(name: str) -> str:
    # On Linux, ':' is valid and preserves exact MediaWiki titles (e.g. "Liens Sacrés : Armure Bestiale")
    return re.sub(r'[\\/*?"<>|]', "_", name).strip()


def fmt_time(cs: int) -> str:
    if cs <= 0:
        return "0s"
    sec = cs / 100.0
    if sec >= 3600 and sec % 3600 == 0:
        return f"{int(sec // 3600)}h"
    if sec >= 60 and sec % 60 == 0:
        return f"{int(sec // 60)}min"
    if sec == int(sec):
        return f"{int(sec)}s"
    return f"{sec:.1f}s"


def parse_tenacity_rdb(path: Path) -> dict[int, dict]:
    """
    Parse db_tenacity.rdb (552 bytes/record, MSVC default 8-byte alignment).
    """
    b = path.read_bytes()
    count = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    rec_sz = len(body) // count
    assert rec_sz == 552, f"Unexpected db_tenacity.rdb rec_sz={rec_sz}"

    # MSVC alignment for StateInfo (236 bytes) + StateInfoEx (316 bytes) = 552 bytes:
    # 0..12: id(i), name_id(i), tooltip_id(i)
    # 12..16: is_harmful(b) + 3x pad
    # 16..36: state_time_type(i), state_group(i), dup1(i), dup2(i), dup3(i)
    # 36..42: uf_avatar(b), uf_summon(b), uf_monster(b), pad(b), reiteration_count(h)
    # 42..44: 2x pad -> offset 44: base_effect_id(i), fire_interval(i), elemental_type(i),
    #         amplify_base(f), amplify_per_skl(f), add_damage_base(i), add_damage_per_skl(i), effect_type(i) -> offset 76
    # Wait: double fValue[20] needs 8-byte alignment -> offset 80 (4 bytes pad after 76)?
    # Let's check: 80 + 160 = 240, 240 + 316 = 556 (too big by 4).
    # So StateInfo is 236 bytes => double is at offset 76 (4-byte aligned, #pragma pack(4)!) -> 76 + 160 = 236!
    # 236 + 316 = 552!
    states = {}
    for i in range(count):
        rec = body[i * 552:(i + 1) * 552]
        sid, name_id, tooltip_id = struct.unpack_from("<3i", rec, 0)
        is_harmful = rec[12]
        base_effect_id, fire_interval_s, elemental_type = struct.unpack_from("<3i", rec, 44)
        amp_base, amp_per = struct.unpack_from("<2f", rec, 56)
        add_base, add_per = struct.unpack_from("<2i", rec, 64)
        effect_type = struct.unpack_from("<i", rec, 72)[0]
        fvalues = [round(v, 5) for v in struct.unpack_from("<20d", rec, 80)]
        icon_file = rec[244:500].split(b"\x00", 1)[0].decode("latin1", errors="replace")
        states[sid] = {
            "id": sid,
            "name_id": name_id,
            "tooltip_id": tooltip_id,
            "is_harmful": is_harmful,
            "base_effect_id": base_effect_id,
            "fire_interval_cs": fire_interval_s * 100,
            "elemental_type": elemental_type,
            "amp_base": amp_base,
            "amp_per": amp_per,
            "add_base": add_base,
            "add_per": add_per,
            "effect_type": effect_type,
            "fvalue": fvalues,
            "icon_file": icon_file,
        }
    return states


def parse_template_params(wikitext: str) -> dict[str, str]:
    params = {}
    for line in wikitext.splitlines():
        m = re.match(r"^\s*\|\s*([^=\|]+?)\s*=\s*(.*?)\s*$", line)
        if m:
            params[m.group(1).strip()] = m.group(2).strip()
    return params


TAG_RE = re.compile(r"<[^>]+>")


def clean_fr_tooltip(s: str) -> str:
    """Extract clean French human description from db_string_fr.rdb tooltip."""
    s = TAG_RE.sub("", s)
    if "#@detail@#" in s:
        s = s.split("#@detail@#", 1)[1]
    s = re.sub(r"#@[^#]+@#", " ", s)
    return " ".join(s.split()).strip()


def is_placeholder(s: str) -> bool:
    low = s.lower()
    return (
        not s.strip()
        or "description de la compétence" in low
        or "description de l'effet" in low
        or "<noinclude" in low
    )


# Comprehensive EN -> FR glossary for translating US wiki fx descriptions
EN_TO_FR_FX = [
    ("&nbsp;", " "),
    ("scaled [[damage]] per tick = [[M.Atk]] *", "Dégâts par tick = [[Att.Mag]] ×"),
    ("scaled [[damage]] per tick = [[P.Atk]] *", "Dégâts par tick = [[Att.Phys]] ×"),
    ("scaled [[damage]] = [[P.Atk]] *", "Dégâts = [[Att.Phys]] ×"),
    ("scaled [[damage]] = [[P.Atk]]*", "Dégâts = [[Att.Phys]] ×"),
    ("scaled [[damage]] = [[M.Atk]] *", "Dégâts = [[Att.Mag]] ×"),
    ("scaled [[damage]] = [[M.Atk]]*", "Dégâts = [[Att.Mag]] ×"),
    ("[[damage]] per tick = 5% * [[M.Atk]] +", "Dégâts par tick = 5% × [[Att.Mag]] +"),
    ("base [[damage]] per tick", "Dégâts de base par tick"),
    ("[[damage]] per tick", "Dégâts par tick"),
    ("base [[damage]] =", "Dégâts de base ="),
    ("base [[damage]]", "Dégâts de base"),
    ("fixed [[damage]]", "Dégâts fixes"),
    ("increase [[damage]] by", "Augmente les dégâts de"),
    ("reduce [[damage]] received by", "Réduit les dégâts subis de"),
    ("upkeep cost ([[MP]]) per tick", "Coût d'entretien (MP) par tick"),
    ("increase [[threat]] by", "Augmente la menace de"),
    ("decrease [[threat]] by", "Réduit la menace de"),
    ("[[spiracle]]s consumed", "Spiracles consommés"),
    ("target's [[P.Def]] decreases by", "Réduit la [[Déf.Phys]] de la cible de"),
    ("target's [[M.Def]] decreases by", "Réduit la [[Déf.Mag]] de la cible de"),
    ("target's [[P.Atk]] decreases by", "Réduit l'[[Att.Phys]] de la cible de"),
    ("target's [[M.Atk]] decreases by", "Réduit l'[[Att.Mag]] de la cible de"),
    ("target's [[MovSpd]] decreases by", "Réduit la vitesse de déplacement de la cible de"),
    ("target's [[AtkSpd]] decreases by", "Réduit la vitesse d'attaque de la cible de"),
    ("enemy's [[AtkSpd]] decreases by", "Réduit la vitesse d'attaque de l'ennemi de"),
    ("enemy's [[MovSpd]] decreases by", "Réduit la vitesse de déplacement de l'ennemi de"),
    ("target's [[HP]] increases by", "Augmente les [[HP]] de la cible de"),
    ("pet's [[MaxMP]] increases by", "Augmente les [[MP Max]] du familier de"),
    ("pet's [[MaxHP]] increases by", "Augmente les [[HP Max]] du familier de"),
    ("pet's [[P.Atk]] increases by", "Augmente l'[[Att.Phys]] du familier de"),
    ("pet's [[M.Atk]] increases by", "Augmente l'[[Att.Mag]] du familier de"),
    ("pet's [[P.Def]] increases by", "Augmente la [[Déf.Phys]] du familier de"),
    ("pet's [[M.Def]] increases by", "Augmente la [[Déf.Mag]] du familier de"),
    ("increase [[BlockPer]] by", "Augmente le taux de blocage de"),
    ("increase [[P.Atk]] by", "Augmente l'[[Att.Phys]] de"),
    ("increase [[M.Atk]] by", "Augmente l'[[Att.Mag]] de"),
    ("increase [[P.Def]] by", "Augmente la [[Déf.Phys]] de"),
    ("increase [[M.Def]] by", "Augmente la [[Déf.Mag]] de"),
    ("increase P.Def", "Augmente la [[Déf.Phys]] de"),
    ("increase M.Def", "Augmente la [[Déf.Mag]] de"),
    ("increase P.Atk", "Augmente l'[[Att.Phys]] de"),
    ("increase M.Atk", "Augmente l'[[Att.Mag]] de"),
    ("increase [[MaxHP]] by", "Augmente les [[HP Max]] de"),
    ("increase [[MaxMP]] by", "Augmente les [[MP Max]] de"),
    ("increase [[CritRatio]] by", "Augmente le taux critique de"),
    ("increase [[AtkSpd]] by", "Augmente la vitesse d'attaque de"),
    ("increase [[CastSpd]] by", "Augmente la vitesse d'incantation de"),
    ("increase [[MovSpd]] by", "Augmente la vitesse de déplacement de"),
    ("increase [[Accuracy]] by", "Augmente la précision de"),
    ("increase [[Evasion]] by", "Augmente l'esquive de"),
    ("duration target is immobile", "Durée d'immobilisation"),
    ("chance of stun", "Chances d'étourdissement"),
    ("chance of success", "Chances de réussite"),
    ("trap expiry time", "Durée du piège"),
    ("trigger range", "Portée de déclenchement"),
    ("cast time", "Temps d'incantation"),
    ("cool time", "Temps de recharge"),
    ("duration", "Durée"),
    ("physical damage", "Dégâts physiques"),
    ("magical damage", "Dégâts magiques"),
    ("[[damage]]", "Dégâts"),
    ("damage", "dégâts"),
    ("per tick", "par tick"),
    ("heal", "Soin"),
    ("requires shield", "Requiert un bouclier"),
    ("[[P.Atk]]", "[[Att.Phys]]"),
    ("[[M.Atk]]", "[[Att.Mag]]"),
    ("[[P.Def]]", "[[Déf.Phys]]"),
    ("[[M.Def]]", "[[Déf.Mag]]"),
    ("[[MaxHP]]", "[[HP Max]]"),
    ("[[MaxMP]]", "[[MP Max]]"),
    ("[[AtkSpd]]", "Vitesse d'attaque"),
    ("[[MovSpd]]", "Vitesse de déplacement"),
    ("[[CastSpd]]", "Vitesse d'incantation"),
    ("[[threat]]", "menace"),
]


def translate_fx_desc(text: str) -> str:
    out = " ".join(text.replace("&nbsp;", " ").replace("&amp;", "&").split())
    # Exact / high-priority US wiki phrases first
    exact_pairs = [
        ("apply creature [[Stats_&_Ability|stats]] at", "Applique les statistiques de créature à"),
        ("apply creature [[Stats_%26_Ability|stats]] at", "Applique les statistiques de créature à"),
        ("apply creature stats at", "Applique les statistiques de créature à"),
        ("2nd pet's autorecall timer", "Délai de rappel auto du 2e familier"),
        ("auto-recall timer for 2nd pet", "Délai de rappel auto du 2e familier"),
        ("[[Stats_%26_Ability#Atk.Spd|Atk.Spd]] & [[Stats_%26_Ability#Cast Spd|Cast Spd]]", "Vitesse d'attaque & Vitesse d'incantation"),
        ("[[Stats_%26_Ability#Max.HP|Max.HP]] increase = [[Stats_%26_Ability#Eva|Evasion]] *", "Augmentation [[HP Max]] = Esquive ×"),
        ("[[Stats_%26_Ability#Max.HP|Max.MP]] increase = [[Stats_%26_Ability#Eva|Evasion]] *", "Augmentation [[MP Max]] = Esquive ×"),
        ("[[Element|elem/non-elem]] resistance", "résistance élémentaire / non-élémentaire"),
        ("[[HP.Regen]]", "Régénération HP"),
        ("[[HP.Recov]]", "Récupération HP"),
        ("main-hand [[Att.Phys]]", "[[Att.Phys]] main principale"),
        ("off-hand [[Att.Phys]]", "[[Att.Phys]] main secondaire"),
        ("dual-wield Précision = Précision *", "Précision double arme = Précision ×"),
        ("General attacks:", "Attaques normales :"),
        ("[[Stats & Ability#Mov.Spd|Mov.Spd]]", "Vitesse de déplacement"),
        ("[[Stats & Ability#Str|Str]]", "Force"),
        ("[[Stats & Ability#Agi|Agi]]", "Agilité"),
        ("[[Stats & Ability#Int|Int]]", "Intelligence"),
        ("[[Stats & Ability#P.Acc|P.Acc]]", "Précision"),
        ("[[Stats & Ability#M.Acc|M.Acc]]", "Précision Magique"),
        ("[[Grace Sliver]] cost", "Coût en Éclat de Grâce"),
        ("caster's [[HP]] increase = [[damage]] *", "Gain de [[HP]] du lanceur = Dégâts ×"),
        ("caster's [[HP]] increase = Dégâts *", "Gain de [[HP]] du lanceur = Dégâts ×"),
        ("caster's [[MP]] decrease = (magic damage) *", "Perte de [[MP]] du lanceur = Dégâts magiques ×"),
        ("caster's [[MP]] decrease = (magic dégâts) *", "Perte de [[MP]] du lanceur = Dégâts magiques ×"),
        ("caster's [[MP]] decrease = [[damage]] *", "Perte de [[MP]] du lanceur = Dégâts ×"),
        ("caster's [[MP]] decrease = Dégâts *", "Perte de [[MP]] du lanceur = Dégâts ×"),
        ("caster's [[MP]] increase = [[damage]] *", "Gain de [[MP]] du lanceur = Dégâts ×"),
        ("caster's [[MP]] increase = Dégâts *", "Gain de [[MP]] du lanceur = Dégâts ×"),
        ("[[MP]] increase = Dégâts *", "Gain de [[MP]] = Dégâts ×"),
        ("[[MP]] increase = [[damage]] *", "Gain de [[MP]] = Dégâts ×"),
        ("[[HP]] increase per critical hit", "Gain de [[HP]] par coup critique"),
        ("[[HP]] increase par coup critique", "Gain de [[HP]] par coup critique"),
        ("base [[HP]] recovered", "[[HP]] de base restaurés"),
        ("base [[MP]] recovered", "[[MP]] de base restaurés"),
        ("scaled [[HP]] recovered = [[MaxHP]] *", "[[HP]] restaurés = [[HP Max]] ×"),
        ("scaled [[MP]] recovered = [[MaxMP]] *", "[[MP]] restaurés = [[MP Max]] ×"),
        ("init. [[damage]] (scaled) = [[P.Atk]] *", "Dégâts initiaux = [[Att.Phys]] ×"),
        ("targ.'s scaled [[HP]] inc.: [[M.Atk]]*", "Soin de la cible = [[Att.Mag]] ×"),
        ("caster & pet [[Str]] increases by", "Augmente la Force du lanceur et du familier de"),
        ("caster & pet [[Vit]] increases by", "Augmente la Vitalité du lanceur et du familier de"),
        ("ally's [[HP]] increases by", "Augmente les [[HP]] de l'allié de"),
        ("number of summoned [[pet]]s decreases by", "Réduit le nombre de familiers invoqués de"),
        ("number of summoned [[pet]]s reduced by", "Réduit le nombre de familiers invoqués de"),
        ("decrease number of summoned [[pet]]s by", "Réduit le nombre de familiers invoqués de"),
        ("number of summoned [[pet]]s", "le nombre de familiers invoqués"),
        ("caster's and target's [[M.Def]] decreases by", "Réduit la [[Déf.Mag]] du lanceur et de la cible de"),
        ("caster's et Réduit la [[Déf.Mag]] de la cible de", "Réduit la [[Déf.Mag]] du lanceur et de la cible de"),
        ("target's [[HP]] increase = 30% * [[M.Atk]] +", "Soin de la cible = 30% × [[Att.Mag]] +"),
        ("target's [[HP]] increase = 30%*[[M.Atk]] +", "Soin de la cible = 30% × [[Att.Mag]] +"),
        ("target's [[HP]] increase = 30% * [[Att.Mag]] +", "Soin de la cible = 30% × [[Att.Mag]] +"),
        ("target's [[HP]] increase = 30%*[[Att.Mag]] +", "Soin de la cible = 30% × [[Att.Mag]] +"),
        ("target's [[HP]] increase initially", "Soin initial de la cible"),
        ("target's [[HP]] increase per tick (base)", "Soin par tick de la cible (base)"),
        ("target's [[HP]] increase par tick (base)", "Soin par tick de la cible (base)"),
        ("target's [[HP]] increase per tick (scaled) = [[M.Atk]] *", "Soin par tick de la cible = [[Att.Mag]] ×"),
        ("target's [[HP]] increase par tick (scaled) = [[Att.Mag]] *", "Soin par tick de la cible = [[Att.Mag]] ×"),
        ("target's [[HP]] increase per tick = 30%*[[M.Atk]] +", "Soin par tick de la cible = 30% × [[Att.Mag]] +"),
        ("target's [[HP]] increase par tick = 30%*[[Att.Mag]] +", "Soin par tick de la cible = 30% × [[Att.Mag]] +"),
        ("target's [[HP]] increase per tick = 6% * [[M.Atk]] +", "Soin par tick de la cible = 6% × [[Att.Mag]] +"),
        ("target's [[HP]] increase par tick = 6% * [[Att.Mag]] +", "Soin par tick de la cible = 6% × [[Att.Mag]] +"),
        ("target's [[HP]] increase per tick = 6%*[[M.Atk]] +", "Soin par tick de la cible = 6% × [[Att.Mag]] +"),
        ("target's [[HP]] increase par tick = 6%*[[Att.Mag]] +", "Soin par tick de la cible = 6% × [[Att.Mag]] +"),
        ("target's [[HP]] recovered", "[[HP]] de la cible restaurés"),
        ("target's [[MP]] recovered", "[[MP]] de la cible restaurés"),
        ("target's base [[HP]] increase:", "Soin de base de la cible"),
        ("Targets HP increase = [[M.Atk]]*", "Soin de la cible = [[Att.Mag]] ×"),
        ("Targets HP increase = [[Att.Mag]]*", "Soin de la cible = [[Att.Mag]] ×"),
        ("party's [[HP]] increase per tick = 6%*[[M.Atk]] +", "Soin du groupe par tick = 6% × [[Att.Mag]] +"),
        ("party's [[HP]] increase par tick = 6%*[[Att.Mag]] +", "Soin du groupe par tick = 6% × [[Att.Mag]] +"),
        ("pet's [[HP]] increase = 30%*[[M.Atk]] +", "Soin du familier = 30% × [[Att.Mag]] +"),
        ("pet's [[HP]] increase = 30%*[[Att.Mag]] +", "Soin du familier = 30% × [[Att.Mag]] +"),
        ("pet's [[HP]] increase per tick", "Soin du familier par tick"),
        ("pet's [[HP]] increase par tick", "Soin du familier par tick"),
        ("ally's [[HP]] increase per tick", "Soin de l'allié par tick"),
        ("ally's [[HP]] increase par tick", "Soin de l'allié par tick"),
        ("[[damage]] = (pet's [[HP]]) *", "Dégâts = [[HP]] du familier ×"),
        ("Dégâts = (pet's [[HP]]) *", "Dégâts = [[HP]] du familier ×"),
        ("upkeep cost ([[HP]] & [[MP]]) per tick", "Coût d'entretien ([[HP]] & [[MP]]) par tick"),
        ("upkeep cost ([[HP]] & [[MP]]) par tick", "Coût d'entretien ([[HP]] & [[MP]]) par tick"),
        ("recalled pet's [[EXP]] rate increases by", "Augmente le gain d'[[EXP]] du familier rappelé de"),
        ("summoned pet's [[EXP]] rate increases by", "Augmente le gain d'[[EXP]] du familier invoqué de"),
        ("recalled Augmente [[EXP]] rate du familier de", "Augmente le gain d'[[EXP]] du familier rappelé de"),
        ("summoned Augmente [[EXP]] rate du familier de", "Augmente le gain d'[[EXP]] du familier invoqué de"),
        ("incoming (melee) [[damage]] reflected", "Dégâts de mêlée reçus renvoyés"),
        ("incoming (melee) Dégâts reflected", "Dégâts de mêlée reçus renvoyés"),
        ("incoming (physical) [[damage]] reflected", "Dégâts physiques reçus renvoyés"),
        ("incoming (physical) Dégâts reflected", "Dégâts physiques reçus renvoyés"),
        ("incoming [[damage]] transferred to pet", "Dégâts reçus transférés au familier"),
        ("incoming Dégâts transferred to pet", "Dégâts reçus transférés au familier"),
        ("magical [[damage]] reflected", "Dégâts magiques renvoyés"),
        ("magical Dégâts reflected", "Dégâts magiques renvoyés"),
        ("scaled magic [[damage]] = [[M.Atk]] *", "Dégâts magiques = [[Att.Mag]] ×"),
        ("scaled magic Dégâts = [[Att.Mag]] *", "Dégâts magiques = [[Att.Mag]] ×"),
        ("scaled physical [[damage]] = [[P.Atk]] *", "Dégâts physiques = [[Att.Phys]] ×"),
        ("scaled physical Dégâts = [[Att.Phys]] *", "Dégâts physiques = [[Att.Phys]] ×"),
        ("base magic [[damage]]", "Dégâts magiques de base"),
        ("base magic Dégâts", "Dégâts magiques de base"),
        ("base physical [[damage]]", "Dégâts physiques de base"),
        ("base physical Dégâts", "Dégâts physiques de base"),
        ("base [[damage]] per arrow =", "Dégâts de base par flèche ="),
        ("Dégâts de base per arrow =", "Dégâts de base par flèche ="),
        ("base [[damage]] per hit", "Dégâts de base par coup"),
        ("Dégâts de base per hit", "Dégâts de base par coup"),
        ("base [[damage]] per shot", "Dégâts de base par tir"),
        ("Dégâts de base per shot", "Dégâts de base par tir"),
        ("scaled [[damage]] per arrow = [[P.Atk]] *", "Dégâts par flèche = [[Att.Phys]] ×"),
        ("Dégâts per arrow = [[Att.Phys]] *", "Dégâts par flèche = [[Att.Phys]] ×"),
        ("scaled [[damage]] per hit = [[P.Atk]]*", "Dégâts par coup = [[Att.Phys]] ×"),
        ("Dégâts per hit = [[Att.Phys]]*", "Dégâts par coup = [[Att.Phys]] ×"),
        ("scaled [[damage]] per shot = [[P.Atk]]*", "Dégâts par tir = [[Att.Phys]] ×"),
        ("Dégâts per shot = [[Att.Phys]]*", "Dégâts par tir = [[Att.Phys]] ×"),
        ("base [[damage]] (to enemies only)", "Dégâts de base (ennemis uniquement)"),
        ("Dégâts de base (to enemies only)", "Dégâts de base (ennemis uniquement)"),
        ("scaled [[damage]] (to enemies only)", "Dégâts (ennemis uniquement)"),
        ("Dégâts (to enemies only)", "Dégâts (ennemis uniquement)"),
        ("Phys/Magic attacks: increase [[damage]] by", "Attaques phys./mag. : augmente les dégâts de"),
        ("Phys/Magic attacks: Augmente les dégâts de", "Attaques phys./mag. : augmente les dégâts de"),
        ("Possible increase in skill damage", "Augmentation des dégâts de compétence"),
        ("Possible increase in skill dégâts", "Augmentation des dégâts de compétence"),
        ("Bounces heal reduction", "Réduction du soin par rebond"),
        ("Bounces Soin reduction", "Réduction du soin par rebond"),
        ("Bounces", "Nombre de rebonds"),
        ("[[damage]] reduction", "Réduction des dégâts"),
        ("Dégâts reduction", "Réduction des dégâts"),
        ("cool time reduction", "Réduction du temps de recharge"),
        ("Temps de recharge reduction", "Réduction du temps de recharge"),
        ("cool time (seconds)", "Temps de recharge (secondes)"),
        ("Temps de recharge (seconds)", "Temps de recharge (secondes)"),
        ("cool down time", "Temps de recharge"),
        ("decrease [[Recast]] by", "Réduit le temps de recharge de"),
        ("removes a [[poison]] debuff below level", "Supprime un poison de niveau inférieur à"),
        ("recover [[HP]] by", "Restaure les [[HP]] de"),
        ("Increase MP regain by", "Augmente la régénération MP de"),
        ("Give [[MovSpd]] of", "Confère une vitesse de déplacement de"),
        ("Give Vitesse de déplacement of", "Confère une vitesse de déplacement de"),
        ("Move Speed Decrease", "Réduction de la vitesse de déplacement"),
        ("Accuracy Correction", "Correction de précision"),
        ("cannot move for", "Immobilisation pendant"),
        ("duration Archer is immobile", "Durée d'immobilisation de l'Archer"),
        ("Durée Archer is immobile", "Durée d'immobilisation de l'Archer"),
        ("duration ally is immobile", "Durée d'immobilisation de l'allié"),
        ("Durée ally is immobile", "Durée d'immobilisation de l'allié"),
        ("duration of [[silence]]", "Durée du silence"),
        ("Durée of [[silence]]", "Durée du silence"),
        ("duration of stun", "Durée d'étourdissement"),
        ("Durée of stun", "Durée d'étourdissement"),
        ("stun duration", "Durée d'étourdissement"),
        ("stun Durée", "Durée d'étourdissement"),
        ("Seal duration", "Durée du sceau"),
        ("Seal Durée", "Durée du sceau"),
        ("poison [[damage]] per tick", "Dégâts de poison par tick"),
        ("poison Dégâts par tick", "Dégâts de poison par tick"),
        ("Magic [[damage]]", "Dégâts magiques"),
        ("Magic Dégâts", "Dégâts magiques"),
        ("number of attacks", "Nombre d'attaques"),
        ("number of creature slots", "Nombre d'emplacements de créature"),
        ("number of spiracles created", "Nombre de spiracles créés"),
        ("reduce number of summoned [[pet]]s by", "Réduit le nombre de familiers invoqués de"),
        ("Réduit number of summoned [[pet]]s de", "Réduit le nombre de familiers invoqués de"),
        ("visible range", "Portée de détection"),
        ("dirk [[AtkSpd]]", "Vitesse d'attaque (dague)"),
        ("dirk Vitesse d'attaque", "Vitesse d'attaque (dague)"),
        ("sword [[AtkSpd]]", "Vitesse d'attaque (épée)"),
        ("sword Vitesse d'attaque", "Vitesse d'attaque (épée)"),
        ("chance of 2 hits", "Chances de 2 coups"),
        ("Chances de 2 hits", "Chances de 2 coups"),
        ("chance of two hits =", "Chances de 2 coups ="),
        ("Chances de two hits =", "Chances de 2 coups ="),
        ("chance of two hits", "Chances de 2 coups"),
        ("Chances de two hits", "Chances de 2 coups"),
        ("chance of [[MP]] recovery", "Chances de récupération de [[MP]]"),
        ("Chances de [[MP]] recovery", "Chances de récupération de [[MP]]"),
        ("chance of [[stun]]", "Chances d'étourdissement"),
        ("Chances de [[stun]]", "Chances d'étourdissement"),
        ("chance of disrupting cast", "Chances d'interrompre l'incantation"),
        ("Chances de disrupting cast", "Chances d'interrompre l'incantation"),
        ("chance of immobilizing each enemy", "Chances d'immobiliser chaque ennemi"),
        ("Chances de immobilizing each enemy", "Chances d'immobiliser chaque ennemi"),
        ("chance of poison [[DOT]]", "Chances d'empoisonnement ([[DOT]])"),
        ("Chances de poison [[DOT]]", "Chances d'empoisonnement ([[DOT]])"),
        ("chance to remove creature´s buffs", "Chances de dissiper les bienfaits de la créature"),
        ("Chances de remove creature´s buffs", "Chances de dissiper les bienfaits de la créature"),
        ("chance of slow effect", "Chances de ralentissement"),
        ("Chances de slow effect", "Chances de ralentissement"),
        ("increase caster & pet [[Str]] by", "Augmente la Force du lanceur et du familier de"),
        ("increase caster & pet [[Vit]] by", "Augmente la Vitalité du lanceur et du familier de"),
        ("Augmente caster & pet Force de", "Augmente la Force du lanceur et du familier de"),
        ("Augmente caster & pet Vitalité de", "Augmente la Vitalité du lanceur et du familier de"),
        ("increase ally's [[HP]] by", "Augmente les [[HP]] de l'allié de"),
        ("Augmente ally's [[HP]] de", "Augmente les [[HP]] de l'allié de"),
    ]
    for en, fr in exact_pairs:
        out = re.sub(re.escape(en), fr, out, flags=re.IGNORECASE)
    for en, fr in EN_TO_FR_FX:
        out = re.sub(re.escape(en), fr, out, flags=re.IGNORECASE)
    # Generic structural EN -> FR patterns for remaining tail phrases
    out = re.sub(r"\b(target|enemy)'s\s+(.+?)\s+decreases\s+by\b", r"Réduit \2 de la cible de", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(target|enemy)'s\s+(.+?)\s+increases\s+by\b", r"Augmente \2 de la cible de", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(?:pet|creature)'s\s+(.+?)\s+increases?\s+by\b", r"Augmente \1 du familier de", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(?:pet|creature)'s\s+(.+?)\s+decreases?\s+by\b", r"Réduit \1 du familier de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bincreases?\s+creature's\s+(.+?)\s+by\b", r"Augmente \1 de la créature de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bAugmente\s+creature's\s+(.+?)\s+de\b", r"Augmente \1 de la créature de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bcaster's\s+(.+?)\s+increases?\s+by\b", r"Augmente \1 du lanceur de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bcaster's\s+(.+?)\s+decreases?\s+by\b", r"Réduit \1 du lanceur de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bparty's\s+(.+?)\s+increases?\s+by\b", r"Augmente \1 du groupe de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bparty's\s+(.+?)\s+decreases?\s+by\b", r"Réduit \1 du groupe de", out, flags=re.IGNORECASE)
    out = re.sub(r"\btarget's\s+(.+?)\s+increases?\s+by\b", r"Augmente \1 de la cible de", out, flags=re.IGNORECASE)
    out = re.sub(r"\btarget's\s+(.+?)\s+decreas(?:es?|ed)\s+by\b", r"Réduit \1 de la cible de", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(.+?)\s+reduced\s+by\b", r"Réduit \1 de", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(.+?)\s+decreas(?:es?|ed)\s+by\b", r"Réduit \1 de", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(.+?)\s+increas(?:es?|ed)\s+by\b", r"Augmente \1 de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bincreases?\s+(.+?)\s+by\b", r"Augmente \1 de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bdecreases?\s+(.+?)\s+by\b", r"Réduit \1 de", out, flags=re.IGNORECASE)
    out = re.sub(r"\breduces?\s+(.+?)\s+by\b", r"Réduit \1 de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bcooldown\b", "Temps de recharge", out, flags=re.IGNORECASE)
    out = re.sub(r"\bpermanent menace increase\b", "Augmentation permanente de la menace", out, flags=re.IGNORECASE)
    out = re.sub(r"\btemporary menace increase\b", "Augmentation temporaire de la menace", out, flags=re.IGNORECASE)
    out = re.sub(r"\bDurée enemy is immobile\b", "Durée d'immobilisation", out, flags=re.IGNORECASE)
    out = re.sub(r"\btarget's\s+\[\[EXP\]\]\s+restored\b", "[[EXP]] de la cible restaurée", out, flags=re.IGNORECASE)
    out = re.sub(r"\btarget's\s+\[\[HP\]\]\s+and\s+\[\[MP\]\]\s+restored\b", "[[HP]] et [[MP]] de la cible restaurés", out, flags=re.IGNORECASE)
    out = re.sub(r"\bpush target back by\b", "Repousse la cible de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bchance (?:of|to)\b", "Chances de", out, flags=re.IGNORECASE)
    out = re.sub(r"\bscaled Dégâts\b", "Dégâts", out, flags=re.IGNORECASE)
    out = re.sub(r"\bper critical hit\b", "par coup critique", out, flags=re.IGNORECASE)
    out = re.sub(r"\bto caster\b", "au lanceur", out, flags=re.IGNORECASE)
    out = re.sub(r"\bMP regain\b", "Régénération MP", out, flags=re.IGNORECASE)
    out = re.sub(r"\[\[Stats(?:_| )(?:%26|&)(?:_| )Ability#P\.Atk\|P\.Atk\]\]", "[[Att.Phys]]", out, flags=re.IGNORECASE)
    out = re.sub(r"\[\[Stats(?:_| )(?:%26|&)(?:_| )Ability#M\.Atk\|M\.Atk\]\]", "[[Att.Mag]]", out, flags=re.IGNORECASE)
    out = re.sub(r"\[\[Stats(?:_| )(?:%26|&)(?:_| )Ability#Max\.HP\|Max\.HP\]\]", "[[HP Max]]", out, flags=re.IGNORECASE)
    out = re.sub(r"\[\[Stats(?:_| )(?:%26|&)(?:_| )Ability#Max\.HP\|Max\.MP\]\]", "[[MP Max]]", out, flags=re.IGNORECASE)
    out = re.sub(r"\[\[Stats(?:_| )(?:%26|&)(?:_| )Ability#Eva\|Evasion\]\]", "Esquive", out, flags=re.IGNORECASE)
    out = re.sub(r"\[\[Evasion\]\]", "Esquive", out, flags=re.IGNORECASE)
    out = re.sub(r"\[\[Str\]\]", "Force", out)
    out = re.sub(r"\[\[Vit\]\]", "Vitalité", out)
    out = re.sub(r"\[\[Int\]\]", "Intelligence", out)
    out = re.sub(r"\[\[Wis\]\]", "Sagesse", out)
    out = re.sub(r"\[\[Agi\]\]", "Agilité", out)
    out = re.sub(r"\[\[Dex\]\]", "Dextérité", out)
    out = re.sub(r"\bagility\b", "Agilité", out, flags=re.IGNORECASE)
    out = re.sub(r"\bdexterity\b", "Dextérité", out, flags=re.IGNORECASE)
    out = re.sub(r"\band\b", "et", out)
    out = re.sub(r"\[\[CriRatio\]\]", "taux critique", out, flags=re.IGNORECASE)
    out = re.sub(r"\[\[Acc\]\]", "Précision", out, flags=re.IGNORECASE)
    return " ".join(out.split()).strip()


EN_DESC_RE = re.compile(
    r"\b(requires|require|fires|target|caster|enemies|enemy|within|range|unable|deals|dealing|"
    r"increases|decreases|reduces|restores|recovers|absorbs|reflects|steals|drains|heals|grants|"
    r"gives|adds|removes|clears|consumes|consume|apply|applies|affects|affect|stuns|fears|sleeps|"
    r"blinds|slows|binds|roots|holds|pushes|pulls|knocks|strikes|slashes|shoots|summons|revives|"
    r"hides|hide|cloaked|common/uncommon/rare|estimates only|dual-wield|longbow|crossbow|2h axe|"
    r"1h |mace|dirk|spear|sword|shield|with a |to the |of the |for target|passif skill|"
    r"magic recovery|mp pots|scrolls|effective range|two hits|4 strikes|2 strikes|at once|"
    r"back 5m|lasting effects|base attack|basic attacks|use skills|make caster|also had|"
    r"a chance to|the target|your |area attack|need a pet|high rate|causes )\b",
    re.I,
)

FR_DESC_OVERRIDES = {
    "Apprivoisement": "Permet d'apprivoiser une créature à l'aide d'une carte vide correspondante.",
    "Chute de Rocher": "Sort de zone faisant tomber d'énormes rochers sur les ennemis proches, avec un taux élevé de coup critique.",
    "Enchantement d'Arme : Electricité": "Imprègne l'arme du lanceur du pouvoir de la foudre, augmentant son Agilité et son Esquive et donnant aux attaques une chance d'étourdir ou de ralentir la cible. Ne se cumule pas avec un autre enchantement d'arme.",
}


def is_english_desc(s: str) -> bool:
    return bool(s and EN_DESC_RE.search(s))


def strip_noinclude(s: str) -> str:
    if not s:
        return ""
    return re.sub(r"<noinclude>.*?</noinclude>", "", s, flags=re.I | re.S).strip()


def extract_fx_blocks(params: dict[str, str], translate: bool = False) -> tuple[list[dict], dict[str, str]]:
    """Extract fx1..fx6 incremental blocks and 0fx1..Nfx6 cumulative values, ignoring empty placeholders."""
    cum_params = {}
    for k, v in params.items():
        if re.match(r"^\d+fx[1-6]$", k):
            cv = strip_noinclude(v)
            if cv and not is_placeholder(cv):
                cum_params[k] = translate_fx_desc(cv) if (translate and k.startswith("0fx")) else cv

    inc_blocks = []
    for k in range(1, 7):
        desc = strip_noinclude(params.get(f"fx{k}desc", ""))
        magn = strip_noinclude(params.get(f"fx{k}magn", ""))
        plvl = strip_noinclude(params.get(f"fx{k}pLvl", ""))
        card = strip_noinclude(params.get(f"fx{k}card", ""))
        if is_placeholder(magn):
            magn = ""
        if is_placeholder(plvl):
            plvl = ""
        if is_placeholder(card):
            card = ""
        has_cum_vals = any(re.match(rf"^[1-9]\d*fx{k}$", ck) for ck in cum_params)
        # Skip dummy blocks with no actual numbers (e.g. fx1desc="Effet" with empty magn/pLvl/card and no 1fx1..Nfx1)
        if not any((magn, plvl, card)) and not has_cum_vals:
            continue
        if is_placeholder(desc):
            desc = ""
        inc_blocks.append({
            "idx": k,
            "desc": translate_fx_desc(desc) if translate else desc,
            "magn": magn,
            "pLvl": plvl,
            "card": card,
        })
    return inc_blocks, cum_params


# Exact stat bitmask from ContentStruct.h (StateInfo)
STAT_BITMASK_FR = {
    1 << 0: "Force",
    1 << 1: "Vitalité",
    1 << 2: "Dextérité",
    1 << 3: "Agilité",
    1 << 4: "Intelligence",
    1 << 5: "Sagesse",
    1 << 6: "Chance",
    1 << 7: "[[Att.Phys]]",
    1 << 8: "[[Att.Mag]]",
    1 << 9: "[[Déf.Phys]]",
    1 << 10: "[[Déf.Mag]]",
    1 << 11: "Vitesse d'attaque",
    1 << 12: "Vitesse d'incantation",
    1 << 13: "Vitesse de déplacement",
    1 << 14: "Précision",
    1 << 15: "Précision Magique",
    1 << 16: "Taux critique",
    1 << 17: "Taux de blocage",
    1 << 18: "Défense de blocage",
    1 << 19: "Esquive",
    1 << 20: "Résistance Magique",
    1 << 21: "[[HP Max]]",
    1 << 22: "[[MP Max]]",
    1 << 23: "SP Max",
    1 << 24: "Régénération HP",
    1 << 25: "Régénération MP",
    1 << 26: "Régénération SP",
    1 << 27: "Taux régénération HP",
    1 << 28: "Taux régénération MP",
    1 << 30: "Poids Max",
}


HIGH_STAT_BITMASK_FR = {
    1 << 1: "Résistance Feu",
    1 << 2: "Résistance Eau",
    1 << 3: "Résistance Vent",
    1 << 4: "Résistance Terre",
    1 << 5: "Résistance Lumière",
    1 << 6: "Résistance Ombre",
    1 << 8: "Portée d'attaque",
    1 << 9: "Blocage parfait",
    1 << 10: "Ignorance [[Déf.Phys]]",
    1 << 11: "Ignorance [[Déf.Mag]]",
    1 << 12: "Pénétration Physique",
    1 << 13: "Pénétration Magique",
    1 << 28: "Force Critique",
}


def decode_stat_mask(mask_val: float, high: bool = False) -> str:
    m = int(round(mask_val))
    if m <= 0:
        return ""
    table = HIGH_STAT_BITMASK_FR if high else STAT_BITMASK_FR
    names = [label for bit, label in table.items() if m & bit]
    return " / ".join(names)


def fmt_num(x: float) -> str:
    return str(int(round(x))) if abs(x - round(x)) < 1e-3 else f"{x:.2f}".rstrip("0").rstrip(".")


def infer_rdb_fx_blocks(skill: dict, state: dict | None, max_lv: int, states_by_id: dict | None = None) -> tuple[list[dict], dict[str, str]]:
    """
    Infer fx1..fx6 incremental blocks + 0fx1..Nfx6 cumulative values directly from
    db_skill.rdb (effect_type, var[0..19], delays) and db_tenacity.rdb (state fvalue[0..19]).
    """
    blocks: list[dict] = []
    cum: dict[str, str] = {}
    et = skill["effect_type"]
    v = skill["var"]

    def add_block(desc: str, lv1_val: float, per_lv: float, per_card: float = 0.0, is_pct: bool = False, unit: str = ""):
        idx = len(blocks) + 1
        if idx > 6:
            return
        suf = "%" if is_pct else unit
        magn_s = f"{fmt_num(lv1_val)}{suf}"
        plvl_s = f"{'+' if per_lv >= 0 else ''}{fmt_num(per_lv)}{suf}" if abs(per_lv) > 1e-6 else "+0"
        card_s = f"{'+' if per_card >= 0 else ''}{fmt_num(per_card)}{suf}" if abs(per_card) > 1e-6 else ""
        blocks.append({"idx": idx, "desc": desc, "magn": magn_s, "pLvl": plvl_s, "card": card_s})
        cum[f"0fx{idx}"] = desc
        for lv in range(1, max_lv + 1):
            val = lv1_val + per_lv * (lv - 1)
            cum[f"{lv}fx{idx}"] = f"{fmt_num(val)}{suf}"

    # 1. Passive parameter increase / amplify (3, 4, 10021, 10022) — slots (0, 3) = low mask, slot (6) = high FLAG_ET_* mask
    if et in (3, 4, 10021, 10022):
        for offset in (0, 3, 6):
            if offset + 2 >= len(v):
                break
            stat_name = decode_stat_mask(v[offset], high=(offset == 6))
            if stat_name and (abs(v[offset + 1]) > 1e-6 or abs(v[offset + 2]) > 1e-6):
                is_amp = et in (4, 10022) or (abs(v[offset + 1]) < 5 and abs(v[offset + 2]) < 2 and (v[offset + 1] != int(v[offset + 1]) or v[offset + 2] != int(v[offset + 2])))
                mult = 100.0 if is_amp else 1.0
                lv1 = (v[offset + 1] + v[offset + 2]) * mult
                plv = v[offset + 2] * mult
                verb = "Augmente" if lv1 >= 0 else "Réduit"
                add_block(f"{verb} {stat_name} de", abs(lv1), abs(plv), is_pct=is_amp)

    # 1b. Stat conversion passives (32301 = perso, 32302 = maître -> créature)
    # Slot A: low mask v[0] (v[1], v[2]) / high mask v[3] (v[4], v[5]), source v[12] / v[13]
    # Slot B: low mask v[6] (v[7], v[8]) / high mask v[9] (v[10], v[11]), source v[14] / v[15]
    elif et in (32301, 32302):
        HIGH_BITMASK_FR = {
            1 << 28: "Force Critique",
            1 << 10: "Précision",
        }
        pet_lbl = " de la créature" if et == 32302 else ""
        src_lbl_suf = " du maître" if et == 32302 else ""
        for dst_lo, b_lo, p_lo, dst_hi, b_hi, p_hi, src_lo, src_hi in (
            (0, 1, 2, 3, 4, 5, 12, 13),
            (6, 7, 8, 9, 10, 11, 14, 15),
        ):
            dst_name = decode_stat_mask(v[dst_lo])
            b_val, p_val = v[b_lo], v[p_lo]
            if not dst_name and v[dst_hi] > 0:
                dst_name = HIGH_BITMASK_FR.get(int(round(v[dst_hi])), "")
                b_val, p_val = v[b_hi], v[p_hi]
            src_name = decode_stat_mask(v[src_lo]) or HIGH_BITMASK_FR.get(int(round(v[src_hi])), "")
            if dst_name and (abs(b_val) > 1e-6 or abs(p_val) > 1e-6):
                lv1 = (b_val + p_val) * 100.0
                plv = p_val * 100.0
                if src_name:
                    desc = f"Augmente {dst_name}{pet_lbl} (% de {src_name}{src_lbl_suf})"
                else:
                    desc = f"Augmente {dst_name}{pet_lbl} de"
                add_block(desc, abs(lv1), abs(plv), is_pct=True)

    # 2. Weapon Mastery (10001)
    elif et == 10001 and (v[0] > 0 or v[1] > 0):
        add_block("Augmente l'[[Att.Phys]] de", v[0] + v[1], v[1])

    # 3. Physical / Magical Attack skills (exact C++ StructSkill.cpp formulas)
    elif (30001 <= et <= 30022) and (v[0] > 0 or v[1] > 0) and v[0] < 50:
        if et == 30006:
            c_amp, c_base = v[4], v[5]
        elif et in (30004,):
            c_amp, c_base = 0.0, 0.0
        else:
            c_amp, c_base = v[10], v[11]
        add_block("Dégâts = [[Att.Phys]] ×", (v[0] + v[1]) * 100.0, v[1] * 100.0, c_amp * 100.0, is_pct=True)
        if v[2] > 0 or v[3] > 0 or c_base > 0:
            add_block("Dégâts de base", v[2] + v[3], v[3], c_base)
        if et in (30009, 30016) and v[4] >= 2:
            add_block("Nombre de coups", v[4] + v[5], v[5])
        elif et == 30012 and v[7] >= 2:
            add_block("Nombre de coups", v[7] + v[8], v[8])
    elif et == 32021 and (v[0] > 0 or v[1] > 0) and v[0] < 50:
        add_block("Dégâts = [[Att.Phys]] ×", (v[0] + v[1]) * 100.0, v[1] * 100.0, v[2] * 100.0, is_pct=True)
        if v[3] > 0 or v[4] > 0:
            add_block("Dégâts de base", v[3] + v[4], v[4], v[5])
    elif (et in (231, 232, 235, 261, 262, 263, 271, 32022)) and (v[0] > 0 or v[1] > 0) and v[0] < 50:
        add_block("Dégâts = [[Att.Mag]] ×", (v[0] + v[1]) * 100.0, v[1] * 100.0, v[2] * 100.0, is_pct=True)
        if v[3] > 0 or v[4] > 0 or v[5] > 0:
            add_block("Dégâts de base", v[3] + v[4], v[4], v[5])
        if et in (232, 263) and v[6] >= 2:
            add_block("Nombre de coups", v[6] + v[7], v[7])
        if et == 235 and (v[6] > 0 or v[7] > 0):
            add_block("Drain de [[HP]] (% des dégâts)", (v[6] + v[7]) * 100.0, v[7] * 100.0, v[8] * 100.0, is_pct=True)
    elif et == 32062 and v[0] > 0:
        stat_lbl = "[[Att.Mag]]" if skill["is_spell_act"] else "[[Att.Phys]]"
        add_block(f"Dégâts = {stat_lbl} ×", v[0] * 100.0, v[1] * 100.0, v[2] * 100.0, is_pct=True)
        if v[3] > 0:
            add_block("Dégâts de base", v[3], 0.0)
        if v[4] > 0:
            add_block("Nombre de cibles", v[4], 0.0)
    elif et == 32251 and v[0] > 0:
        add_block("Dégâts = [[MP]] consommés ×", v[0] * 100.0, 0.0, v[6] * 100.0, is_pct=True)
        if v[14] > 0:
            add_block("MP consommés", v[14] * 100.0, 0.0, is_pct=True)
    elif et == 501:
        # Exact C++ HEALING_SKILL_FUNCTOR (StructSkill.cpp):
        #   M.Atk * (v[0] + v[1]*slv) + (v[2] + v[3]*slv + v[6]*enhance) + target.MaxHP * (v[4] + v[5]*slv + v[7]*enhance)
        if v[0] > 0 or v[1] > 0:
            add_block("Soin = [[Att.Mag]] ×", (v[0] + v[1]) * 100.0, v[1] * 100.0, 0.0, is_pct=True)
        if v[2] > 0 or v[3] > 0 or v[6] > 0:
            add_block("Soin de base", v[2] + v[3], v[3], v[6])
        if v[4] > 0 or v[5] > 0 or v[7] > 0:
            add_block("Soin = [[HP Max]] ×", (v[4] + v[5]) * 100.0, v[5] * 100.0, v[7] * 100.0, is_pct=True)
    elif et in (511, 512):
        if v[0] > 0 or v[1] > 0:
            add_block("Restauration [[HP]]", v[0] + v[1], v[1], v[4])
        if v[2] > 0 or v[3] > 0:
            add_block("Restauration [[MP]]", v[2] + v[3], v[3], v[5])
    elif et == 30501:
        if v[0] > 0 or v[1] > 0:
            add_block("[[HP]] restaurés", (v[0] + v[1]) * 100.0, v[1] * 100.0, is_pct=True)
        if v[2] > 0 or v[3] > 0:
            add_block("[[MP]] restaurés", (v[2] + v[3]) * 100.0, v[3] * 100.0, is_pct=True)
        if v[4] > 0 or v[5] > 0:
            add_block("[[EXP]] restaurée", (v[4] + v[5]) * 100.0, v[5] * 100.0, is_pct=True)
    elif et == 10032:
        if v[1] > 0:
            add_block("Augmente [[HP Max]] du familier de", v[1] * 100.0, v[1] * 100.0, is_pct=True)
        if v[3] > 0:
            add_block("Augmente [[MP Max]] du familier de", v[3] * 100.0, v[3] * 100.0, is_pct=True)
        if v[7] > 0:
            add_block("Augmente Régénération HP du familier de", v[7] * 100.0, v[7] * 100.0, is_pct=True)
    elif et == 32261:
        if v[0] > 0:
            add_block("Restauration [[HP]] de base", v[0], v[1])
        if v[2] > 0:
            add_block("Restauration [[HP Max]]", v[2] * 100.0, v[3] * 100.0, is_pct=True)
        if v[4] > 0:
            add_block("Restauration [[MP]] de base", v[4], v[5])
        if v[6] > 0:
            add_block("Restauration [[MP Max]]", v[6] * 100.0, v[7] * 100.0, is_pct=True)
    elif et in (32262, 32263) and v[7] > 0:
        add_block("Chances de charger un Spiracle", v[6] + v[7], v[7], is_pct=True)
    elif et == 32264 and v[1] > 0:
        add_block("Chances de ne pas consommer de Spiracle", v[0] + v[1], v[1], is_pct=True)
    elif et == 10013 and v[4] > 0:
        add_block("Réduction des dégâts reçus (Bêtes)", v[4] * 100.0, v[4] * 100.0, is_pct=True)
    elif et == 32292:
        for offset in (0, 3):
            st_n = decode_stat_mask(v[offset])
            if st_n and (abs(v[offset + 1]) > 1e-6 or abs(v[offset + 2]) > 1e-6):
                add_block(f"Augmente {st_n} de", (v[offset + 1] + v[offset + 2]) * 100.0, v[offset + 2] * 100.0, is_pct=True)

    # 4. Toggle Aura upkeep (701, 702)
    if et in (701, 702) and (v[0] > 0 or v[1] > 0):
        add_block("Coût d'entretien (MP) par tick", v[0] + v[1], v[1], v[2], unit=" MP")

    # 4b. Passive proc skills (10048..10058): proc chance (v[6] + v[7]*lv) & state duration (v[4] or v[5])
    if et in (10048, 10049, 10050, 10051, 10052, 10053, 10054, 10055, 10056, 10058):
        if v[6] > 0 or v[7] > 0:
            add_block("Chances de déclenchement", v[6] + v[7], v[7], is_pct=True)
        dur_s = v[4] if v[4] > 0 else v[5]
        if dur_s > 0:
            add_block("Durée de l'effet", dur_s, 0.0, unit="s")

    # 4c. State resistance / duration boost (32183)
    if et == 32183 and (abs(v[1]) > 1e-6 or abs(v[2]) > 1e-6):
        add_block("Effet par niveau", (v[1] + v[2]) * 100.0, v[2] * 100.0, is_pct=True)

    # 4d. Cooldown reduction passives (10063, 10064, 10065, 32281)
    if et in (10063, 10064, 10065, 32281):
        if v[4] < 0 or v[5] < 0:
            add_block("Réduction du temps de recharge", abs(v[4] + v[5]), abs(v[5]), unit="s")
        elif v[1] < 0 or v[2] < 0:
            is_pct = abs(v[1]) <= 1.0 and abs(v[2]) <= 1.0
            mult = 100.0 if is_pct else 1.0
            add_block("Réduction du temps de recharge", abs(v[1] + v[2]) * mult, abs(v[2]) * mult, is_pct=is_pct, unit="" if is_pct else "s")
        if 0 < v[10] <= 100:
            add_block("Chances de déclenchement", v[10], 0.0, is_pct=True)

    # 4e. Multi-target healing (32063: Chaîne de Soins, Soins Boomerang)
    if et == 32063 and (v[0] > 0 or v[1] > 0):
        add_block("Puissance du soin", (v[0] + v[1]) * 100.0, v[1] * 100.0, v[2] * 100.0, is_pct=True)
        if v[4] > 0:
            add_block("Nombre de cibles", v[4] + v[5], v[5])

    # 4f. Percentage reduction / threshold / vampire / stat conversion / passive boosts
    if et == 32171 and v[8] < 0:
        add_block("Réduction", abs(v[8]) * 100.0, 0.0, is_pct=True)
    if et == 32202:
        if v[2] > 0 or v[3] > 0:
            add_block("Bonus principal", (v[2] + v[3]) * 100.0, v[3] * 100.0, is_pct=True)
        elif v[4] > 0:
            add_block("Bonus principal", v[4] * 100.0, 0.0, is_pct=True)
    if et == 32211:
        if v[6] > 0 or v[7] > 0:
            add_block("Chances de déclenchement", v[6] + v[7], v[7], is_pct=True)
        if v[0] > 0:
            add_block("Drain de HP", v[0] * 100.0, 0.0, is_pct=True)
        if v[3] > 0:
            add_block("Drain de MP", v[3] * 100.0, 0.0, is_pct=True)
    if et in (32303, 32304):
        dst_s = decode_stat_mask(v[0])
        src_s = decode_stat_mask(v[12])
        if dst_s and (v[1] > 0 or v[2] > 0):
            lbl = f"Augmente {dst_s} (% de {src_s})" if src_s else f"Augmente {dst_s} de"
            add_block(lbl, (v[1] + v[2]) * 100.0, v[2] * 100.0, is_pct=True)
    if et == 32272:
        st_n = decode_stat_mask(v[0])
        if st_n and (v[1] > 0 or v[2] > 0):
            add_block(f"Augmente {st_n} de", (v[1] + v[2]) * 100.0, v[2] * 100.0, is_pct=True)
        if v[13] > 0:
            add_block("Régénération", v[13] * 100.0, 0.0, is_pct=True)
    if et == 32271:
        if v[13] > 0:
            add_block("Augmente la récupération de [[HP]] (objets) de", v[13] * 100.0, v[13] * 100.0, is_pct=True)
        if v[15] > 0:
            add_block("Augmente la récupération de [[MP]] (objets) de", v[15] * 100.0, v[15] * 100.0, is_pct=True)
    if et == 31001 and v[1] > 0:
        add_block("Bonus d'attaque", v[1] * 100.0, v[1] * 100.0, is_pct=True)
        if v[3] > 0:
            add_block("Bonus secondaire", v[3] * 100.0, v[3] * 100.0, is_pct=True)
    if et == 31003 and v[9] > 0:
        add_block("Vitesse d'incantation", v[9] * 100.0, v[9] * 100.0, is_pct=True)
    if et == 10071 and v[1] > 0:
        add_block("Bonus par niveau", v[1] * 100.0, v[1] * 100.0, is_pct=True)

    # 4g. Master-class "Renforcée" skill enhancers (32011): modifiers live in delay/cost/state fields (per skill level)
    if et == 32011:
        import math
        def clean_f(x):
            return 0.0 if (x is None or (isinstance(x, float) and math.isnan(x))) else float(x)

        cd_cs = clean_f(skill.get("delay_cooltime_cs")) + clean_f(skill.get("delay_cooltime_per_skl_cs"))
        if abs(cd_cs) > 1e-6:
            add_block("Temps de recharge", cd_cs / 100.0, cd_cs / 100.0, unit="s")
        ct_cs = clean_f(skill.get("delay_cast_cs")) + clean_f(skill.get("delay_cast_per_skl_cs"))
        if abs(ct_cs) > 1e-6:
            add_block("Temps d'incantation", ct_cs / 100.0, ct_cs / 100.0, unit="s")
        du_cs = clean_f(skill.get("state_second_cs")) + clean_f(skill.get("state_second_per_skl_cs"))
        if abs(du_cs) > 1e-6:
            add_block("Durée", du_cs / 100.0, du_cs / 100.0, unit="s")
        mp_mod = clean_f(skill.get("cost_mp")) + clean_f(skill.get("cost_mp_per_skl"))
        if abs(mp_mod) > 1e-6:
            add_block("Coût en [[MP]]", mp_mod, mp_mod, unit=" MP")
        slv_mod = clean_f(skill.get("state_level_base")) + clean_f(skill.get("state_level_per_skl"))
        if abs(slv_mod) > 1e-6:
            add_block("Niveau d'effet", slv_mod, slv_mod)
        # Additional var[] bonus if present
        for vi in (1, 4, 6, 7, 8):
            vv = clean_f(v[vi])
            if abs(vv) > 1e-6 and abs(vv) < 2.0:
                add_block("Bonus d'effet", vv * 100.0, vv * 100.0, is_pct=True)
            elif abs(vv) >= 2.0 and vi == 4:
                add_block("Durée supplémentaire", vv, vv, unit="s")
            elif abs(vv) >= 2.0 and vi == 7:
                add_block("Chances de déclenchement supplémentaires", vv, vv, is_pct=True)

    # 5. State effects from db_tenacity.rdb (direct state, dual-state 300..399 in v[0]/v[5], or proc state in v[0])
    target_states: list[tuple[dict, bool, str]] = []  # (state_obj, use_skill_slv, suffix_label)
    seen_sids: set[int] = set()
    if state:
        target_states.append((state, True, ""))
        seen_sids.add(state["id"])
    if states_by_id and 300 <= et <= 399:
        if v[5] > 100 and int(round(v[5])) in states_by_id and int(round(v[5])) not in seen_sids:
            sid5 = int(round(v[5]))
            target_states.append((states_by_id[sid5], True, " (lanceur)" if not state else ""))
            seen_sids.add(sid5)
        if v[0] > 100 and int(round(v[0])) in states_by_id and int(round(v[0])) not in seen_sids:
            sid0 = int(round(v[0]))
            lbl = " (cible)" if (not state and len(target_states) > 0) else ""
            target_states.append((states_by_id[sid0], True, lbl))
            seen_sids.add(sid0)
    elif not state and states_by_id and et in (10048, 10049, 10050, 10051, 10052, 10053, 10054, 10055, 10056, 10058, 32032) and v[0] > 0:
        st_proc = states_by_id.get(int(round(v[0])))
        if st_proc and st_proc["id"] not in seen_sids:
            target_states.append((st_proc, False, ""))
            seen_sids.add(st_proc["id"])

    # Expand proc-trigger states (effect_type 26, 36..39: e.g. Créature Eclair, Flèche Lente -> sub-state in fv[0])
    expanded_states: list[tuple[dict, bool, str]] = []
    for ts, use_slv, lbl in target_states:
        expanded_states.append((ts, use_slv, lbl))
        setype = ts["effect_type"]
        fv = ts["fvalue"]
        if states_by_id and setype in (26, 36, 37, 38, 39):
            if fv[6] > 0 or fv[7] > 0:
                add_block("Chances de déclenchement", fv[6] + fv[7], fv[7], is_pct=True)
            if fv[4] > 0:
                add_block("Durée de l'effet", fv[4], 0.0, unit="s")
            sub_id = int(round(fv[0]))
            if sub_id > 100 and sub_id in states_by_id and sub_id not in seen_sids:
                expanded_states.append((states_by_id[sub_id], use_slv, lbl))
                seen_sids.add(sub_id)
        elif setype == 73 and fv[3] > 0:
            add_block("Régénération HP", fv[3] * 100.0, 0.0, is_pct=True)
        elif setype == 64:
            # Exact C++ EF_HEAL_HPMP_PER (StructCreature.cpp):
            #   HP = (fv[0] + fv[1]*slv) * MaxHP, MP = (fv[3] + fv[4]*slv) * MaxMP per tick
            t_s = ts.get("fire_interval_cs", 0) // 100
            t_lbl = f" / {t_s}s" if t_s > 0 else " / tick"
            slv_b = skill["state_level_base"] if use_slv else 0
            slv_p = skill["state_level_per_skl"] if use_slv else (v[2] if (0 < v[2] <= 10) else 1.0)
            lv1_s = slv_b + slv_p
            if abs(fv[0]) > 1e-6 or abs(fv[1]) > 1e-6:
                add_block(f"Régénération [[HP Max]]{t_lbl}", (fv[0] + fv[1] * lv1_s) * 100.0, (fv[1] * slv_p) * 100.0, is_pct=True)
            if abs(fv[3]) > 1e-6 or abs(fv[4]) > 1e-6:
                add_block(f"Régénération [[MP Max]]{t_lbl}", (fv[3] + fv[4] * lv1_s) * 100.0, (fv[4] * slv_p) * 100.0, is_pct=True)
        elif setype == 21 and (fv[0] > 0 or fv[1] > 0):
            slv_b = skill["state_level_base"] if use_slv else 0
            slv_p = skill["state_level_per_skl"] if use_slv else 1.0
            slv_c = skill["state_level_per_enhance"] if use_slv else 0.0
            lv1_s = slv_b + slv_p
            # If fv[1] < 1 it's a ratio (0.15 -> 15%), if >= 1 it's already a percent per state level
            mult = 100.0 if (0 < fv[1] < 1) else 1.0
            add_block("Chances de double frappe", (fv[0] + fv[1] * lv1_s) * mult, (fv[1] * slv_p) * mult, (fv[1] * slv_c) * mult, is_pct=True)
        elif setype == 22 and (fv[0] > 0 or fv[1] > 0):
            slv_b = skill["state_level_base"] if use_slv else 0
            slv_p = skill["state_level_per_skl"] if use_slv else 1.0
            slv_c = skill["state_level_per_enhance"] if use_slv else 0.0
            lv1_s = slv_b + slv_p
            add_block("Dégâts supplémentaires", fv[0] + fv[1] * lv1_s, fv[1] * slv_p, fv[1] * slv_c)
        elif setype == 3071 and fv[2] > 0:
            st_n = decode_stat_mask(fv[12]) or "Dégâts"
            add_block(f"Augmente {st_n} de", fv[2] * 100.0, 0.0, is_pct=True)
        elif setype == 3062 and (fv[0] > 0 or fv[1] > 0):
            add_block("Multiplicateur d'attaque", (fv[0] + fv[1]) * 100.0, fv[1] * 100.0, is_pct=True)
        elif setype == 3111 and fv[3] > 0:
            add_block("Effet de survie / réduction", fv[3] * 100.0, 0.0, is_pct=True)
        elif setype == 3121 and fv[0] > 0:
            add_block("Bonus", fv[0], 0.0)
        elif setype == 46 and (fv[0] > 0 or fv[1] > 0 or fv[2] > 0 or fv[3] > 0):
            slv_b = skill["state_level_base"] if use_slv else 0
            slv_p = skill["state_level_per_skl"] if use_slv else 1.0
            slv_c = skill["state_level_per_enhance"] if use_slv else 0.0
            lv1_s = slv_b + slv_p
            base_r = fv[0] if (fv[0] > 0 or fv[1] > 0) else fv[2]
            per_r = fv[1] if (fv[0] > 0 or fv[1] > 0) else fv[3]
            add_block("Réduction des dégâts reçus", (base_r + per_r * lv1_s) * 100.0, (per_r * slv_p) * 100.0, (per_r * slv_c) * 100.0, is_pct=True)

    for target_state, use_skill_slv, lbl_suf in expanded_states:
        slv_base = skill["state_level_base"]
        slv_per = skill["state_level_per_skl"]
        slv_card = skill["state_level_per_enhance"]
        if not use_skill_slv:
            # Proc state: state level usually scales with skill level (v[2] or 1)
            slv_base = 0
            slv_per = v[2] if (0 < v[2] <= 10) else 1.0
            slv_card = 0.0

        # 5a. Periodic HoT / DoT (base_effect_id 11=HP HoT, 12=MP HoT, 1..10=DoT)
        beff = target_state.get("base_effect_id", 0)
        tick_s = target_state.get("fire_interval_cs", 0) // 100
        tick_lbl = f" / {tick_s}s" if tick_s > 0 else " / tick"
        if beff in (11, 12):
            res_lbl = "HP" if beff == 11 else "MP"
            ab, ap = target_state.get("amp_base", 0.0), target_state.get("amp_per", 0.0)
            db, dp = target_state.get("add_base", 0), target_state.get("add_per", 0)
            lv1_slv = slv_base + slv_per
            if abs(ab) > 1e-6 or abs(ap) > 1e-6:
                add_block(
                    f"Soin {res_lbl}{tick_lbl} ([[Att.Mag]] ×){lbl_suf}",
                    (ab + ap * lv1_slv) * 100.0,
                    (ap * slv_per) * 100.0,
                    (ap * slv_card) * 100.0,
                    is_pct=True,
                )
            if db != 0 or dp != 0:
                add_block(
                    f"Soin {res_lbl} fixe{tick_lbl}{lbl_suf}",
                    db + dp * lv1_slv,
                    dp * slv_per,
                    dp * slv_card,
                    unit=f" {res_lbl}",
                )
        elif 1 <= beff <= 10:
            ab, ap = target_state.get("amp_base", 0.0), target_state.get("amp_per", 0.0)
            db, dp = target_state.get("add_base", 0), target_state.get("add_per", 0)
            lv1_slv = slv_base + slv_per
            if abs(ab) > 1e-6 or abs(ap) > 1e-6:
                add_block(
                    f"Dégâts périodiques{tick_lbl} (×){lbl_suf}",
                    (ab + ap * lv1_slv) * 100.0,
                    (ap * slv_per) * 100.0,
                    (ap * slv_card) * 100.0,
                    is_pct=True,
                )
            if db != 0 or dp != 0:
                add_block(
                    f"Dégâts périodiques fixes{tick_lbl}{lbl_suf}",
                    db + dp * lv1_slv,
                    dp * slv_per,
                    dp * slv_card,
                )

        # 5b. Stat increase / amplify (STATE_PARAMETER_INCREASE=1, STATE_PARAMETER_AMPLIFY=2)
        if target_state["effect_type"] in (1, 2):
            is_amp = (target_state["effect_type"] == 2)
            mult = 100.0 if is_amp else 1.0
            fv = target_state["fvalue"]
            for offset in (0, 3, 6):
                stat_name = decode_stat_mask(fv[offset], high=(offset == 6))
                if not stat_name:
                    continue
                s_base = fv[offset + 1]
                s_inc = fv[offset + 2]
                if abs(s_base) < 1e-6 and abs(s_inc) < 1e-6:
                    continue
                lv1_slv = slv_base + slv_per
                lv1_val = (s_base + s_inc * lv1_slv) * mult
                per_lv_val = (s_inc * slv_per) * mult
                per_card_val = (s_inc * slv_card) * mult
                verb = "Augmente" if lv1_val >= 0 else "Réduit"
                add_block(f"{verb} {stat_name}{lbl_suf} de", abs(lv1_val), per_lv_val if lv1_val >= 0 else -per_lv_val, per_card_val if lv1_val >= 0 else -per_card_val, is_pct=is_amp)

    # 6. Duration / Cooldown / Cast time scaling or card bonus
    import math
    def safe_num(x):
        return float(x) if (x is not None and math.isfinite(float(x))) else 0.0

    dur_cs = safe_num(skill.get("state_second_cs"))
    dur_ps = safe_num(skill.get("state_second_per_skl_cs"))
    dur_pe = safe_num(skill.get("state_second_per_enhance_cs"))
    if dur_cs > 0 and (abs(dur_ps) > 1e-6 or abs(dur_pe) > 1e-6):
        idx = len(blocks) + 1
        if idx <= 6:
            d1 = fmt_time(dur_cs + dur_ps)
            dp = f"+{fmt_time(dur_ps)}" if dur_ps > 0 else "+0"
            dc = f"+{fmt_time(dur_pe)}" if dur_pe > 0 else ""
            blocks.append({"idx": idx, "desc": "Durée", "magn": d1, "pLvl": dp, "card": dc})

    cd_cs = safe_num(skill.get("delay_cooltime_cs"))
    cd_ps = safe_num(skill.get("delay_cooltime_per_skl_cs"))
    cd_me = safe_num(skill.get("delay_cooltime_mod_per_enhance"))
    if cd_cs > 0 and (abs(cd_ps) > 1e-6 or abs(cd_me) > 1e-5):
        idx = len(blocks) + 1
        if idx <= 6:
            c1 = fmt_time(cd_cs)
            cp = f"{cd_ps/100:+.1f}s" if abs(cd_ps) > 1e-6 else "+0"
            cc = f"{cd_me*100:+.1f}%" if abs(cd_me) > 1e-5 else ""
            blocks.append({"idx": idx, "desc": "Temps de recharge", "magn": c1, "pLvl": cp, "card": cc})

    return blocks, cum


def build_skill_tree_wikitext(job: dict, displays: dict, skill_by_id: dict, existing_params: dict[str, str]) -> str:
    grid = {}
    for row in displays.get(str(job["id"]), []):
        v = row["slot_v"]
        for col, sid in enumerate(row["skills"], start=1):
            if sid > 0 and sid in skill_by_id:
                grid[(col, v)] = skill_by_id[sid]["name_fr"]

    imagename = existing_params.get("IMAGENAME", f"{job['name_fr'].lower()}.png")
    job_change = existing_params.get("JOB CHANGE", str(job["job_depth"]))

    # Fallback JOB0..JOB3 chains for classes that didn't have them on the original FR wiki
    fallback_chains = {
        "Adepte": ["Adepte", "none", "none", "none"],
        "Mage": ["Adepte", "Mage", "none", "none"],
        "Elémentaliste": ["Adepte", "Mage", "Elémentaliste", "none"],
    }
    fb = fallback_chains.get(job["name_fr"])

    lines = [
        "{{Arbre de compétence",
        f"| NAME       = {job['name_fr']}",
        f"| IMAGENAME  = {imagename}",
    ]
    for idx in range(4):
        jk = f"JOB{idx}"
        val = existing_params.get(jk) or (fb[idx] if fb else "none")
        lines.append(f"| {jk}       = {val}")
    lines.append(f"| JOB CHANGE = {job_change}")
    for row_idx in range(1, 10):
        for col_idx in range(1, 6):
            val = grid.get((col_idx, row_idx), "")
            lines.append(f"| SKILL{col_idx}{row_idx}    = {val}")
    lines.append("}}")
    return "\n".join(lines) + "\n"


def build_skill_template(
    skill: dict,
    trees: dict,
    tree_to_job: dict[int, dict],
    skill_by_id: dict,
    states_by_id: dict,
    fr_existing: dict | None,
    us_existing: dict | None,
    all_sids: set[int] | None = None,
) -> tuple[str, str]:
    sid = skill["id"]
    match_sids = all_sids if all_sids else {sid}
    per_job: dict[str, list[dict]] = {}
    max_lv = 1
    jp_ratio = 1.0
    for tid, job in sorted(tree_to_job.items()):
        entries = trees.get(str(tid), [])
        jname = job["name_fr"]
        for e in entries:
            if e["skill_id"] in match_sids:
                per_job.setdefault(jname, []).append(e)
                if e["max_skill_lv"] > max_lv:
                    max_lv = e["max_skill_lv"]
                if e["jp_ratio"] > 0:
                    jp_ratio = e["jp_ratio"]

    if not per_job and "(Compétence aléatoire)" in skill["name_fr"]:
        max_lv = 3
    #   typeMagic: lumière, ombre, terre, eau, air, feu
    #   typeAttck: cac, distance, magie, piège, passif
    #   typeBenef: autobuff, toggle, ciblé
    elem_map = {0: "", 1: "feu", 2: "eau", 3: "air", 4: "terre", 5: "lumière", 6: "ombre"}
    type_magic = elem_map.get(skill["elemental"], "") if skill["is_spell_act"] else ""

    if not skill["is_active"]:
        type_attck = "passif"
    elif skill["effect_type"] in (381, 382, 384):
        type_attck = "piège"
    elif skill["is_harmful"]:
        if skill["is_spell_act"]:
            type_attck = "magie"
        elif skill["cast_range"] >= 60:
            type_attck = "distance"
        else:
            type_attck = "cac"
    else:
        type_attck = ""

    uf = skill["uf"]
    if skill["is_toggle"]:
        type_benef = "toggle"
    elif not skill["is_harmful"] and skill["is_active"]:
        if uf["self"] and not uf["party"] and not uf["neutral"]:
            type_benef = "autobuff"
        elif uf["party"] or uf["neutral"] or uf["guild"]:
            type_benef = "ciblé"
        else:
            type_benef = "autobuff" if uf["self"] else ""
    else:
        type_benef = ""

    state = states_by_id.get(skill["state_id"]) if skill["state_id"] > 0 else None
    tick_str = fmt_time(state["fire_interval_cs"]) if (state and state["fire_interval_cs"] >= 10) else ""

    # Determine desc: ALWAYS prefer clean French (manual override -> FR wiki desc if not English -> official FR client tooltip!)
    fr_tooltip_clean = clean_fr_tooltip(skill["tooltip_fr"])
    desc_note = ""
    if skill["name_fr"] in FR_DESC_OVERRIDES:
        desc_note = FR_DESC_OVERRIDES[skill["name_fr"]]
    elif (
        fr_existing
        and not is_placeholder(fr_existing["params"].get("desc", ""))
        and not is_english_desc(fr_existing["params"].get("desc", ""))
    ):
        desc_note = fr_existing["params"]["desc"]
    elif fr_tooltip_clean and not is_english_desc(fr_tooltip_clean):
        desc_note = fr_tooltip_clean
    elif skill["vf_shield_only"]:
        desc_note = "Requiert un bouclier"
    desc_note = " ".join(re.sub(r"<br\s*/?>", " ", desc_note, flags=re.I).split()).strip()

    # Determine effect source:
    # - Always prefer live 2026 RDB for C++-verified effect types (passives, physical/magic attacks, heals, spiracles, etc.)
    # - For other types (exotic buffs/traps/utility), use Wiki US unless it contains '?' placeholders and RDB has decoded blocks.
    # - Always sync any 'Temps de recharge' row with the live 2026 RDB delay_cooltime_cs and strip '?' placeholders.
    RDB_FIRST_EFFECT_TYPES = {
        3, 4, 10001, 10013, 10021, 10022, 10032,
        231, 232, 235, 261, 262, 263, 271,
        501, 511, 512, 701, 702,
        *range(30001, 30023),
        30501,
        32011, 32021, 32022, 32062, 32251,
        32261, 32262, 32263, 32264, 32292,
        32301, 32302, 32303, 32304,
    }
    fx_source = "rdb_only"
    inc_blocks, cum_params = [], {}
    rdb_blocks, rdb_cum = infer_rdb_fx_blocks(skill, state, max_lv, states_by_id=states_by_id)

    is_rdb_first_buff = (
        skill["effect_type"] in (301, 302, 311)
        and state is not None
        and state.get("effect_type") in (-1, 1, 2, 11, 12, 13, 14, 21, 22, 46)
    )
    if (skill["effect_type"] in RDB_FIRST_EFFECT_TYPES or is_rdb_first_buff) and rdb_blocks:
        inc_blocks, cum_params = rdb_blocks, rdb_cum
        fx_source = "rdb_inferred"

    if not inc_blocks and us_existing:
        us_blocks, us_cum = extract_fx_blocks(us_existing["params"], translate=True)
        us_has_q = any("?" in b["magn"] or "?" in b["pLvl"] or "?" in b["card"] for b in us_blocks)
        if us_blocks and not (us_has_q and rdb_blocks):
            inc_blocks, cum_params = us_blocks, us_cum
            fx_source = f"wiki_us_{us_existing['timestamp'][:10]}"
    if not inc_blocks and rdb_blocks:
        inc_blocks, cum_params = rdb_blocks, rdb_cum
        fx_source = "rdb_inferred"
    if not inc_blocks and fr_existing:
        inc_blocks, cum_params = extract_fx_blocks(fr_existing["params"], translate=True)
        if inc_blocks:
            fx_source = "wiki_fr"

    # Sanitize residual Wiki US artifacts: sync cast/cooldown/duration rows with 2026 RDB header and drop '?'/'nc'/'NA' cells
    if inc_blocks and not fx_source.startswith("rdb"):
        rdb_cast_str = fmt_time(skill["delay_cast_cs"])
        rdb_cd_str = fmt_time(skill["delay_cooltime_cs"])
        rdb_dur_cs = skill["state_second_cs"] + skill["state_second_per_skl_cs"]
        rdb_dur_str = fmt_time(rdb_dur_cs) if skill["state_second_cs"] > 0 else ""
        cleaned_blocks = []
        overwritten_descs = set()
        for b in inc_blocks:
            # Drop completely unknown rows where Lv1 itself is '?'
            if "?" in b["magn"]:
                continue
            if "?" in b["pLvl"] or b["pLvl"].strip().upper() in ("NA", "N/A"):
                b["pLvl"] = "+0"
            if "?" in b["card"] or b["card"].strip().lower() in ("nc", "na", "n/a"):
                b["card"] = ""
            if b["desc"].lower() == "temps d'incantation" and rdb_cast_str and not b["magn"].startswith("-"):
                b["magn"] = rdb_cast_str
                overwritten_descs.add(b["desc"].lower())
            if b["desc"].lower() in ("temps de recharge", "cooldown") and rdb_cd_str and not b["magn"].startswith("-"):
                b["magn"] = rdb_cd_str
                overwritten_descs.add(b["desc"].lower())
            if b["desc"].lower() == "durée" and rdb_dur_str and not b["magn"].startswith("-"):
                b["magn"] = rdb_dur_str
                b["pLvl"] = f"+{fmt_time(skill['state_second_per_skl_cs'])}" if skill["state_second_per_skl_cs"] > 0 else "+0"
                if skill["state_second_per_enhance_cs"] > 0:
                    b["card"] = f"+{fmt_time(skill['state_second_per_enhance_cs'])}"
                overwritten_descs.add(b["desc"].lower())
            cleaned_blocks.append(b)
        for new_idx, b in enumerate(cleaned_blocks, 1):
            b["idx"] = new_idx
        inc_blocks = cleaned_blocks
        # Remove '?' entries and stale cumulative columns for overwritten Durée/Recharge rows so Lua recomputes them cleanly
        drop_fx_indices = set()
        for k, v in list(cum_params.items()):
            m0 = re.match(r"^0fx([1-6])$", k)
            if m0 and v.strip().lower() in overwritten_descs:
                drop_fx_indices.add(m0.group(1))
        cum_params = {
            k: v
            for k, v in cum_params.items()
            if "?" not in v and not any(k.endswith(f"fx{di}") for di in drop_fx_indices)
        }

    mp_lv1 = skill["cost_mp"] + skill["cost_mp_per_skl"]
    mp_inc = skill["cost_mp_per_skl"]
    mp_card = skill["cost_mp_per_enhance"]

    lines = [
        "{{ {{{1}}} |{{{2|}}}|",
        f"|name = {skill['name_fr']}",
        f"|icon = [[Image:{skill['name_fr']}.png]]",
        "",
        f"|cast = {fmt_time(skill['delay_cast_cs'])}",
        f"|cool = {fmt_time(skill['delay_cooltime_cs'])}",
        f"|durn = {fmt_time(skill['state_second_cs'] + skill['state_second_per_skl_cs']) if skill['state_second_cs'] > 0 else ''}",
        "",
        f"|tick = {tick_str}",
        f"|rnge = {skill['cast_range'] if skill['cast_range'] > 0 else ''}",
        f"|desc = {desc_note}",
        "",
        f"|typeMagic = {type_magic}",
        f"|typeAttck = {type_attck}",
        f"|typeBenef = {type_benef}",
        "",
        "<!-- coût incrémental par utilisation (Client FR 2021-04-05) -->",
        f"|MPmagn  = {f'MP {mp_lv1}' if mp_lv1 > 0 else ''}",
        f"|MPpLvl  = {f'MP +{mp_inc}' if mp_inc > 0 else ''}",
        f"|MPcard  = {f'MP {mp_card:+d}' if mp_card != 0 else ''}",
        "",
        f"<!-- Source effets: {fx_source} | Tooltip FR: {skill['tooltip_fr'].replace(chr(10), ' ')} -->",
    ]

    if inc_blocks:
        lines.append("<!-- effets incrémentaux -->")
        for blk in inc_blocks:
            k = blk["idx"]
            lines.append(f"|fx{k}desc = {blk['desc']}")
            lines.append(f"|fx{k}magn = {blk['magn']}")
            lines.append(f"|fx{k}pLvl = {blk['pLvl']}")
            lines.append(f"|fx{k}card = {blk['card']}")
            lines.append("")

    lines.append("<!-- niveaux de compétence -->")
    for lv in range(1, max_lv + 1):
        lines.append(f"|{lv:2d}lv = {lv}")

    lines += ["", "<!-- coût en JP par niveau -->"]
    for lv in range(1, max_lv + 1):
        raw_jp = skill["need_jp"][lv - 1] if lv - 1 < len(skill["need_jp"]) else 0
        if raw_jp < 0:
            lines.append(f"|{lv:2d}jp = 1 PT")
        else:
            jp = int(round(raw_jp * jp_ratio))
            lines.append(f"|{lv:2d}jp = {jp}")

    if mp_lv1 > 0:
        lines += ["", "<!-- coût en MP par utilisation -->"]
        for lv in range(1, max_lv + 1):
            mp = skill["cost_mp"] + skill["cost_mp_per_skl"] * lv
            lines.append(f"|{lv:2d}mp = {mp}")

    if cum_params:
        # Ensure 0fx{k} matches fx{k}desc if present (fixes US wiki copy-paste typos)
        desc_by_idx = {blk["idx"]: blk["desc"] for blk in inc_blocks if blk["desc"]}
        for idx, dtext in desc_by_idx.items():
            if f"0fx{idx}" in cum_params:
                cum_params[f"0fx{idx}"] = dtext
        lines += ["", "<!-- effets cumulés par niveau -->"]
        for k in sorted(cum_params.keys(), key=lambda x: (int(x.split("fx")[1]), int(x.split("fx")[0]))):
            lines.append(f"|{k:>4s} = {cum_params[k]}")

    lines += ["", "<!-- prérequis par classe -->"]
    for jname, entries in per_job.items():
        entries_sorted = sorted(entries, key=lambda x: (x["min_skill_lv"], x["max_skill_lv"], x["job_lv"]))
        pre_parts = []
        first = entries_sorted[0]
        for pid, plv in zip(first["need_skill_id"], first["need_skill_lv"]):
            if pid > 0 and pid in skill_by_id:
                pre_parts.append(f"[[{skill_by_id[pid]['name_fr']}]] Lv{plv}")
        jkey = jname.replace(" ", "")
        lines.append(f"|preSkill.{jkey} = {', '.join(pre_parts)}")
        # Compute minimum job_lv per level (handles overlapping min_skill_lv..max_skill_lv ranges)
        jlv_by_lv: dict[int, int] = {}
        for e in entries_sorted:
            for lv in range(e["min_skill_lv"], e["max_skill_lv"] + 1):
                if lv not in jlv_by_lv or e["job_lv"] < jlv_by_lv[lv]:
                    jlv_by_lv[lv] = e["job_lv"]
        for lv in sorted(jlv_by_lv.keys()):
            lines.append(f"|{lv:2d}JLv.{jkey} = {jlv_by_lv[lv]}")
        lines.append("")

    lines += [
        "}}<noinclude>",
        "{{Compétence/présentation}}",
        "{{Compétence/format}}",
        "[[Catégorie:Skill data records]]",
        "</noinclude>",
    ]
    return "\n".join(lines) + "\n", fx_source


def main():
    OUT_ARBRES.mkdir(parents=True, exist_ok=True)
    OUT_MODELES.mkdir(parents=True, exist_ok=True)
    OUT_PAGES.mkdir(parents=True, exist_ok=True)

    print("1. Parsing db_tenacity.rdb...")
    states = parse_tenacity_rdb(RDB_DIR / "db_tenacity.rdb")
    (DATA_DIR / "states.json").write_text(json.dumps({str(k): v for k, v in states.items()}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"   Parsed {len(states)} states -> data/states.json")

    jobs = json.loads((DATA_DIR / "jobs.json").read_text(encoding="utf-8"))
    skills = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    trees = json.loads((DATA_DIR / "skilltrees.json").read_text(encoding="utf-8"))
    displays = json.loads((DATA_DIR / "skilltreedisplay.json").read_text(encoding="utf-8"))
    wiki_fr = json.loads((DATA_DIR / "wiki_fr_snapshot.json").read_text(encoding="utf-8"))
    wiki_us = json.loads((DATA_DIR / "wiki_us_snapshot.json").read_text(encoding="utf-8"))

    jobs_by_id = {j["id"]: j for j in jobs}
    skill_by_id = {s["id"]: s for s in skills}

    # Index FR/US wiki templates
    fr_tpls = {}
    for title, info in wiki_fr["skill_templates"].items():
        short = title.split("Modèle:Compétence/", 1)[-1]
        if short in ("présentation", "format", "doc") or short.endswith("/doc"):
            continue
        fr_tpls[norm(short)] = {"title": title, "timestamp": info["timestamp"], "params": parse_template_params(info["wikitext"])}

    us_tpls = {}
    for title, info in wiki_us["skill_templates"].items():
        short = title.split("Template:Skill/", 1)[-1]
        if short.endswith("/doc"):
            continue
        us_tpls[norm(short)] = {"title": title, "timestamp": info["timestamp"], "params": parse_template_params(info["wikitext"])}

    fr_class_pages = {norm(t): parse_template_params(info["wikitext"]) for t, info in wiki_fr["class_tree_pages"].items()}

    # 2. Generate all 42 class skill trees
    print("2. Generating all 42 {{Arbre de compétence}} files...")
    all_player_skill_ids = set()
    for j in sorted(jobs, key=lambda x: x["id"]):
        for row in displays.get(str(j["id"]), []):
            for sid in row["skills"]:
                if sid > 0 and sid in skill_by_id:
                    all_player_skill_ids.add(sid)
        existing_p = fr_class_pages.get(norm(j["name_fr"]), {})
        wt = build_skill_tree_wikitext(j, displays, skill_by_id, existing_p)
        (OUT_ARBRES / f"{safe_filename(j['name_fr'])}.wiki").write_text(wt, encoding="utf-8")
    print(f"   Generated {len(jobs)} class trees in {OUT_ARBRES}")

    # Build exact 1-to-1 map: player skill_tree_id (1..42) -> job dict (Jaccard=1.000)
    disp_sets = {
        int(jid_s): {sid for r in rows for sid in r["skills"] if sid > 0}
        for jid_s, rows in displays.items()
        if int(jid_s) in jobs_by_id
    }
    tree_to_job: dict[int, dict] = {}
    for tid_s, entries in trees.items():
        tid = int(tid_s)
        if tid > 42:
            continue
        tset = {e["skill_id"] for e in entries if e["skill_id"] > 0}
        best_jid = max(
            disp_sets.keys(),
            key=lambda jid: len(tset & disp_sets[jid]) / max(1, len(tset | disp_sets[jid])),
        )
        tree_to_job[tid] = jobs_by_id[best_jid]

    # Also include the 24 Master random PT passive skills ("(Compétence aléatoire)")
    for s in skills:
        if "(Compétence aléatoire)" in (s.get("name_fr") or ""):
            all_player_skill_ids.add(s["id"])

    # 3. Generate all unique player Modèle:Compétence/*
    print("3. Generating all unique player Modèle:Compétence/* files...")
    player_unique = {}
    sids_by_nfr: dict[str, set[int]] = {}
    for sid in sorted(all_player_skill_ids):
        s = skill_by_id[sid]
        if s["name_fr"]:
            nfr = norm(s["name_fr"])
            sids_by_nfr.setdefault(nfr, set()).add(sid)
            if nfr not in player_unique:
                player_unique[nfr] = s

    stats = {"wiki_fr": 0, "wiki_us": 0, "rdb_inferred": 0, "rdb_only": 0}
    manifest_rows = []
    for nfr, s in sorted(player_unique.items(), key=lambda kv: kv[1]["name_fr"]):
        fr_ex = fr_tpls.get(nfr)
        us_ex = us_tpls.get(norm(s["name_en"])) if s["name_en"] else None
        wt, fx_src = build_skill_template(s, trees, tree_to_job, skill_by_id, states, fr_ex, us_ex, all_sids=sids_by_nfr[nfr])
        fname = f"{safe_filename(s['name_fr'])}.wiki"
        (OUT_MODELES / fname).write_text(wt, encoding="utf-8")
        # Also generate standard main-namespace skill page (used when page doesn't exist yet on Wiki FR)
        main_page_wt = (
            "{{Compétence/contribuer}}\n\n"
            "{{Compétence/{{PAGENAME}}|skilltab}}\n\n"
            "{{Compétence/{{PAGENAME}}|skilldetails|{{PAGENAME}}}}\n\n"
            "[[Catégorie:Données des compétences]]\n"
        )
        (OUT_PAGES / fname).write_text(main_page_wt, encoding="utf-8")
        if fx_src.startswith("wiki_us"):
            stats["wiki_us"] += 1
        elif fx_src == "wiki_fr":
            stats["wiki_fr"] += 1
        elif fx_src == "rdb_inferred":
            stats["rdb_inferred"] += 1
        else:
            stats["rdb_only"] += 1
        status = "existant_maj" if fr_ex else "nouveau"
        manifest_rows.append((s["id"], s["name_fr"], s["name_en"], status, fx_src, fname))

    manifest_lines = [
        "# Manifeste — Compétences Personnages générées",
        "",
        f"- **42 arbres de classes** : `output/personnages/arbres/`",
        f"- **{len(manifest_rows)} modèles `Modèle:Compétence/*`** : `output/personnages/modeles/`",
        f"  - Effets `fx1..fx6` fusionnés depuis le **Wiki US (post-2021 / manquants FR)** : **{stats['wiki_us']}**",
        f"  - Effets `fx1..fx6` conservés depuis le **Wiki FR** : **{stats['wiki_fr']}**",
        f"  - Données **Client FR 2021 seul** (tooltip FR inclus en commentaire pour compléter `fx`) : **{stats['rdb_only']}**",
        "",
        "| ID | Modèle FR | Nom EN | Statut Wiki FR | Source effets | Fichier |",
        "|---:|---|---|---|---|---|",
    ]
    for r in manifest_rows:
        manifest_lines.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | `{r[5]}` |")
    (OUT_ARBRES.parent / "MANIFEST.md").write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")
    print(f"   Generated {len(manifest_rows)} skill templates: {stats}")


if __name__ == "__main__":
    main()
