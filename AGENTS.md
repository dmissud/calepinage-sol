# AGENTS.md — calepinage-sol

Guide d'orientation pour un agent qui travaille sur ce projet. Complète
`README.md` (qui reste la référence "humaine" courte) et le design
détaillé dans `docs/superpowers/specs/2026-08-23-calepinage-sol-design.md`.

## Ce que fait le projet

Le projet modélise une pièce à partir d'un relevé de murs (angles droits
uniquement) et calcule le **calepinage** d'un sol stratifié : comment
disposer les lames en rangées, en quinconce, avec les découpes de bord
et de contournement d'obstacles. Le résultat est rendu visuellement
avec pygame et peut être exporté en CSV.

Domaine métier : pose de parquet/stratifié. Vocabulaire volontairement
en français car c'est celui du métier et de l'utilisateur (labels de
murs, directions NORD/SUD/EST/OUEST, "chute", "calepinage", "rangée",
"lame").

## Architecture en couches

```
domain/      -> logique pure (géométrie, règles de pose). Shapely OK,
                AUCUNE dépendance à pygame. Testable en isolation totale.
rendering/   -> pygame uniquement. Consomme domain/, ne contient AUCUNE
                règle métier (pas de calcul de calepinage ici).
main.py      -> point d'entrée : charge data/ma_piece.json puis appelle
                rendering.app.run(...).
data/        -> jeux de données JSON (relevés de pièces réelles).
tests/       -> tests unitaires (tests/domain, tests/rendering) et
                scénarios BDD (tests/features, pytest-bdd).
docs/        -> spec de conception détaillée.
```

Cette séparation est structurelle et volontaire : ne jamais faire
dépendre `domain/` de pygame, et ne jamais mettre de règle de
calepinage dans `rendering/`.

## Modules de `domain/` et leur rôle

- **`directions.py`** — `Direction` (NORD/EST/SUD/OUEST) et `Turn`
  (DROITE/GAUCHE/AUCUN). `Direction.turn(turn)` fait pivoter une
  direction. Base de toute la géométrie du projet.

- **`room.py`** — modélisation géométrique :
  - `WallSegment(label, turn, length_cm, is_door=False)` : un mur relevé
    sur le terrain, comme une tortue LOGO (le `turn` s'applique **avant**
    de parcourir le segment — convention validée sur les données réelles,
    avec un écart de fermeture ~10.77cm sur `data/ma_piece.json`).
  - `Room(start_direction, segments)` et `Zone(label, start_direction,
    segments, anchor, origin_cm)` — une `Zone` est une pièce ou une
    sous-pièce (annexe) qui peut se dessiner via `.polygon()`.
  - `Zone.rectangular_annex(...)` — construit une annexe rectangulaire
    accrochée à un mur du parent (porte), dans un sens
    (`AnnexDirection.PERPENDICULAIRE_EXTERIEUR/INTERIEUR`).
  - Attention : le sens de rotation (CW/CCW) d'un polygone n'est **pas**
    garanti identique entre la pièce principale et une annexe — toujours
    le détecter via l'aire signée (shoelace), jamais le supposer.
  - `RoomDoesNotCloseError` si le polygone ne se referme pas dans la
    tolérance.

- **`plank.py`** — `Plank(length_cm, width_cm, thickness_mm,
  min_edge_gap_mm, min_joint_offset_fraction)` : caractéristiques d'une
  lame et contraintes de pose (jeu en bordure, décalage minimal de
  joint entre rangées, exprimé en fraction de la longueur de lame).

