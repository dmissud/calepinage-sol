import time
from pathlib import Path

import pygame

from domain.csv_export import export_csv
from domain.cutting_plan import CuttingPlan, build_cutting_plan
from domain.layout import EstOuestLayoutStrategy, LayoutStrategy, NordSudLayoutStrategy
from domain.plank import Plank
from domain.room import DoorAnchor, Point, Room, Zone
from rendering.draw import PlacedPiece, compute_placed_pieces, draw_plank_piece, draw_room, piece_color
from rendering.view import ViewTransform

_EXPORT_DIR = Path("export")
_PAN_STEP_PX = 20.0
_ZOOM_STEP = 1.1
_INITIAL_VIEW_MARGIN_RATIO = 0.9
_WINDOW_SIZE = (1000, 800)


def _zone_from_room(room: Room, label: str) -> Zone:
    return Zone(
        label=label,
        start_direction=room.start_direction,
        segments=room.segments,
        anchor=DoorAnchor(wall_label=room.segments[0].label, centered_on_opening=True),
    )


def _initial_view(points: tuple[Point, ...], surface_size: tuple[int, int]) -> ViewTransform:
    xs = [point.x for point in points]
    ys = [point.y for point in points]
    room_width_cm = max(xs) - min(xs)
    room_height_cm = max(ys) - min(ys)
    center_x = (min(xs) + max(xs)) / 2
    center_y = (min(ys) + max(ys)) / 2
    width, height = surface_size
    scale = _INITIAL_VIEW_MARGIN_RATIO * min(
        width / room_width_cm if room_width_cm else 1.0,
        height / room_height_cm if room_height_cm else 1.0,
    )
    return ViewTransform(
        scale_px_per_cm=scale,
        offset_px=(
            width / 2 - center_x * scale,
            height / 2 + center_y * scale,
        ),
    )


def _piece_screen_rect(placed: PlacedPiece, view: ViewTransform) -> pygame.Rect:
    x, y, width, height = placed.rect_cm
    corner_a = view.world_to_screen(Point(x, y))
    corner_b = view.world_to_screen(Point(x + width, y + height))
    left = min(corner_a[0], corner_b[0])
    top = min(corner_a[1], corner_b[1])
    return pygame.Rect(left, top, abs(corner_b[0] - corner_a[0]), abs(corner_b[1] - corner_a[1]))


def _hit_test(
    placed_pieces: list[PlacedPiece], view: ViewTransform, mouse_pos: tuple[int, int]
) -> PlacedPiece | None:
    for placed in placed_pieces:
        if _piece_screen_rect(placed, view).collidepoint(mouse_pos):
            return placed
    return None


def _export_plan(plan: CuttingPlan) -> Path:
    _EXPORT_DIR.mkdir(exist_ok=True)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    path = _EXPORT_DIR / f"calepinage_{timestamp}.csv"
    path.write_text(export_csv(plan))
    return path


def run(room: Room, plank: Plank) -> None:
    pygame.init()
    screen = pygame.display.set_mode(_WINDOW_SIZE, pygame.RESIZABLE)
    pygame.display.set_caption("Calepinage sol")
    font = pygame.font.SysFont(None, 20)
    clock = pygame.time.Clock()

    zone = _zone_from_room(room, "Pièce principale")
    strategies: list[LayoutStrategy] = [NordSudLayoutStrategy(), EstOuestLayoutStrategy()]
    strategy_index = 0
    plan = build_cutting_plan(zone=zone, strategy=strategies[strategy_index], plank=plank)
    polygon = zone.polygon()
    view = _initial_view(polygon.points, screen.get_size())

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_TAB:
                    strategy_index = (strategy_index + 1) % len(strategies)
                    plan = build_cutting_plan(
                        zone=zone, strategy=strategies[strategy_index], plank=plank
                    )
                elif event.key == pygame.K_e:
                    _export_plan(plan)
                elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                    view = view.zoomed_at(pygame.mouse.get_pos(), _ZOOM_STEP)
                elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    view = view.zoomed_at(pygame.mouse.get_pos(), 1.0 / _ZOOM_STEP)
            elif event.type == pygame.MOUSEWHEEL:
                factor = _ZOOM_STEP if event.y > 0 else 1.0 / _ZOOM_STEP
                view = view.zoomed_at(pygame.mouse.get_pos(), factor)

        keys = pygame.key.get_pressed()
        dx = dy = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            dx += _PAN_STEP_PX
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            dx -= _PAN_STEP_PX
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            dy += _PAN_STEP_PX
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            dy -= _PAN_STEP_PX
        if dx or dy:
            view = view.panned(dx, dy)

        screen.fill((250, 250, 245))
        draw_room(screen, polygon, view)
        placed_pieces = compute_placed_pieces(plan)
        for placed in placed_pieces:
            draw_plank_piece(screen, placed, view, piece_color(placed.piece))

        mouse_pos = pygame.mouse.get_pos()
        hovered = _hit_test(placed_pieces, view, mouse_pos)
        if hovered is not None:
            label = f"{hovered.piece.length_cm:.1f} cm"
            text = font.render(label, True, (0, 0, 0), (255, 255, 255))
            screen.blit(text, (mouse_pos[0] + 12, mouse_pos[1] + 12))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
