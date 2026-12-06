# Rapport d'audit — Compétences Wiki Rappelz France

## 1. Synthèse chiffrée

- **Classes (db_job.rdb)** : 42 classes au total
  - Classes avec `{{Arbre de compétence}}` **vide ou quasi-vide (< 5 cases)** : **0 / 42**
- **Compétences de personnages uniques (client FR 2021)** : **609**
  - Présentes sur le Wiki FR (`Modèle:Compétence/*`) et cohérentes : **244**
  - Présentes sur le Wiki FR mais **obsolètes / modifiées** (cast/cooldown différent ou Wiki US mis à jour après 2021) : **365**
  - **Manquantes sur le Wiki FR** : **0** (dont 0 déjà documentées sur le Wiki US)
- **Compétences de créatures uniques valides (client FR 2021)** : **809**
  - Déjà présentes sur le Wiki FR : **653** (sur 1210 pages existantes)
  - **Manquantes sur le Wiki FR** : **156**
- **Wiki US (`Template:Skill/*`) mis à jour après avril 2021** : **377** modèles

## 2. État des 42 arbres de compétences (`{{Arbre de compétence}}`)

| ID | Classe FR | Classe EN | Page Wiki FR | Cases client (2021) | Cases remplies Wiki FR | Statut |
|---:|---|---|---|---:|---:|---|
| 100 | Vagabond | Rogue | Vagabond | 17 | 17 | ✅ Complet |
| 101 | Mercenaire | Fighter | Mercenaire | 29 | 29 | ✅ Complet |
| 102 | Mystique | Kahuna | Mystique | 33 | 33 | ✅ Complet |
| 103 | Dresseur | Spell Singer | Dresseur | 35 | 35 | ✅ Complet |
| 110 | Gladiateur | Champion | Gladiateur | 32 | 32 | ✅ Complet |
| 111 | Sagittaire | Archer | Sagittaire | 32 | 32 | ✅ Complet |
| 112 | Druide | Druid | Druide | 41 | 41 | ✅ Complet |
| 113 | Chaman | Battle Kahuna | Chaman | 38 | 38 | ✅ Complet |
| 114 | Animiste | Evoker | Animiste | 37 | 37 | ✅ Complet |
| 120 | Berserker | Berserker | Berserker | 35 | 35 | ✅ Complet |
| 121 | Sentinelle | Marksman | Sentinelle | 34 | 34 | ✅ Complet |
| 122 | Archidruide | Magus | Archidruide | 38 | 38 | ✅ Complet |
| 123 | Kahuna | War Kahuna | Kahuna | 39 | 39 | ✅ Complet |
| 124 | Métamorphe | Beast Master | Métamorphe | 32 | 32 | ✅ Complet |
| 200 | Disciple | Guide | Disciple | 15 | 15 | ✅ Complet |
| 201 | Chevalier | Holy Warrior | Chevalier | 29 | 29 | ✅ Complet |
| 202 | Clerc | Cleric | Clerc | 33 | 33 | ✅ Complet |
| 203 | Charmeur | Breeder | Charmeur | 38 | 38 | ✅ Complet |
| 210 | Paladin | Knight | Paladin | 34 | 34 | ✅ Complet |
| 211 | Champion | Soldier | Champion | 30 | 30 | ✅ Complet |
| 212 | Sage | Bishop | Sage | 34 | 34 | ✅ Complet |
| 213 | Prêtre | Priest | Prêtre | 37 | 37 | ✅ Complet |
| 214 | Belluaire | Soul Breeder | Belluaire | 42 | 42 | ✅ Complet |
| 220 | Templier | Templar | Templier | 34 | 34 | ✅ Complet |
| 221 | Héros | Mercenary | Héros | 34 | 34 | ✅ Complet |
| 222 | Erudit | Cardinal | Erudit | 35 | 35 | ✅ Complet |
| 223 | Oracle | Oracle | Oracle | 37 | 37 | ✅ Complet |
| 224 | Bestiaire | Master Breeder | Bestiaire | 32 | 32 | ✅ Complet |
| 300 | Adepte | Stepper | Adepte | 15 | 15 | ✅ Complet |
| 301 | Rôdeur | Strider | Rôdeur | 28 | 28 | ✅ Complet |
| 302 | Mage | Dark Magician | Mage | 33 | 33 | ✅ Complet |
| 303 | Invocateur | Sorcerer | Invocateur | 39 | 39 | ✅ Complet |
| 310 | Assassin | Assassin | Assassin | 31 | 31 | ✅ Complet |
| 311 | Traqueur | Shadow Hunter | Traqueur | 35 | 35 | ✅ Complet |
| 312 | Elémentaliste | Chaos Magician | Elémentaliste | 34 | 34 | ✅ Complet |
| 313 | Sorcier | Warlock | Sorcier | 38 | 38 | ✅ Complet |
| 314 | Cabaliste | Battle Summoner | Cabaliste | 42 | 42 | ✅ Complet |
| 320 | Exécuteur | Slayer | Exécuteur | 32 | 32 | ✅ Complet |
| 321 | Prédateur | Deadeye | Prédateur | 34 | 34 | ✅ Complet |
| 322 | Magicien du Chaos | Void Mage | Magicien du Chaos | 35 | 35 | ✅ Complet |
| 323 | Nécromancien | Corruptor | Nécromancien | 35 | 35 | ✅ Complet |
| 324 | Démoniste | Overlord | Démoniste | 33 | 33 | ✅ Complet |

