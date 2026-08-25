import time
from pathlib import Path
from typing import NamedTuple

import pygame

from domain.csv_export import export_csv
from domain.cutting_plan import CuttingPlan, build_cutting_plan, row_axis_origin_cm
from domain.layout import (
    EstOuestLayoutStrategy,
    LayoutStrategy,
    NordSudLayoutStrategy,
    TransitionLine,
    build_transition_line,
)
from domain.plank import Plank
from domain.room import DoorAnchor, Point, PolygonResult, Room, Zone
from rendering.draw import (
    PlacedPiece,
    compute_placed_pieces,
    draw_legend,
    draw_plank_piece,
    draw_room,
    draw_row_label,
    draw_transition_line,
    draw_wall_measurements,
    piece_color,
    piece_dimensions_cm,
    row_label,
)
from rendering.view import ViewTransform

_EXPORT_DIR = Path("export")
_PAN_STEP_PX = 20.0
_ZOOM_STEP = 1.1
_INITIAL_VIEW_MARGIN_RATIO = 0.9
_WINDOW_SIZE = (1000, 800)


class DisplayMode(NamedTuple):
    label: str
    show_pieces: bool
    main_strategy: LayoutStrategy
    annexe_strategy: LayoutStrategy


_DISPLAY_MODES: list[DisplayMode] = [
    DisplayMode(
        "0 : plan seul (pas de lames)", False, NordSudLayoutStrategy(), NordSudLayoutStrategy()
    ),
    DisplayMode("1 : Nord-Sud pour tout", True, NordSudLayoutStrategy(), NordSudLayoutStrategy()),
    DisplayMode("2 : Est-Ouest pour tout", True, EstOuestLayoutStrategy(), EstOuestLayoutStrategy()),
    DisplayMode(
        "3 : Nord-Sud pièce principale, Est-Ouest petite pièce",
        True,
        NordSudLayoutStrategy(),
        EstOuestLayoutStrategy(),
    ),
    DisplayMode(
        "4 : Est-Ouest pièce principale, Nord-Sud petite pièce",
        True,
        EstOuestLayoutStrategy(),
        NordSudLayoutStrategy(),
    ),
]


def _zone_from_room(room: Room, label: str) -> Zone:
    return Zone(
        label=label,
        start_direction=room.start_direction,
        segments=room.segments,
        anchor=DoorAnchor(wall_label=room.segments[0].label, centered_on_opening=True),
    )


def _initial_view(
    polygons: list[PolygonResult], surface_size: tuple[int, int]
) -> ViewTransform:
    points = [point for polygon in polygons for point in polygon.points]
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
    screen_points = [
        view.world_to_screen(Point(x, y)) for shape in placed.shapes_cm for x, y in shape
    ]
    xs = [point[0] for point in screen_points]
    ys = [point[1] for point in screen_points]
    return pygame.Rect(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))


def _hit_test(
    placed_pieces: list[PlacedPiece], view: ViewTransform, mouse_pos: tuple[int, int]
) -> PlacedPiece | None:
    for placed in placed_pieces:
        if _piece_screen_rect(placed, view).collidepoint(mouse_pos):
            return placed
    return None


def _row_label_positions(plan: CuttingPlan) -> list[tuple[str, Point]]:
    positions: list[tuple[str, Point]] = []
    for row in plan.rows:
        if not row.segments or not row.segments[0].pieces or not row.segments[0].piece_shapes[0]:
            continue
        shape = row.segments[0].piece_shapes[0][0]
        centroid_x = sum(point[0] for point in shape) / len(shape)
        centroid_y = sum(point[1] for point in shape) / len(shape)
        positions.append((row_label(row.index), Point(centroid_x, centroid_y)))
    return positions


def _export_plans(plans: list[CuttingPlan]) -> Path:
    _EXPORT_DIR.mkdir(exist_ok=True)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    path = _EXPORT_DIR / f"calepinage_{timestamp}.csv"
    lines: list[str] = []
    for index, plan in enumerate(plans):
        plan_lines = export_csv(plan).splitlines()
        lines.extend(plan_lines if index == 0 else plan_lines[1:])
    path.write_text("\n".join(lines) + "\n")
    return path


def run(room: Room, plank: Plank, zones: tuple[Zone, ...] = ()) -> None:
    pygame.init()
    screen = pygame.display.set_mode(_WINDOW_SIZE, pygame.RESIZABLE)
    pygame.display.set_caption("Calepinage sol")
    font = pygame.font.SysFont(None, 20)
    clock = pygame.time.Clock()

    main_zone = _zone_from_room(room, "Pièce principale")
    render_zones = [main_zone, *zones]
    polygons = [zone.polygon() for zone in render_zones]
    transitions: list[TransitionLine] = [
        build_transition_line(zone_a=main_zone, zone_b=zone, parent_room=room)
        for zone in zones
    ]

    mode_index = 1

    def build_plans() -> list[CuttingPlan]:
        mode = _DISPLAY_MODES[mode_index]
        plans = [build_cutting_plan(zone=main_zone, strategy=mode.main_strategy, plank=plank)]
        # même stratégie des deux côtés d'une porte -> les rangées doivent
        # rester en continuité visuelle entre la pièce principale et l'annexe.
        shared_origin = (
            row_axis_origin_cm(main_zone, plank, mode.main_strategy)
            if isinstance(mode.main_strategy, EstOuestLayoutStrategy)
            and isinstance(mode.annexe_strategy, EstOuestLayoutStrategy)
            else None
        )
        plans.extend(
            build_cutting_plan(
                zone=zone,
                strategy=mode.annexe_strategy,
                plank=plank,
                axis_origin_override=shared_origin,
            )
            for zone in zones
        )
        return plans

    plans = build_plans()
    view = _initial_view(polygons, screen.get_size())

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_TAB:
                    mode_index = (mode_index + 1) % len(_DISPLAY_MODES)
                    plans = build_plans()
                elif event.key == pygame.K_e:
                    _export_plans(plans)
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

        current_mode = _DISPLAY_MODES[mode_index]

        screen.fill((250, 250, 245))
        for polygon, zone in zip(polygons, render_zones):
            draw_room(screen, polygon, view)
            if not current_mode.show_pieces:
                draw_wall_measurements(screen, polygon, zone.segments, view, font)

        all_placed_pieces: list[PlacedPiece] = []
        if current_mode.show_pieces:
            for plan in plans:
                placed_pieces = compute_placed_pieces(plan)
                all_placed_pieces.extend(placed_pieces)
                for placed in placed_pieces:
                    draw_plank_piece(screen, placed, view, piece_color(placed.piece))
                for label, position_cm in _row_label_positions(plan):
                    draw_row_label(screen, font, label, position_cm, view)

        for transition in transitions:
            draw_transition_line(screen, transition, view)

        mouse_pos = pygame.mouse.get_pos()
        hovered = _hit_test(all_placed_pieces, view, mouse_pos)
        if hovered is not None:
            length_cm, width_cm = piece_dimensions_cm(hovered)
            label = f"{length_cm:.1f} x {width_cm:.1f} cm"
            text = font.render(label, True, (0, 0, 0), (255, 255, 255))
            screen.blit(text, (mouse_pos[0] + 12, mouse_pos[1] + 12))

        total_planks_used = sum(plan.total_planks_used for plan in plans)
        per_zone_counts = tuple((plan.zone.label, plan.total_planks_used) for plan in plans)
        draw_legend(screen, font, current_mode.label, total_planks_used, per_zone_counts)

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