- **`layout.py`** — stratégies de pose :
  - `LayoutStrategy` (ABC) expose `row_advance_direction()` (axe le
    long duquel les rangées s'empilent) et `plank_axis_direction()`
    (axe le long duquel les lames d'une rangée se posent, et depuis
    quelle extrémité).
  - `NordSudLayoutStrategy` : rangées le long de EST, lames posées en
    partant du NORD (`plank_axis_direction() -> SUD`, convention
    "avance vers X, démarre à l'opposé de X").
  - `EstOuestLayoutStrategy` : rangées le long de SUD, lames posées en
    partant de l'OUEST (`plank_axis_direction() -> EST`).
  - `TransitionLine` / `build_transition_line(...)` : ligne de
    jonction visuelle entre la pièce principale et une annexe, sur le
    mur d'ancrage (porte).

- **`cutting_plan.py`** — le cœur de l'algorithme, le fichier le plus
  dense du projet. Notions clés :
  - `PlankPiece(length_cm, is_full, is_offcut_reused)` : une pièce de
    lame posée.
  - `RowSegment(interval, pieces, piece_shapes)` : `piece_shapes` porte
    un polygone Shapely **par pièce individuelle**, découpé par
    intersection avec la surface utilisable (`_usable_area`) — c'est ce
    qui permet de gérer correctement les encoches internes (type
    "bosse"/"jog") qu'une simple largeur de bande ne peut pas capturer.
  - `Row(index, segments)` — une rangée peut compter plusieurs segments
    disjoints si un obstacle ou une encoche la coupe en morceaux.
  - **Règles physiques dures** (non négociables, appliquées
    inconditionnellement) :
    - largeur minimale de rangée : `_MIN_ROW_WIDTH_CM = 8.0` — si le
      reste d'une division en rangées est < 8cm, le manque est réparti
      sur la **première et la dernière rangée** (`_row_layout`,
      `split_ends`), pas sur les deux dernières rangées adjacentes :
      deux rangées trop fines côte à côte seraient impossibles à
      assembler (rives trop étroites l'une contre l'autre), donc elles
      sont volontairement séparées par les rangées de largeur pleine
      entre les deux.
    - longueur minimale de pièce coupée : `plank.min_joint_offset_fraction`
      × longueur de lame — une pièce de fin de rangée trop courte est
      corrigée par `_enforce_minimum_piece_length`, qui **emprunte à la
      lame de tête**, jamais à une lame pleine du milieu (voir la règle
      d'accroche ci-dessous).
  - **Règle de cycle de pose en quinconce** (prime sur tout le reste,
    décision utilisateur explicite : "le cycle prime") :
    `_cycle_leading_piece(row_index, plank)` — rangée 0 démarre par une
    lame entière, rangée 1 par 1/3 de lame, rangée 2 par 2/3, puis le
    cycle recommence (`row_index % 3`). Le cycle s'applique
    **même s'il crée un conflit de joint** avec la rangée précédente.
    Seule la **réutilisation de chute** (`_choose_leading_piece`) reste
    optionnelle et est écartée si elle créerait un conflit de joint —
    elle n'est tentée que si la chute de la rangée précédente est
    proche (±10% de la longueur de lame) d'1/3 ou 2/3
    (`_is_close_to_third_or_two_thirds`).
  - **Règle d'accroche mécanique (bords usinés)** : une lame coupée n'a
  qu'un seul bord usinable (le bord "factory", avec le profil
  d'emboîtement) — le bord coupé ne peut s'accrocher qu'à un mur, jamais à
  une autre lame. Une rangée ne peut donc contenir **au plus 2 lames
  coupées : une en tête (contre le mur de départ), une en fin (contre le
  mur d'arrivée)** — jamais deux lames coupées adjacentes, et jamais de
  lame coupée entre deux lames pleines. `_enforce_minimum_piece_length`
  respecte cette règle en empruntant la longueur manquante à la lame de
  tête (ou en fusionnant tête+fin en une seule lame coupée aux deux murs
  si la tête ne peut pas fournir assez sans devenir elle-même trop
  courte) — ne jamais réintroduire une logique qui couperait une lame
  pleine du milieu de la rangée pour résoudre ce problème.
- Le sens de remplissage d'une rangée dépend de
    `plank_axis_direction()` : `_plank_axis_is_reversed(strategy)` est
    vrai pour SUD/OUEST, et inverse le calcul du curseur partout
    (`_build_row`, `_interior_joint_positions`, etc.) — c'est ce qui
    fait démarrer les lames au NORD en mode Nord-Sud et à l'OUEST en
    mode Est-Ouest.
  - `CuttingPlan.validate_joint_offsets()` détecte les conflits de
    joint restants entre rangées adjacentes (`JointConflict`).
  - `build_cutting_plan(zone, strategy, plank, obstacles=())` est le
    point d'entrée : calcule la surface utilisable, découpe en
    rangées, construit chaque `Row`, agrège `full_planks_count` et
    `waste_margin_percent`.

- **Seuil de porte** — un `WallSegment` avec `is_door=True` peut porter
  `door_thickness_cm` (ex. 7cm, épaisseur du dormant/seuil). Ce seuil doit
  toujours être couvert par une lame :
  - `_usable_area` "ponte" la zone qui porte le segment de porte à travers
    le mur, vers l'extérieur, sur `door_thickness_cm` (`_door_bridge`) — le
    seuil appartient donc à la zone qui déclare le segment (en pratique la
    pièce principale, car les segments auto-générés d'une annexe
    n'ont jamais `is_door=True`).
  - `Zone.rectangular_annex(..., door_thickness_cm=...)` recule d'autant le
    point de départ de l'annexe, pour qu'elle démarre exactement là où le
    pont de la pièce principale s'arrête (pas de recouvrement, pas de trou).
  - `loader.zones_from_dict` lit `door_thickness_cm` sur le mur d'ancrage
    (`room.find_wall(...)`) et le transmet à `rectangular_annex`.
  - Uniquement quand les deux zones utilisent la **même**
    `EstOuestLayoutStrategy` (mode 2), les rangées doivent en plus rester
    en continuité visuelle à travers la porte (même bande de hauteur des
    deux côtés) : `build_cutting_plan(..., axis_origin_override=...)`
    permet de forcer l'origine de bande de l'annexe sur celle, déjà
    calculée, de la pièce principale (`row_axis_origin_cm`) — câblé dans
    `rendering/app.py:build_plans()`. Ce n'est **pas** nécessaire pour
    `NordSudLayoutStrategy` (le mur partagé est parallèle à l'axe des
    rangées de ce côté-là, elles s'alignent déjà naturellement), ni quand
    les deux zones ont des stratégies différentes (modes 4/5).

- **`csv_export.py`** — `export_csv(plan)` sérialise un `CuttingPlan`
  en CSV (une ligne par pièce posée).

- **`loader.py`** — désérialise le JSON de `data/*.json` :
  `plank_from_dict`, `room_from_dict`, `zones_from_dict(data, room)`.

## Modules de `rendering/`

- **`view.py`** — `ViewTransform` : conversion monde(cm)↔écran(px),
  pan, zoom centré sur un point. Pas de logique métier.
- **`draw.py`** — primitives de dessin pygame : contour de pièce,
  pièces de lame (polygones réels, pas des rectangles — nécessaire
  pour les encoches), étiquettes de rangée (`row_label`, base36 :
  0-9, A-Z, puis 2 caractères), légende (`draw_legend`, affiche le
  mode courant + le nombre de lames entières), cotes de murs
  (`draw_wall_measurements` — trait fin type "cote d'architecte" avec
  ligne d'attache et libellé déporté à l'extérieur du polygone ; le
  sens "extérieur" est déterminé via l'aire signée du polygone, donc
  correct même si une zone a un winding différent de la pièce
  principale).
- **`app.py`** — boucle principale pygame (`run(room, plank, zones)`).
  - `DisplayMode` / `_DISPLAY_MODES` : 5 modes cyclés par **Tab** :
    - `0` — plan seul, pas de lames (affiche les cotes de murs).
    - `1` — Nord-Sud partout.
    - `2` — Est-Ouest partout.
    - `4` — Nord-Sud pièce principale / Est-Ouest annexe.
    - `5` — Est-Ouest pièce principale / Nord-Sud annexe.
    - Les cotes de murs ne s'affichent qu'en mode 0.
  - Touches : `Tab` change de mode, `E` exporte le CSV courant dans
    `export/`, `+`/`-`/molette zooment (centrés sur la souris),
    flèches/`WASD` pour le pan.
  - Survol d'une pièce à la souris → affiche ses dimensions.

## Conventions et pièges connus (à ne pas re-casser)

- **Le `turn` d'un `WallSegment` s'applique avant de parcourir le
  segment**, pas après. C'est contre-intuitif mais validé sur les
  données réelles (`data/ma_piece.json`) : l'autre sens donne un écart
  de fermeture de ~537cm au lieu de ~10.77cm.
- **Ne jamais supposer le sens de rotation d'un polygone.** La pièce
  principale et une annexe (`Zone.rectangular_annex`) peuvent avoir un
  winding différent (CW vs CCW). Toujours le calculer via l'aire
  signée (voir `_polygon_signed_area` dans `draw.py`).
- **La numérotation base36 des rangées (0-9, A-Z, puis 2 caractères)
  est volontaire et ne doit pas être "corrigée"** — un problème de
  rangée "invisible" ou confuse est presque toujours un problème de
  **lame trop fine ou trop courte** (règles des 8cm / 1/3 de longueur
  dans `cutting_plan.py`), pas un problème d'alphabet d'étiquettes.
  Diagnostiquer dans ce sens avant de toucher à `row_label`.
- **Le cycle de pose (plein / 1/3 / 2/3) est une règle absolue** :
  décision utilisateur explicite ("le cycle prime"). Ne pas
  réintroduire de recherche multi-candidats qui sacrifierait le cycle
  pour éviter un conflit de joint — seule la réutilisation de chute
  (optionnelle par nature) doit rester sensible aux conflits.
- **`domain/` ne doit jamais importer pygame.** `rendering/` ne doit
  jamais contenir de règle de calepinage/géométrie métier — seulement
  de la présentation.

## Développement

```bash
source .venv/bin/activate        # ou .venv/bin/python directement
pytest -q                        # 101 tests au moment de la rédaction
mypy --strict domain rendering   # tolérance zéro warning
python main.py                   # lance la démo pygame sur data/ma_piece.json
```

- **TDD strict** est la pratique attendue sur ce projet (voir la skill
  `superpowers:test-driven-development`) : test qui échoue d'abord,
  puis code minimal, puis refactor à vert.
- Toute correction de comportement doit être **vérifiée visuellement**
  (capture pygame) en plus des tests unitaires quand elle touche le
  rendu — les bugs les plus subtils de ce projet (recouvrement
  d'encoche, mesures mal placées, cycle silencieusement écrasé) n'ont
  été visibles qu'à l'écran, pas dans les tests.
- Scénarios BDD dans `tests/features/*.feature` (pytest-bdd) :
  `room_polygon`, `joint_offset`, `internal_obstacle`,
  `multi_zone_layout` — couvrent les comportements de bout en bout.

## Workflow git

Le dépôt suit **git-flow** : branches `main`/`develop`, features sur
`feature/*` via `git flow feature start/finish`. Ne pas committer
directement sur `main`.
