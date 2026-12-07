# Rappelz Wiki FR — Mise à jour des compétences

Outils Python et fichiers wikitexte générés pour mettre à jour, compléter et nettoyer l'ensemble des **compétences de personnages** et **compétences de créatures (familiers)** sur le [Wiki Rappelz France (Fandom)](https://rappelzfrance.fandom.com/fr/wiki/Wiki_Rappelz_France).

Les données sont croisées à partir de trois sources :
1. **Client officiel FR (avril 2021)** : noms officiels français, descriptions, coûts MP/JP/PT, temps d'incantation/recharge, arbres de compétences (`db_skill.rdb`, `db_skilltree.rdb`, `db_skilltreedisplay.rdb`, `db_tenacity.rdb`, `db_job.rdb`, `db_string_fr.rdb`, `db_string_en.rdb`).
2. **Wiki US ([Rappelz Wiki](https://rappelz.fandom.com/wiki/Rappelz_Wiki))** : récupération des effets chiffrés et équilibrages post-2021 (traduits en français).
3. **Wiki FR existant** : préservation des descriptions manuelles et harmonisation sur les modèles historiques (`Modèle:Compétence/*`, `{{Arbre de compétence}}`, `{{Compétence Familier 4col/5col}}`, `Modèle:Skilltype`).

---

## Bilan de la mise à jour

| Indicateur | Avant | Après |
| :--- | ---: | ---: |
| Arbres de classes complets (`{{Arbre de compétence}}`) | 31 / 42 | **42 / 42** |
| Modèles personnages (`Modèle:Compétence/*`) présents | 321 / 609 | **609 / 609** (dont 513 avec tableaux `fx` complets) |
| Pages principales de compétences personnages | ~320 / 609 | **609 / 609** |
| Compétences de créatures générées (`4col` / `5col`) | 222 alignées | **672 fiches** (1 210 pages sur le wiki) |
| Icônes de type (`SkillType*.png`) | 6 / 14 | **14 / 14** |
| Doublons / doubles préfixes / anciens modèles anglais | > 170 | **Nettoyés** (`0` doublon, `0` double préfixe) |

---

## Structure du dépôt

```text
.
├── PLAN_MISE_A_JOUR_WIKI_COMPETENCES.md   # Plan détaillé du projet
├── scripts/
│   ├── 01_extract_data_index.py           # Déchiffre data.000 et extrait les .rdb du client FR
│   ├── 02_parse_rdb.py                    # Parse les .rdb en JSON structuré (data/*.json)
│   ├── 03_fetch_wikis.py                  # Snapshot API MediaWiki des Wikis FR et US
│   ├── 04_diff_and_audit.py               # Croisement et génération de data/audit_report.md
│   ├── 05_generate_pilot.py               # Générateur pilote (classe Templier)
│   ├── 06_generate_all_player_skills.py   # Génère les 42 arbres, 609 modèles et 609 pages perso
│   ├── 07_generate_creature_skills.py     # Génère les 672 fiches de compétences créatures
│   ├── 08_extract_missing_icons.py        # Extrait et convertit en PNG les icônes manquantes
│   ├── 09_publish_wiki.py                 # Publication incrémentale via API Fandom (--dry-run par défaut)
│   ├── 10_cleanup_wiki.py                 # Suppression sécurisée des doublons/anciens modèles
│   ├── 11_generate_creature_syntheses.py  # Génère les 3 pages de synthèse créatures (Unités, Cartes, Index)
│   ├── 12..21_*.py                        # Chantiers 1 à 9 (Stats, Exp, Équipements Lua, Craft, Titres, Quêtes, Bestiaire)
│   ├── 22_phase1_cleanup_and_fixes.py     # Nettoyage technique (redirections cassées, modèles cassés, Bac a sable, Mobs et Boss)
│   ├── 23_fix_broken_files.py             # Extraction et téléversement des icônes PNG manquantes (liens de fichiers brisés)
│   ├── 24_phase2_consolidation_nav.py     # Consolidation des doublons, refonte Accueil & MediaWiki:Wiki-navigation
│   ├── 25_phase3_links_categories_css.py  # Redirections liens rouges, catégories majeures, MediaWiki:Common.css
│   ├── 26_phase4_lua_migration.py         # Migration Armes/Armures/Accessoires/Sets vers Module:Équipements
│   ├── 27_phase4b_lua_catalogs.py         # Migration Consommables/Décorations/Combinaisons vers modules Lua dédiés
│   ├── 28_phase1c_cleanup_remaining_files.py # Correction icônes avec ':' et suppression modèles orphelins brisés
│   ├── 29_generate_creature_farm.py       # Génère et publie la page Ferme aux créatures depuis db_creaturefarm.rdb
│   ├── 30_generate_creatures_lua.py       # Génère Module:Créatures (+ /data, /skills), tooltips CSS et Stats de base des familiers
│   ├── 31_update_creature_pages.py        # Uniformise les 44 fiches de familiers avec {{#invoke:Créatures|stats/competences}}
│   ├── 32_generate_player_skills_lua.py   # Génère Module:Compétences (+ /data, /arbres) pour les 613 compétences et 42 arbres
│   └── 33_migrate_player_skills_to_lua.py # Migre les 42 pages de classes et 613 fiches de compétences vers Module:Compétences
├── output/
│   ├── personnages/
│   │   ├── arbres/                        # 42 blocs {{Arbre de compétence}}
│   │   ├── modeles/                       # 609 fiches Modèle:Compétence/*
│   │   ├── pages/                         # 609 pages principales d'appel {{Compétence/...}}
│   │   └── MANIFEST.md
│   └── creatures/
│       ├── competences/                   # 672 fiches {{Compétence Familier 4col/5col}}
│       └── MANIFEST.md
└── data/
    ├── audit_report.md                    # Rapport d'audit avant/après
    ├── publish_log.jsonl                  # Journal des publications effectuées
    └── cleanup_log.jsonl                  # Journal des suppressions effectuées
```

> **Note sur les fichiers exclus (`.gitignore`)** : les fichiers binaires du jeu (`*.rdb`, `extracted/rdb/`), les archives client (`*.zip`, `*.rar`) et les icônes extraites (`*.png`, `*.jpg`, `*.dds`, `extracted/icons/`) sont volontairement ignorés par Git et ne sont pas versionnés sur GitHub.

---

## Prérequis

- **Python 3.10+** (la quasi-totalité des scripts utilise uniquement la bibliothèque standard).
- **Pillow** (`pip install Pillow`) uniquement pour `08_extract_missing_icons.py` (conversion des icônes en `.png`).
- Pour `01_extract_data_index.py` et `08_extract_missing_icons.py` : archive locale du client officiel FR (`/data2/Rappelz/Rappelz_FR.zip`).

---

## Utilisation

### 1. Reconstruire et auditer les données
```bash
python3 scripts/01_extract_data_index.py
python3 scripts/02_parse_rdb.py
python3 scripts/03_fetch_wikis.py
python3 scripts/04_diff_and_audit.py
python3 scripts/06_generate_all_player_skills.py
python3 scripts/07_generate_creature_skills.py
```

### 2. Publier sur Fandom via `Spécial:BotPasswords`

Créer un mot de passe Bot sur `https://rappelzfrance.fandom.com/fr/wiki/Spécial:BotPasswords` avec les permissions d'édition, de création, de téléversement (et de suppression pour `10_cleanup_wiki.py`), puis exporter les identifiants :

```bash
export WIKI_BOT_USER="VotrePseudo@NomDuBot"
export WIKI_BOT_PASS="votre_mot_de_passe_bot"
```

Tous les scripts de publication fonctionnent en **mode `--dry-run` par défaut** ; ajouter `--apply` pour écrire sur le wiki :

```bash
# Arbres de classes (ne remplace que le bloc {{Arbre de compétence}})
python3 scripts/09_publish_wiki.py --type arbres --apply

# Modèles de compétences personnages (Modèle:Compétence/*)
python3 scripts/09_publish_wiki.py --type modeles --apply

# Pages principales manquantes uniquement (n'écrase jamais une page existante)
python3 scripts/09_publish_wiki.py --type pages_perso --apply

# Compétences de créatures
python3 scripts/09_publish_wiki.py --type creatures --apply

# Icônes PNG manquantes (nécessite d'avoir exécuté 08_extract_missing_icons.py)
python3 scripts/09_publish_wiki.py --type icons --apply

# Nettoyage sécurisé des doublons / anciens modèles anglais
python3 scripts/10_cleanup_wiki.py --apply
```

Options utiles : `--only "Templier,Erudit"` (cibler des pages précises), `--limit 50` (limiter la taille d'un lot), `--delay 2.0` (délai en secondes entre requêtes).

---

## Licence

Voir le fichier [LICENSE](LICENSE). Les noms, textes et mécaniques du jeu Rappelz appartiennent à leurs ayants droit respectifs (Gala Lab).
