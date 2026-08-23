# Calepinage Sol — Design

Date : 2026-08-23
Statut : validé par l'utilisateur (en attente de relecture finale du fichier)

## Contexte et objectif

Modéliser une pièce à partir d'un relevé de murs (segments orientés, pas de
coordonnées brutes), calculer le calepinage d'un sol stratifié (rangées de
lames en quinconce, avec découpes en bord de pièce et autour d'obstacles), et
afficher le résultat lame par lame avec pygame. Le code du domaine
(géométrie + métier) doit être testable en isolation, sans dépendance à
pygame. Développement en TDD (domaine) puis BDD (comportements de haut
niveau) avant l'implémentation du rendu.

Données réelles d'une pièce (fournies par l'utilisateur, avec porte et une
zone annexe reliée) servent de jeu de données de démo et de premier cas de
test d'intégration. Le relevé manuel a un écart de fermeture résiduel connu
d'environ 10cm : la reconstruction du polygone ne doit pas lever d'erreur
bloquante tant que l'écart reste inférieur à 15cm (seuil configurable, avec
15cm comme valeur par défaut pour cette pièce).

## Renommage / infrastructure

- Le dossier de projet (actuellement `WelcomeScreen`, nom par défaut
  PyCharm) est renommé `calepinage-sol`.
- `git init` local + premier commit, puis création d'un dépôt GitHub
  **public** `calepinage-sol` sous le compte `dmissud` et push.
