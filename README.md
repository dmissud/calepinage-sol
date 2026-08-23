# calepinage-sol

Modélise une pièce à partir de son relevé de murs, calcule le calepinage
d'un sol stratifié (rangées de lames en quinconce, découpes de bord et
d'obstacles), et affiche le résultat lame par lame avec pygame.

La logique de géométrie et de calepinage vit dans `domain/`, sans aucune
dépendance à pygame — testable en isolation. `rendering/` ne fait que
consommer le domaine pour l'afficher.

Voir le design complet : [`docs/superpowers/specs/2026-08-23-calepinage-sol-design.md`](docs/superpowers/specs/2026-08-23-calepinage-sol-design.md).

## Développement

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/mypy
```

## Lancer la démo

```bash
.venv/bin/python main.py
```
