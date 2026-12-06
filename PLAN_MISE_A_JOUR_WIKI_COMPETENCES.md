# Plan détaillé — Mise à jour des compétences sur Wiki Rappelz France

- **Wiki cible** : `https://rappelzfrance.fandom.com/fr/wiki/Wiki_Rappelz_France`
- **Wiki de référence (US)** : `https://rappelz.fandom.com/wiki/Rappelz_Wiki`
- **Objectif principal** : Finaliser, harmoniser et mettre à jour l'ensemble des **compétences de personnages** et **compétences de créatures (familiers)** sur le Wiki Rappelz France.
- **Répertoire de travail** : `/data2/Rappelz/`

---

## 1. Inventaire et rôle des sources disponibles

| Source | Emplacement / URL | Rôle dans le projet | Limites connues |
| :--- | :--- | :--- | :--- |
| **Client officiel FR (avril 2021)** | `/data2/Rappelz/Rappelz_FR.zip` (`data.000`–`data.008`) | **Source primaire FR** : noms officiels français, descriptions, valeurs exactes des compétences, arbres de compétences, icônes. | Figé à avril 2021 (pas de lancement possible sur Linux à cause de GameGuard, mais extraction 100 % possible sans exécution). |
| **Wiki US (Fandom)** | `https://rappelz.fandom.com/api.php` | **Référence post-2021** (actif jusqu'en oct.–déc. 2026) : permet de repérer les refontes/équilibrages récents et dispose du même schéma de modèles (`Template:Skill/*`). | En anglais ; nécessite le mappage EN ↔ FR via le client FR et les pages existantes. |
| **Code source C++ Gala Lab** | `/data2/Rappelz/mercurialWork/RP/Project_RP/` et `/data2/Rappelz/Rappelz/program/` | **Documentation technique** : déchiffrement de `data.000` (`KFileNameCipher.cpp`, `XBasicCipher.cpp`) et interprétation des champs `.rdb` (`SkillBase.h`, `SSkillDB.cpp`, `SkillLoader.cpp`, `SPetSkillMgr.cpp`). | Date d'Epic 7.4 à 9.1 (2014–2015) : certains champs `.rdb` de 2021 peuvent avoir évolué (colonnes ajoutées). |
| **Wiki FR (Fandom)** | `https://rappelzfrance.fandom.com/fr/api.php` | **État actuel à compléter** : modèles existants (`Modèle:Compétence/*`, `{{Arbre de compétence}}`, `{{Compétence Familier 5col}}`), pages de classes et de familiers. | 0 utilisateur actif, nombreuses cases vides (ex. `Templier`), doublons d'apostrophes et noms anglais résiduels. |
| **Base serveur 9.5.2 (RevolutionTeam)** | `/data2/Rappelz/Databases/Arcadia_RevolutionTeam.bak` | **Référence secondaire optionnelle uniquement** (si besoin de vérifier une relation SQL serveur). | Serveur privé (`CodePage:1256` arabe, rates/équilibrages custom). Non prioritaire grâce à `Rappelz_FR.zip`. |

---

## 2. Architecture cible sur le Wiki FR

L'audit initial de l'API MediaWiki montre que le Wiki FR utilise **deux systèmes distincts** :

### A. Compétences de personnages
1. **Fiches de données** : `Modèle:Compétence/<Nom FR>`
   - **Point fort majeur** : le schéma est **identique** à `Template:Skill/<Name EN>` sur le Wiki US :
     - Métadonnées : `name`, `icon`, `cast`, `cool`, `durn`, `tick`, `rnge`, `desc`, `typeMagic`, `typeAttck`, `typeBenef`
     - Coûts incrémentaux : `MPmagn`, `MPpLvl`, `MPcard`
     - Effets incrémentaux : `fx1desc..fx6desc`, `fx1magn`, `fx1pLvl`, `fx1card`
     - Tableaux par niveau : `1lv..Nlv`, `1jp..Njp`, `1mp..Nmp`, `0fx1..Nfx1`
     - Prérequis par classe : `preSkill.<Classe>`, `1JLv.<Classe>..NJLv.<Classe>`
   - Modèles d'affichage associés : `Modèle:Skilltab`, `Modèle:Skilldetails`, `Modèle:Skilltype`, `Modèle:CompactCP`.
2. **Arbres de compétences sur les pages de classes** : `{{Arbre de compétence}}`
   - Paramètres : `NAME`, `IMAGENAME`, `JOB0..JOB3`, `JOB CHANGE`, et grille `SKILL11` à `SKILL59` (colonnes 1–5, lignes 1–9).
   - Exemple constaté : sur `Templier`, presque toute la grille est vide (`SKILL11 = TEST`).
3. **Nettoyage nécessaire** :
   - Harmoniser les doublons (ex. `Modèle:Compétence/Bénédiction Massive d'Arme` vs `d Arme`, ou `Modèle:Compétence/Compétence/...`).
   - Traduire/renommer les modèles encore en anglais (ex. `Agile Style`, `Assassin Impact`, `Dark Might`, `Crossbow Expert`…).

### B. Compétences de créatures (familiers)
1. **Compétences individuelles** : utilisent des modèles dédiés comme `{{Compétence Familier 5col}}` (ex. page `Abattre`) :
   - Paramètres : `Compétence`, `libellé`, `incantation`, `réutilisation`, `Entete1..5`, `Niv`, `Val1/Inc1/SgnAp1`, `Val2/Inc2`, `CP`, `Req1..Req30` (évo 2, évo 3, etc.).
2. **Pages de synthèse** : `Skill de famille`, `Unités : Reliques et Esprits`, et fiches de familiers par rareté (`Basiques`, `Communs`, `Communs-rares`, `Rares`, `Légendaires`, `Uniques`, `Familiers Spirituels`).

---

## 3. Structure de travail proposée

Créer un sous-répertoire dédié `/data2/Rappelz/wiki_sync/` pour ne rien mélanger avec les archives d'origine :

```text
/data2/Rappelz/wiki_sync/
├── scripts/
│   ├── 01_extract_data_index.py    # Déchiffre data.000 et extrait les .rdb + icônes depuis Rappelz_FR.zip
│   ├── 02_parse_rdb.py             # Parse db_string, db_skill, db_skilltree, db_state, db_summon -> JSON
│   ├── 03_fetch_wikis.py           # Snapshot API MediaWiki du Wiki FR et du Wiki US
│   ├── 04_diff_and_audit.py        # Croise Client FR 2021 + Wiki US 2026 + Wiki FR -> rapport d'écarts
│   ├── 05_generate_wikitext.py     # Génère Modèle:Compétence/*, Arbre de compétence, Compétence Familier
│   └── 06_publish_wiki.py          # (Optionnel) Publication assistée via API MediaWiki / pywikibot
├── extracted/
│   ├── rdb/                        # Fichiers .rdb bruts extraits du client FR
│   └── icons/                      # Icônes de compétences extraites (converties en .png)
├── data/
│   ├── strings_fr.json             # Table code -> texte FR officiel
│   ├── skills_fr.json              # Compétences structurées (personnages + créatures)
│   ├── skilltrees_fr.json          # Arbres de compétences par classe (grille 5x9 + prérequis)
│   ├── wiki_fr_snapshot.json       # Export des modèles/pages compétences actuels du Wiki FR
│   ├── wiki_us_snapshot.json       # Export des Template:Skill/* du Wiki US
│   └── audit_report.md             # Liste des manquants, obsolètes, doublons, écarts post-2021
└── output/
    ├── personnages/                # Wikitexte généré par compétence et par classe
    └── creatures/                  # Wikitexte généré pour les compétences de familiers
```

---

## 4. Plan d'exécution par phases

### Phase 0 — Initialisation de l'environnement
- Créer l'arborescence `/data2/Rappelz/wiki_sync/`.
- Vérifier les dépendances Python disponibles (`requests`, `Pillow` pour convertir `.dds`/`.jpg` → `.png`, et optionnellement `mwparserfromhell` pour parser proprement le wikitexte des deux wikis).
- **Livrable** : environnement prêt et reproductible.

### Phase 1 — Extraction des fichiers `.rdb` et icônes du client FR
- Lire `KFileNameCipher.cpp` et `XBasicCipher.cpp` dans `/data2/Rappelz/mercurialWork/RP/Project_RP/Client/Game/engine/` pour reproduire à l'identique le déchiffrement de `data.000` (sans rien exécuter sous Wine/Windows).
- Écrire `01_extract_data_index.py` pour :
  1. Extraire `data.000` depuis `/data2/Rappelz/Rappelz_FR.zip`.
  2. Lister tous les fichiers contenus dans `data.001` à `data.008`.
  3. Extraire uniquement les fichiers nécessaires :
     - `db_string.rdb` (textes FR)
     - `db_skill.rdb` (compétences)
     - `db_skilltree.rdb` et `db_skilltreedisplay.rdb` (arbres de compétences)
     - `db_state.rdb` (effets/buffs/débuffs appliqués par les compétences)
     - `db_skilljp.rdb` (si présent, coûts en JP par niveau)
     - Tables créatures (`db_summon.rdb`, `db_creature*.rdb` ou équivalent présent dans l'index)
     - Icônes de compétences (`icon_skill_*.jpg` / `.dds`).
- *(Bonus optionnel)* : vérifier si le protocole HTTP du patcher Gala Lab est accessible en lecture seule pour savoir si des patchs FR post-avril 2021 existent, sans lancer le jeu.
- **Livrable** : dossier `extracted/rdb/` complet et inventaire des fichiers extraits.

### Phase 2 — Parsing des `.rdb` en base JSON exploitable
- S'appuyer sur `/data2/Rappelz/Rappelz/program/SkillLoader.cpp`, `SSkillDB.cpp` et `SkillBase.h` pour définir les structures binaires des `.rdb`, puis ajuster les éventuelles nouvelles colonnes de la version 2021 (vérification par taille d'enregistrement et en-tête RDB).
- Résoudre automatiquement :
  - Chaque `text_id` / `desc_id` / `tooltip_id` via `db_string.rdb` (encodage Windows-1252 / UTF-8).
  - La séparation claire entre **compétences de personnages** (liées à `db_skilltree.rdb` / classes) et **compétences de créatures** (familiers classiques + familiers spirituels).
  - Les valeurs par niveau (coût MP, coût JP/CP, cast, cooldown, portée, durée, effets de base + incrément par niveau + bonus par carte de compétence).
- **Livrable** : `data/strings_fr.json`, `data/skills_fr.json`, `data/skilltrees_fr.json`.

### Phase 3 — Audit complet des Wikis FR et US (via API MediaWiki)
- Écrire `03_fetch_wikis.py` (en respectant un délai poli entre requêtes) pour récupérer :
  - **Sur Wiki FR** :
    - Tous les `Modèle:Compétence/*` existants.
    - Toutes les pages de classes (débutant, primaire, intermédiaire, classe maître) utilisant `{{Arbre de compétence}}` ou `{{Skilltab}}`.
    - Toutes les pages de compétences créatures (`Catégorie:Compétence`, pages utilisant `{{Compétence Familier*}}`, `Skill de famille`, fiches de familiers).
    - La liste des fichiers/images déjà uploadés sur le wiki (pour éviter les doublons d'icônes).
  - **Sur Wiki US** :
    - Tous les `Template:Skill/*` (avec date de dernière révision) et les pages de compétences de créatures.
- **Livrable** : `data/wiki_fr_snapshot.json` et `data/wiki_us_snapshot.json`.

### Phase 4 — Croisement, rapprochement EN ↔ FR et rapport d'écarts
- Écrire `04_diff_and_audit.py` pour produire `data/audit_report.md` contenant :
  1. **Table de correspondance** : `skill_id` ↔ `Nom FR officiel (2021)` ↔ `Modèle Wiki FR existant` ↔ `Template Wiki US`.
  2. **Compétences manquantes sur le Wiki FR** (présentes dans le client FR 2021 ou sur le Wiki US).
  3. **Compétences obsolètes sur le Wiki FR** (valeurs MP/JP/cooldown/effets différentes du client 2021 ou du Wiki US 2026).
  4. **Divergences Client FR 2021 vs Wiki US 2026** : liste ciblée des compétences modifiées après avril 2021, à vérifier en priorité avant publication.
  5. **Anomalies à nettoyer sur le Wiki FR** : doublons (`d'Arme` vs `d Arme`), titres en anglais non traduits, préfixes cassés (`Compétence/Compétence/...`), cases vides dans `{{Arbre de compétence}}`.
- **Livrable** : `data/audit_report.md` validé avant toute génération massive.

### Phase 5 — Génération du wikitexte et préparation des icônes
- **Lot 1 — Compétences de personnages** :
  - Générer les fichiers `Modèle:Compétence/<Nom FR>` au format exact du Wiki FR (en préservant les notes manuelles pertinentes déjà rédigées sur le wiki quand elles existent).
  - Générer les blocs `{{Arbre de compétence}}` complets (`SKILL11` à `SKILL59`) pour chaque classe (Déva, Asura, Gaïa — de la classe débutant jusqu'aux 15 classes maîtres).
- **Lot 2 — Compétences de créatures** :
  - Générer les fiches au format `{{Compétence Familier 5col}}` (ou modèle unifié si souhaité) pour les compétences de familiers classiques et familiers spirituels.
  - Mettre à jour `Skill de famille` et les tableaux d'unités / passifs de ceinture.
- **Lot 3 — Icônes** :
  - Convertir en `.png` uniquement les icônes manquantes sur le Wiki FR, nommées selon la convention du wiki.
- **Livrable** : fichiers `.wiki` prêts à relire dans `output/personnages/` et `output/creatures/` + icônes dans `extracted/icons/`.

### Phase 6 — Validation pilote & publication sur Fandom
- **Pilote (avant tout déploiement global)** :
  1. Publier et vérifier visuellement **1 classe complète** (ex. `Templier` + ses compétences associées) pour valider le rendu de `{{Arbre de compétence}}`, `{{Skilltab}}` et `{{Compétence/*}}`.
  2. Publier et vérifier **1 famille de compétences de créatures** (ex. `Abattre` + une compétence manquante).
- **Déploiement progressif** :
  - Option A : copier-coller assisté classe par classe (zéro risque, idéal si tu veux relire chaque page).
  - Option B : script `pywikibot` / API MediaWiki avec ton compte Fandom (via mot de passe bot `Spécial:BotPasswords`) pour pousser par lots contrôlés avec résumés de modification propres et diff systématique.

---

## 5. Points de vigilance

1. **Évolution du format `.rdb` entre 2015 et 2021** : le code source C++ date d'Epic 9.1 alors que `Rappelz_FR.zip` date d'avril 2021. La Phase 2 inclura une vérification stricte de la taille des structures binaires avant de faire confiance aux valeurs extraites.
2. **Conventions de nommage Fandom** : harmoniser définitivement les apostrophes (`'` vs espace) et les majuscules dans les noms de modèles, et créer des redirections sur les anciens noms anglais pour ne casser aucun lien interne existant.
3. **Respect de l'API Fandom** : limiter la fréquence des requêtes (1–2 req/s max) et utiliser un `User-Agent` explicite lors de l'aspiration (Phase 3) et d'une éventuelle publication automatisée (Phase 6).
4. **Données post-2021** : pour les quelques compétences retouchées entre 2021 et 2026 sur les serveurs officiels, le Wiki US servira d'arbitre (avec marquage clair dans `audit_report.md` pour revue manuelle).

---

## Prochaine étape immédiate
Lancer la **Phase 0 + Phase 1** : créer `/data2/Rappelz/wiki_sync/` et écrire `01_extract_data_index.py` pour inspecter l'index `data.000` de `/data2/Rappelz/Rappelz_FR.zip` et extraire les `.rdb` de compétences et de textes FR.
