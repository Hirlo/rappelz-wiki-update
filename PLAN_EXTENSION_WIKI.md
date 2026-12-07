# Plan d'extension — Wiki Rappelz France (Données officielles FR 2026)

Suite à la finalisation des compétences (personnages + créatures), ce plan recense les prochains chantiers prioritaires à alimenter à partir des **62 fichiers `.rdb` officiels FR (2025–2026)** présents dans `/data2/Rappelz/Rappelz_FR/`.

---

## Ordre d'exécution prévu

### Chantier 1 (n°7) — Stats de base et gains par niveau des 42 classes *(en cours)*
- **Sources `.rdb`** : `db_basicstat.rdb`, `db_job.rdb`, `db_string_fr.rdb`
- **Cibles Wiki FR** :
  - Page de synthèse comparative : `Stats de base des classes` (tableau triable des 42 classes : Force, Vitalité, Dextérité, Agilité, Intelligence, Sagesse, Chance + bonus par palier de CLv).
  - Blocs réutilisables (ou intégration) par classe dans `output/classes/stats/`.
- **Script** : `scripts/12_generate_class_stats.py`

### Chantier 2 (n°2) — Tables d'expérience (Personnages & Familiers)
- **Sources `.rdb`** : `db_exp.rdb`, `db_summonexp.rdb` (`2023-12-29`)
- **Cibles Wiki FR** :
  - `Table d'expérience` (personnages : XP cumulée / par niveau, JP)
  - `Table d'expérience des familiers` (XP normale, croissance, évolution)
- **Script** : `scripts/13_generate_exp_tables.py`

### Chantier 3 (n°1) — Équipements (`Armes`, `Armures`, `Accessoires`, `Décorations`, `Sets`)
- **Sources `.rdb`** : `db_item.rdb` (`2026-11-12`), `db_itemeffectresource.rdb` (`2025-04-29`), `db_setitemeffectresource.rdb` (`2025-02-19`)
- **Cibles Wiki FR** :
  - Remplir les 4 pages actuellement quasi vides (`Armes`, `Armures`, `Accessoires`, `Décorations`) avec tableaux triables par rang (R2 → R7 / Maître / 170–200+).
  - Créer `Sets d'équipements` (bonus de panoplie 2/3/4/5 pièces).
- **Script** : `scripts/14_generate_equipment.py`

### Chantier 4 (n°3) — Améliorations, Enchantements (+1 à +25) & Combinaisons / Craft
- **Sources `.rdb`** : `db_enhance.rdb`, `db_enhanceeffect.rdb` (7,4 Mo), `db_combineres.rdb` (1,98 Mo), `db_mixcategory.rdb`, `db_decompose.rdb`
- **Cibles Wiki FR** :
  - Compléter `Améliorations` (181 o actuellement) avec les bonus d'enchantement réels.
  - Créer `Combinaisons` (recettes de craft/fusion classées par catégorie) et `Démontage`.
- **Script** : `scripts/15_generate_enhance_craft.py`

### Chantier 5 (n°4) — Titres (mise à jour 2020 → 2026)
- **Sources `.rdb`** : `db_titleresource.rdb`, `db_titleconditionresource.rdb`, `db_titleconditiontyperesource.rdb`
- **Cibles Wiki FR** : mise à jour de `Titres` avec tous les nouveaux titres, conditions d'obtention exactes et bonus de stats.
- **Script** : `scripts/16_generate_titles.py`

### Chantier 6 (n°5) — Cartes de Boss (2024 → 2026) & Consommables (2017 → 2026)
- **Sources `.rdb`** : `db_item.rdb` (`2026-11-12`), `db_itemeffectresource.rdb` (`2025-04-29`)
- **Cibles Wiki FR** : mise à jour de `Les Cartes de Boss` et `Les consommables`.
- **Script** : `scripts/17_generate_boss_cards_consumables.py`

### Chantier 7 (n°6) — Familiers, Familiers Ramasseurs & Stadage
- **Sources `.rdb`** : `db_creature.rdb` (`2025-02-19`), `db_pet.rdb` (`2026-04-30`), `db_creatureenhance.rdb`, `db_summonrandomskill.rdb` (`2023-12-29`), `db_monsteraffiliation*.rdb`
- **Cibles Wiki FR** : mise à jour de `Basiques`, `Communs`, `Rares`, `Légendaires`, `Uniques`, création de `Familiers ramasseurs` et `Compétences aléatoires (Familiers Spirituels)`.
- **Script** : `scripts/18_generate_creatures_pets.py`

### Chantier 8 (n°8) — Quêtes (mise à jour 2021 → 2026)
- **Sources `.rdb`** : `db_quest.rdb`, `db_questlink.rdb`, `db_npcresource.rdb`
- **Cibles Wiki FR** : mise à jour de `Quêtes` (niveaux requis, PNJ donneurs, récompenses XP/JP/objets).
- **Script** : `scripts/19_generate_quests.py`

### Chantier 9 (n°9) — Bestiaire, Boss & Donjons
- **Sources `.rdb`** : `db_monster.rdb` (`2026-09-01`), `db_dungeonresource.rdb`, `db_worldlocation.rdb`
- **Cibles Wiki FR** : enrichissement de `Donjons` et création d'un index des Boss / zones.
- **Script** : `scripts/20_generate_bestiary_dungeons.py`

---

## Règles de publication
- Tous les scripts génèrent leurs `.wiki` dans `output/` (versionnés dans Git) et ignorent les `.rdb` / images dans `.gitignore`.
- Publication toujours incrémentale via `scripts/09_publish_wiki.py` (`--dry-run` par défaut, `--apply` pour publier).