- Environnement Python : `.venv` local basé sur le Python système
  (3.14, compatible avec l'exigence 3.11+), dépendances installées dedans,
  interpréteur du `.venv` à configurer dans PyCharm (`.idea/misc.xml`).

## Structure de projet

```
calepinage-sol/
├── domain/
│   ├── __init__.py
│   ├── directions.py     # Direction, Turn
│   ├── room.py           # WallSegment, Room, Zone, DoorAnchor, Obstacle, PolygonResult
│   ├── plank.py          # Plank (VO)
│   ├── layout.py         # LayoutStrategy (ABC), NordSudLayoutStrategy, EstOuestLayoutStrategy, TransitionLine
│   ├── cutting_plan.py   # CuttingPlan, Row, RowSegment, PlankPiece, JointConflict
│   ├── csv_export.py     # sérialisation pure du plan de découpe
│   └── loader.py         # construction Room/Plank/Zone depuis un dict/JSON
├── rendering/
│   ├── __init__.py
│   ├── app.py             # boucle pygame (point d'entrée logique)
│   ├── view.py             # ViewTransform : zoom/pan, projection monde→écran
│   └── draw.py             # fonctions de dessin pures à partir du domaine
├── tests/
│   ├── domain/             # tests unitaires TDD (pytest)
│   │   ├── test_room.py
│   │   ├── test_plank.py
│   │   ├── test_layout.py
│   │   └── test_cutting_plan.py
│   └── features/           # scénarios BDD (pytest-bdd)
│       ├── room_polygon.feature / test_room_polygon.py
│       ├── multi_zone_layout.feature / test_multi_zone_layout.py
│       ├── joint_offset.feature / test_joint_offset.py
│       └── internal_obstacle.feature / test_internal_obstacle.py
├── data/
│   └── ma_piece.json       # données réelles fournies par l'utilisateur
├── main.py                  # charge data/ma_piece.json, lance rendering.app
├── pyproject.toml
├── README.md
└── .gitignore
```

## Conventions géométriques

- Repère : centimètres, NORD = +Y, EST = +X, origine au premier point du
  relevé.
- Un virage `DROITE` fait pivoter la direction courante de 90° horaire,
  `GAUCHE` de 90° antihoraire, `AUCUN` ne change pas la direction (continuité
  en ligne droite, ex. une porte dans un mur).
- Le virage porté par un `WallSegment` s'applique **avant** de parcourir ce
  segment (il détermine la direction du segment lui-même, pas celle du
  segment suivant). Vérifié empiriquement : c'est la seule convention qui
  referme le contour du jeu de données réel avec un écart d'environ 10cm ;
  la convention inverse (virage appliqué après le segment) donne un écart
  de ~540cm sur ce même jeu de données.
- Cette convention referme correctement le contour principal du jeu de
  données réel (essentiellement des `DROITE`, avec des paires
  `DROITE`/`GAUCHE` ponctuelles pour les décrochés « Bosse » et « Jog »).

## Modèle de domaine

### `directions.py`

```python
class Direction(Enum):
    NORD, SUD, EST, OUEST

class Turn(Enum):
    DROITE, GAUCHE, AUCUN
```
`Direction.turn(self, turn: Turn) -> Direction` calcule la nouvelle direction.

### `room.py`

- `WallSegment` (VO, frozen) : `label: str`, `turn: Turn`, `length_cm: float`,
  `is_door: bool = False`.
- `Room` (agrégat racine) : `start_direction: Direction`,
  `segments: tuple[WallSegment, ...]`, `zones: tuple[Zone, ...] = ()`.
  - `polygon(closure_tolerance_cm: float = 15.0) -> PolygonResult` :
    reconstruit les points en marchant segment par segment ; calcule
    `closure_gap_cm` (distance entre le point d'arrivée et le point de
    départ) ; renvoie `PolygonResult(points, closure_gap_cm, is_closed)`.
    `is_closed` est vrai tant que `closure_gap_cm <= closure_tolerance_cm`.
    Au-delà du seuil, lève `RoomDoesNotCloseError`. En dessous du seuil,
    aucune erreur n'est levée, même si l'écart est non nul (relevé manuel
    imparfait toléré).
  - `find_wall(label: str) -> WallSegment`.
- `DoorAnchor` (VO) : `wall_label: str`, `centered_on_opening: bool`,
  `opening_width_cm: float | None`.
- `Obstacle` (VO) : `origin_cm: Point`, `width_cm: float`, `depth_cm: float`
  — décroché rectangulaire interne (ex. gaine technique, pilier).
- `Zone` : séquence de `WallSegment` (comme `Room`), rattachée à la pièce
  principale par un `DoorAnchor`.
  - Factory `Zone.rectangular_annex(anchor, width_cm, depth_cm, direction,
    parent_polygon) -> Zone` : calcule le milieu de l'ouverture sur le mur
    ancré, la perpendiculaire, et génère les 4 `WallSegment` d'un rectangle
    accolé — reste cohérent avec le modèle (une Zone est toujours une
    séquence de segments), c'est un raccourci de construction pour le cas
    « pièce rectangulaire accolée » du jeu de données réel.

### `plank.py`

```python
@dataclass(frozen=True)
class Plank:
    length_cm: float
    width_cm: float
    thickness_mm: float
    min_edge_gap_mm: float
    min_joint_offset_fraction: float  # ex 0.333
```

### `layout.py`

```python
class LayoutStrategy(ABC):
    def row_advance_direction(self) -> Direction: ...
    def plank_axis_direction(self) -> Direction: ...

class NordSudLayoutStrategy(LayoutStrategy): ...   # lames // axe N-S, rangées progressent E-O
class EstOuestLayoutStrategy(LayoutStrategy): ...  # lames // axe E-O, rangées progressent N-S
```
Une `LayoutStrategy` est passée au service `CuttingPlan` avec une `Zone` et
une `Plank` (Strategy pattern pur, pas stockée sur l'entité). Chaque `Zone`
peut recevoir une stratégie différente (panachage).

`TransitionLine` (VO) : `point_a: Point`, `point_b: Point`, `zone_a: Zone`,
`zone_b: Zone` — calculée par le service applicatif quand deux zones
adjacentes ont des stratégies différentes, au niveau du mur/porte qui les
relie.

### `cutting_plan.py` (service applicatif)

Géométrie via **Shapely**, uniquement à l'intérieur de `domain/` (pas de
dépendance à pygame — Shapely reste une bibliothèque de calcul, l'exigence
d'isolation ne porte que sur pygame) :

1. `Zone.polygon()` → `shapely.Polygon`.
2. Jeu périphérique : `usable_area = polygon.buffer(-plank.min_edge_gap_mm / 10)`.
3. Obstacles internes : `usable_area = usable_area.difference(union(obstacles))`.
4. Bandes de rangée : pour chaque rangée `i`, bande = rectangle de largeur
   `plank.width_cm` perpendiculaire à l'axe de pose, intersectée avec
   `usable_area`. Le résultat (`Polygon` ou `MultiPolygon`) est décomposé en
   `RowSegment` — un par composante connexe, chacune avec un intervalle
   `[start_cm, end_cm]` le long de l'axe de pose. C'est ce mécanisme qui
   produit l'encoche autour d'un obstacle ou d'un décroché de mur.

Pose en quinconce sur 3 rangs :
- `offset_i = (i % 3) * (plank.length_cm / 3)` — motif cyclique qui respecte
  `min_joint_offset_fraction` par construction (⅓ ≥ 0.333 dans le jeu de
  données réel).
- Dans chaque `RowSegment` : lames entières puis une lame coupée en bout
  d'intervalle.
- Réutilisation de chute : la chute de fin de rangée `i` est proposée en
  début de rangée `i+1` seulement si sa longueur est
  `>= min_joint_offset_fraction * plank.length_cm` (sinon elle romprait la
  règle de décalage minimal, elle part en perte).

Sorties :
- `PlankPiece(length_cm: float, is_full: bool, is_offcut_reused: bool)`.
- `RowSegment(interval: tuple[float, float], pieces: list[PlankPiece])`.
- `Row(index: int, segments: list[RowSegment])`.
- `CuttingPlan(zone: Zone, strategy: LayoutStrategy, plank: Plank,
  rows: list[Row], full_planks_count: int, waste_margin_percent: float)`.
- `CuttingPlan.validate_joint_offsets() -> list[JointConflict]` — fonction
  pure de vérification, utilisée par le scénario BDD dédié.

### `csv_export.py`

Fonction pure `export_csv(plan: CuttingPlan) -> str` (ou vers un chemin) —
colonnes : `zone, rangee, segment, piece_index, longueur_cm, type` avec
`type ∈ {entiere, coupee, chute_reutilisee}`.

### `loader.py`

`room_from_dict(data: dict) -> Room`, `plank_from_dict(data: dict) -> Plank`,
`zones_from_dict(data: dict, room: Room) -> tuple[Zone, ...]` — construit le
modèle à partir du JSON fourni (`data/ma_piece.json`), y compris la zone
annexe via `Zone.rectangular_annex`.

## BDD (pytest-bdd) — scénarios avant le code

- `room_polygon.feature` : étant donné une pièce définie par une liste de
  murs, quand je demande le polygone, alors j'obtiens les coordonnées et un
  statut de bouclage — inclut le cas réel (écart ~10cm, tolérance 15cm, pas
  d'erreur).
- `multi_zone_layout.feature` : étant donné une pièce avec deux zones et
  deux stratégies différentes, quand je génère le calepinage, alors
  j'obtiens une `TransitionLine` au bon endroit et deux `CuttingPlan`
  cohérents.
- `joint_offset.feature` : étant donné une lame et un minimum de décalage,
  quand je génère les rangées, alors aucun joint de deux rangées adjacentes
  n'est à moins du minimum l'un de l'autre (`validate_joint_offsets()` ne
  renvoie aucun conflit).
- `internal_obstacle.feature` : étant donné un obstacle interne
  (décroché rectangulaire), quand je calcule les découpes, alors les
  rangées concernées ont une encoche calculée (des `RowSegment` distincts
  de part et d'autre de l'obstacle).

Les tests unitaires du domaine (`tests/domain/`, TDD sur `Room`, `Plank`,
`LayoutStrategy`, `CuttingPlan`) sont écrits avant ces scénarios BDD de plus
haut niveau.

## Rendu pygame (`rendering/`)

Aucune logique métier dans la boucle de rendu — consomme uniquement
`domain.CuttingPlan` et le recalcule à la demande.

- `view.py` : `ViewTransform` (échelle cm→px, offset de pan). Molette =
  zoom centré sur le curseur ; flèches/`WASD` = pan ; `+`/`-` = zoom
  clavier.
- `draw.py` : fonctions pures `draw_room(surface, polygon, view)`,
  `draw_plank_piece(surface, piece, view, color)`. Palette : lame entière /
  lame coupée / chute réutilisée en trois couleurs distinctes définies en
  constantes.
- `app.py` : boucle principale.
  - Survol souris → hit-test sur les rectangles de lames recalculés depuis
    le domaine → overlay texte avec la longueur exacte à couper.
  - Touche `Tab` → bascule `NordSudLayoutStrategy` ↔
    `EstOuestLayoutStrategy`, recalcule le `CuttingPlan` à la volée (le
    domaine étant pur, c'est un simple appel de fonction, pas de
    redémarrage du programme).
  - Touche `E` → exporte le plan de découpe courant en CSV via
    `domain/csv_export.py`, écrit dans `export/calepinage_<timestamp>.csv`.
- `main.py` (racine) : charge `data/ma_piece.json` via `domain.loader`,
  construit `Room`/`Plank`/`Zone`, lance `rendering.app.run(room, plank)`.

## Outillage

- `pyproject.toml` (PEP 621) : dépendances `pygame`, `shapely`, dépendances
  de dev `pytest`, `pytest-bdd`, `mypy`.
- `mypy --strict` sur tout le projet (`domain/`, `rendering/`, `tests/`) ;
  si les stubs `pygame` s'avèrent incomplets pour un appel précis dans
  `rendering/`, un `# type: ignore[...]` ciblé et justifié est acceptable
  localement, sans désactiver le mode strict pour le module entier.
- `.venv` local basé sur le Python système (3.14).
- `git init`, premier commit, dépôt GitHub public `calepinage-sol` sous le
  compte `dmissud`, push de la branche initiale.

## Hors périmètre (YAGNI)

- Pas de support de murs non orthogonaux (le relevé fourni n'a que des
  virages à 90°) — Shapely permettrait de l'ajouter plus tard sans
  changement de design.
- Pas de persistance (base de données, sauvegarde de projet) — le JSON de
  données et l'export CSV suffisent.
- Pas d'undo/redo ni d'édition interactive du relevé dans pygame — l'écran
  est un visualisateur, pas un éditeur.
