from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from marbles_pipeline import world


def _decode(ring: list[int]) -> list[tuple[float, float]]:
    x, y = ring[0], ring[1]
    pts = [(x, y)]
    for k in range(2, len(ring), 2):
        x, y = x + ring[k], y + ring[k + 1]
        pts.append((x, y))
    return [(a / world.SCALE, b / world.SCALE) for a, b in pts]


def test_ring_round_trip_and_orientation() -> None:
    square = orient(Polygon([(0, 0), (0, 10), (10, 10), (10, 0)]), sign=-1.0)
    ring = world._ring(square.exterior.coords)
    assert ring is not None
    pts = _decode(ring)
    assert pts[0] == pts[-1] == (0.0, 0.0)
    # Clockwise in (lon, lat): negative signed area.
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False))
    assert area < 0


def test_degenerate_rings_are_dropped() -> None:
    assert world._ring([(0, 0), (0.01, 0.01), (0, 0)]) is None


def test_codes_follow_the_un() -> None:
    assert world._code({"ISO_A3": "-99", "ISO_A3_EH": "-99", "ADM0_A3": "KOS"}) == "XKX"
    assert world._code({"ISO_A3": "-99", "ISO_A3_EH": "FRA", "ADM0_A3": "FRA"}) == "FRA"


def test_turned_over_rings_are_dropped() -> None:
    anticlockwise = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
    assert world._ring(anticlockwise) is None
    assert world._ring(anticlockwise, exterior=False) is not None
