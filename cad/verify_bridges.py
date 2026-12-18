"""Check parts inside the bridges group omitted by the inter-group sweep."""
from itertools import combinations

from cad.movement.plates_bridges import build_bridges_and_jewels_parts


def verify_bridges():
    parts = build_bridges_and_jewels_parts()
    plates = [parts[name] for name in ("bridge_barrel", "bridge_winding", "bridge_train", "bridge_tourbillon_lower")]
    for plate in plates:
        if not plate.is_valid or len(plate.solids()) != 1:
            raise ValueError("A bridge is invalid or disconnected")
    pairs = 0
    maximum = 0.0
    for (name_a, a), (name_b, b) in combinations(parts.items(), 2):
        overlap = a & b
        volume = overlap.volume if overlap else 0.0
        if volume > 1e-6:
            raise ValueError(f"{name_a} / {name_b}: {volume:.9f} mm^3")
        maximum = max(maximum, volume)
        pairs += 1
    heads = parts["bridge_steel_screws"].solids()
    for screw in heads:
        bounds = screw.bounding_box()
        center = bounds.center()
        # The blind seat must have metal immediately beyond the underside.
        point = (center.X, center.Y, bounds.max.Z + 0.018)
        if sum(plate.is_inside(point) for plate in plates) != 1:
            raise ValueError(f"Missing or ambiguous screw seat at {point}")
    print(f"PASS: {pairs} internal pairs, max_vol={maximum:.9f} mm^3, {len(heads)} screw seats")


if __name__ == "__main__":
    verify_bridges()
