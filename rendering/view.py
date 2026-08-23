from dataclasses import dataclass

from domain.room import Point


@dataclass(frozen=True)
class ViewTransform:
    scale_px_per_cm: float
    offset_px: tuple[float, float]

    def world_to_screen(self, point: Point) -> tuple[float, float]:
        return (
            point.x * self.scale_px_per_cm + self.offset_px[0],
            self.offset_px[1] - point.y * self.scale_px_per_cm,
        )

    def screen_to_world(self, screen_point: tuple[float, float]) -> Point:
        return Point(
            (screen_point[0] - self.offset_px[0]) / self.scale_px_per_cm,
            (self.offset_px[1] - screen_point[1]) / self.scale_px_per_cm,
        )

    def panned(self, dx_px: float, dy_px: float) -> "ViewTransform":
        return ViewTransform(
            scale_px_per_cm=self.scale_px_per_cm,
            offset_px=(self.offset_px[0] + dx_px, self.offset_px[1] + dy_px),
        )

    def zoomed_at(self, screen_point: tuple[float, float], factor: float) -> "ViewTransform":
        world_point = self.screen_to_world(screen_point)
        new_scale = self.scale_px_per_cm * factor
        return ViewTransform(
            scale_px_per_cm=new_scale,
            offset_px=(
                screen_point[0] - world_point.x * new_scale,
                screen_point[1] + world_point.y * new_scale,
            ),
        )