## 3. Anomalies de nommage sur le Wiki FR (`Modèle:Compétence/*`)

- **Doublons d'apostrophes / casse (0)** :
- **Préfixes en double `Compétence/Compétence/` (0)** :
- **Modèles encore nommés en anglais (2)** *(25 premiers)* :
  - `Modèle:Compétence/Mana Burn` → nom officiel FR : **Drain Magique**
  - `Modèle:Compétence/Spell Breaker` → nom officiel FR : **Parchemin Briseur de Sorts**

## 4. Compétences de personnages à mettre à jour (365 — 40 premières)

| ID | Compétence FR | Compétence EN | Écarts détectés |
|---:|---|---|---|
| 3014 | Absorption de Vie | Life Leech | US wiki édité le 2026-05-09 |
| 63203 | Absorption des HP d'un Cadavre | Corpse HP Drain | US wiki édité le 2026-05-08 |
| 3212 | Absorption des MP d'un Cadavre | Corpse MP Drain | US wiki édité le 2026-05-08 |
| 3752 | Amplification de Gravité | Gravity Amplification | US wiki édité le 2026-05-09 |
| 3204 | Antidote | Clear Poison | US wiki édité le 2026-05-08 |
| 2071 | Apocalypse | Apocalypse | US wiki édité le 2026-05-08 |
| 4003 | Apprivoisement | Creature Taming | US wiki édité le 2026-05-29 |
| 3454 | Arme Etincelante | Shining Weapon | US wiki édité le 2026-05-09 |
| 3402 | Arme Lumineuse | Minor Shining Weapon | US wiki édité le 2026-05-09 |
| 63429 | Arme de Vent | Wind Weapon | US wiki édité le 2026-05-09 |
| 63408 | Armure Lumineuse | Minor Shining Armor | US wiki édité le 2026-05-09 |
| 63433 | Armure Scintillante | Shining Armor | US wiki édité le 2026-05-09 |
| 1832 | Assagissement de Créature | Creature MP Expansion | US wiki édité le 2026-05-08 |
| 3750 | Atrophie de l'Ombre | Shadow Atrophia | US wiki édité le 2026-05-09 |
| 2638 | Attaque de l'Ombre | Shadow Rush | US wiki édité le 2026-05-09 |
| 21321 | Aura de Protection Renforcée | Celestial Protection Enhancement | cool: wiki=0.0s vs client=-10.0s |
| 2046 | Avalanche de Pierres | Blasting Rock Cut | US wiki édité le 2026-05-08 |
| 1010 | Avantage Stratégique | Tactical Advantage | US wiki édité le 2026-05-16 |
| 3754 | Avènement de Yak | Yak Advent | US wiki édité le 2026-05-09 |
| 3492 | Bain de Lumière | Holy Aura | US wiki édité le 2026-05-09 |
| 2076 | Blessure de l'Ombre | Shadow Wound | US wiki édité le 2026-05-09 |
| 2056 | Bombe de Spiracles | Energy Bomb | US wiki édité le 2026-05-09 |
| 63409 | Bouclier Divin | Divine Shield | US wiki édité le 2026-05-09 |
| 63402 | Bouclier Déflecteur | Deflecting Shield | US wiki édité le 2026-05-09 |
| 62001 | Bouclier Offensif | Shield Blow | US wiki édité le 2026-10-13 |
| 3430 | Bouclier de Feu | Fireshield | US wiki édité le 2026-05-09 |
| 2681 | Bouclier de Spiracles | Essence of Steel | US wiki édité le 2026-05-09 |
| 63403 | Bouclier de Vengeance | Shield of Revenge | US wiki édité le 2026-05-09 |
| 63445 | Bouclier du Cauchemar | Shield of Nightmare | US wiki édité le 2026-05-09 |
| 3012 | Boule de Feu | Fireball | US wiki édité le 2026-05-09 |
| 2678 | Bourrasque de Flèches | Cry of Arrows | US wiki édité le 2026-05-08 |
| 2034 | Brise Crâne | Head Breaker | US wiki édité le 2026-05-24 |
| 2064 | Briseur d'Ame | Soul Breaker | US wiki édité le 2026-05-09 |
| 2020 | Briseur d'Attaque | Offense Breaker | US wiki édité le 2026-05-09 |
| 2021 | Briseur de Défense | Defense Breaker | US wiki édité le 2026-05-08 |
| 2022 | Briseur de Mental | Mental Breaker | US wiki édité le 2026-05-09 |
| 2063 | Briseur de Physique | Physical Breaker | US wiki édité le 2026-05-09 |
| 3616 | Brume du Cauchemar | Fog of Horror | US wiki édité le 2026-05-09 |
| 3030 | Brûlure de Mana | Mana Burn | US wiki édité le 2026-05-09 |
| 63401 | Bénédiction | Blessing | US wiki édité le 2026-10-21 |

## 5. Compétences de personnages manquantes sur le Wiki FR (0 — 40 premières)

| ID | Compétence FR (officiel 2021) | Compétence EN | Sur Wiki US ? |
|---:|---|---|---|

## 6. Compétences de créatures manquantes sur le Wiki FR (156 — 40 premières)

| ID | Compétence FR (officiel 2021) | Compétence EN | Type |
|---:|---|---|---|
| 48141 | ?? ??: ?? | A¶RÇ °ËLú: °­L¸ | Actif |
| 48146 | ??? ??: ?? | °­A¶RÇ sn±â: lC?Ä | Actif |
| 48144 | ???? ?? | ±â»ç´ÜRÇ LoÁö | Actif |
| 48254 | Absorption de Pierre Spirituelle | Empowering Stones | Passif |
| 45948 | Bienfait d'Agilité (Unique basique) | Blessing of Agility (Unique Basic) | Passif |
| 45954 | Bienfait d'Agilité (Unique intermédiaire) | Blessing of Agility (Unique Advanced) | Passif |
| 45947 | Bienfait d'Intelligence (Unique basique) | Blessing of Intelligence (Unique Basic) | Passif |
| 45953 | Bienfait d'Intelligence (Unique intermédiaire) | Blessing of Intelligence (Unique Advanced) | Passif |
| 45950 | Bienfait de Dextérité (Unique basique) | Blessing of Dexterity (Unique Basic) | Passif |
| 45956 | Bienfait de Dextérité (Unique intermédiaire) | Blessing of Dexterity (Unique Advanced) | Passif |
| 45951 | Bienfait de Sagesse (Unique basique) | Blessing of Wisdom (Unique Basic) | Passif |
| 45957 | Bienfait de Sagesse (Unique intermédiaire) | Blessing of Wisdom (Unique Advanced) | Passif |
| 48224 | Bouclier d'Ondine | Aquatic Shield | Passif |
| 40602 | Carte : Agilité | Card Ability: Agility | Passif |
| 7703 | Carte : Agilité, Dextérité | Card Ability: Agi/Dex | Passif |
| 7798 | Carte : Attaque | Card Ability: P. Atk | Passif |
| 7717 | Carte : Attaque Magique, Esquive Magique | Card Ability: Atq. M./M. Res | Passif |
| 7781 | Carte : Attaque Magique, Précision Magique | Card Ability: Atq. M./M. Acc | Passif |
| 40897 | Carte : Attaque et Rapidité d'Attaque | Card Ability: P. Atk, Atk Spd | Passif |
| 7771 | Carte : Attaque, Attaque Magique | Card Ability: P. Atk/Atq. M. | Passif |
| 40786 | Carte : Attaque, Défense | Card Ability: P.Atk, P.Def | Passif |
| 7214 | Carte : Attaque, Esquive | Card Ability: P. Atk, Evasion | Passif |
| 7793 | Carte : Blocage | Card Ability: Block Defense | Passif |
| 40893 | Carte : Blocage% | Card Ability: Block Rate | Passif |
| 40693 | Carte : Chance | Card Ability: Fortune | Passif |
| 40706 | Carte : Défense | Card Ability: P.Def | Passif |
| 40705 | Carte : Défense Physique | Card Ability: Physical Defense | Passif |
| 40898 | Carte : Défense, Défense Magique | Card Ability: P.Def, M.Def | Passif |
| 40890 | Carte : Esquive | Card Ability: Evasion | Passif |
| 7797 | Carte : Force | Card Ability: Strength | Passif |
| 7213 | Carte : Force, Agilité | Card Ability: Strength, Agility | Passif |
| 7770 | Carte : Force, Intelligence | Card Ability: Str/Int | Passif |
| 40696 | Carte : Force, Vitalité | Card Ability: Strength, Vitality | Passif |
| 40642 | Carte : Intelligence | Card Ability: Intelligence | Passif |
| 7725 | Carte : Intelligence, Sagesse | Card Ability: Int/Wis | Passif |
| 40895 | Carte : MP Restauration | Card Ability: MP Regen | Passif |
| 40894 | Carte : Restauration de HP | Card Ability: HP Recov | Passif |
| 40888 | Carte : Taux de Critique | Card Ability: Critical Rate | Passif |
| 40581 | Carte : Vitalité | Card Ability: Vitality | Passif |
| 40684 | Carte : Vitalité, Intelligence | Card Ability: Vitality, Intelligence | Passif |
