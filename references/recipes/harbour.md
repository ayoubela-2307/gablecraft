# Recipe: harbour

A small working harbour: a stone quay with bollards, steps down to the water and a derrick, a wooden
jetty on piles with a T-head, a rubble breakwater with a light at its end, a fish shed, and boats:
a sailing boat and a rowing boat at the jetty, another sailing boat at anchor with its sail furled.

## Steps

1. **Sea and land:** water from the bed to the surface (`SEA`, y 0), sand and gravel under it; the land behind the quay rises gently (`terrain` with a `heightmap`).
2. **Quay:** a solid wall of mixed stone bricks from the bed to `QUAY` (2 above the water), paved on top, its edge in a smoother stone; bollards on the edge and a flight of steps down to the water.
3. **Jetty:** a deck one block below the quay (one stair down from it), 3 wide, on log piles every 4 blocks that stand one block above the deck on both sides; a wider head at the end.
4. **Breakwater:** a rubble mound with a paved walk on top, boulders on the sea side, a lamp at its head.
5. **Boats:** `props.boat` with `(x, z)` at the middle of the stern and `y = SEA`; keep 2 blocks of water under a sailing boat and a free block between a hull and a pile.
6. **Life on the quay:** a derrick, crates, barrels, a cart, nets (cobwebs), lamp posts, a fish shed; a few trees up the slope.

```python
from mcbuild import Build, Material, nature, props
from mcbuild.families import family


def build(width=60, sea=30, seed=0, wood="spruce"):
    W = width // 2
    BED, SEA, QUAY = -4, 0, 2                         # sea bed, water surface, top of the quay
    f = family(wood)
    wall = Material([("stone_bricks", 4), ("mossy_stone_bricks", 2), ("cracked_stone_bricks", 1), ("andesite", 1)], seed=seed)
    paving = Material([("cobblestone", 3), ("andesite", 2), ("stone", 1), ("gravel", 1)], scale=2.0, seed=seed + 1)
    rubble = Material([("andesite", 2), ("stone", 2), ("cobblestone", 2), ("tuff", 1), ("mossy_cobblestone", 1)], scale=2.0, seed=seed + 2)
    bed = Material([("sand", 3), ("gravel", 1), ("clay", 1)], scale=3.0, seed=seed + 3)
    b = Build("harbour")

    def slope(x, z):                                  # flat behind the quay, then rising inland
        return QUAY + max(0, (-11 - z) // 3)

    ground = nature.terrain(b, -W, -26, W, -1, QUAY, 1, heightmap=slope, seed=seed)
    for x in range(-W, W + 1):                        # the sea
        for z in range(0, sea + 1):
            b.fill(x, BED - 2, z, x, BED - 1, z, "stone")
            b.set(x, BED, z, bed(x, BED, z))
            b.fill(x, BED + 1, z, x, SEA, z, "water")
    for x in range(-W, W + 1):                        # the quay
        for z in range(-7, 0):
            for y in range(BED, QUAY):
                if z == -1 or y >= 0:
                    b.set(x, y, z, wall(x, y, z))
            b.set(x, QUAY, z, "polished_andesite" if z == -1 else paving(x, QUAY, z))
            ground[(x, z)] = QUAY

    # jetty: 3 wide, one stair below the quay, piles every 4 blocks, a T-head
    jx, jl = -4, min(16, sea - 8)
    b.fill(jx - 1, SEA + 1, 0, jx + 1, SEA + 1, jl, f.planks)
    b.fill(jx - 4, SEA + 1, jl - 2, jx + 4, SEA + 1, jl, f.planks)
    for x in range(jx - 1, jx + 2):
        b.set(x, QUAY, 0, f"{f.stairs}[facing=north,half=bottom]")
    piles = [(jx + s * 2, z) for z in range(3, jl - 2, 4) for s in (-1, 1)] + [(jx + s * 5, z) for z in (jl - 2, jl) for s in (-1, 1)]
    for i, (x, z) in enumerate(piles):
        b.fill(x, BED + 1, z, x, SEA + 2, z, f"{f.log}[axis=y]")
        if i % 3 == 0:
            b.set(x, SEA + 3, z, "lantern[hanging=false]")
    b.set(jx - 3, SEA + 2, jl, "barrel[facing=up]")
    b.set(jx + 3, SEA + 2, jl, "barrel[facing=up]")
    b.set(jx + 2, SEA + 2, jl - 1, "cobweb")         # a net drying

    # steps down to the water, cut into the quay edge east of the jetty
    sx = jx + 10
    for i in range(QUAY - SEA + 1):
        y = QUAY - i
        for yy in range(y + 1, QUAY + 1):
            b.set(sx + i, yy, -1, "water" if yy <= SEA else "air")
        b.set(sx + i, y, -1, f"stone_brick_stairs[facing=west,half=bottom,waterlogged={'true' if y <= SEA else 'false'}]")
    for x in range(-W + 3, W - 8, 6):                 # bollards, clear of the jetty and the steps
        if abs(x - jx) > 2 and not sx - 1 <= x <= sx + 3:
            b.set(x, QUAY + 1, -1, "polished_blackstone_wall")

    # breakwater on the east: rubble from the bed, a paved walk, boulders on the sea side, a lamp at its head
    head = sea - 7
    for x in range(W - 7, W + 1):
        for z in range(0, head + 1):
            top = SEA + 2 if W - 5 <= x <= W - 3 else SEA + 1 if x in (W - 6, W - 2) else SEA
            for y in range(BED, top + 1):
                b.set(x, y, z, rubble(x, y, z))
            if W - 5 <= x <= W - 3:
                b.set(x, top, z, paving(x, top, z))
            if x >= W - 1 and (x + z) % 3 == 0:
                b.set(x, SEA + 1, z, "mossy_cobblestone" if z % 2 else "cobblestone")
    props.lamp_post(b, W - 4, SEA + 3, head, style="double", wood=wood, height=5, facing="east")

    # boats: sterns towards the quay, bows to the open sea
    props.boat(b, jx + 8, SEA, 3, "south", kind="sail", wood=wood, paint="mangrove")   # clear of the head and its piles
    props.boat(b, jx - 4, SEA, 4, "south", kind="row", wood=wood, paint="warped")
    props.boat(b, -W + 4, SEA, sea - 6, "east", kind="sail", wood=wood, paint="cherry", raised=False)

    # the derrick that empties the boats, crates, a cart and lamps on the quay
    dx = jx + 6
    b.fill(dx, QUAY + 1, -3, dx, QUAY + 6, -3, f"{f.log}[axis=y]")
    b.fill(dx, QUAY + 7, -4, dx, QUAY + 7, 2, f"{f.stripped_log}[axis=z]")
    b.set(dx, QUAY + 6, -2, f"{f.stairs}[facing=north,half=top]")
    b.set(dx, QUAY + 7, -5, f"{f.stairs}[facing=south,half=top]")
    b.fill(dx, QUAY + 4, 2, dx, QUAY + 6, 2, "iron_chain[axis=y]")
    b.set(dx, QUAY + 3, 2, "barrel[facing=up]")
    props.crates(b, dx + 2, QUAY + 1, -5, n=6, seed=seed)
    props.cart(b, sx + 6, QUAY + 1, -5, facing="east", wood=wood, load="barrels", seed=seed)
    for x in range(-W + 6, W - 9, 12):
        props.lamp_post(b, x, QUAY + 1, -6, style="hanging", wood=wood, facing="south")

    # an open fish shed on the west of the quay
    x0, x1, z0, z1 = -W + 2, -W + 8, -7, -3
    for x, z in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
        b.fill(x, QUAY + 1, z, x, QUAY + 3, z, f"{f.log}[axis=y]")
    for x in range(x0 - 1, x1 + 2):
        for z in range(z0 - 1, z1 + 2):
            b.set(x, QUAY + 4, z, f"{f.slab}[type=bottom]" if x in (x0 - 1, x1 + 1) or z in (z0 - 1, z1 + 1) else f.planks)
    for x in range(x0 + 1, x1):
        b.set(x, QUAY + 1, z0, ("barrel[facing=up]", "smoker[facing=south,lit=false]", "dried_kelp_block", "barrel[facing=south]")[x % 4])
    b.set(x0 + 2, QUAY + 2, z0, "lantern[hanging=false]")
    b.set(x1 - 1, QUAY + 2, z0, "cobweb")

    # trees and grass up the slope, away from the quay
    inland = {c: y for c, y in ground.items() if c[1] <= -12}
    nature.woods(b, inland, kinds=("oak", "birch"), density=0.25, sizes=("small", "medium"), seed=seed)
    nature.undergrowth(b, inland, density=0.3, seed=seed)
    return b
```

## Variations

- **Fishing village:** cottages up the slope behind the quay, net huts, an inn on the quay; `examples/gallery/fishing_village.py` has all of it, with a lighthouse on the breakwater.
- **Busy port:** `width=90`, two jetties, a warehouse along the quay (the house recipe with `room="storage"`), more sailing boats with `raised=False`.
- **River port:** the quay along a river from the river recipe instead of the sea; boats facing along the stream.
- **Ruined harbour:** gaps in the quay (`"air"` boxes at the edge), piles without a deck, a half-sunk boat (place it with `y = SEA - 1`).

## Common mistakes

- Water flowing out of the build: the sea runs to the edges here, so paste it at sea level into a real sea, or close the open sides with a low rubble rim.
- A boat sitting on the bed or cut by a pile: a sailing boat needs 2 blocks of water under it (its keel) and 2 free blocks on each side of its middle line.
- A jetty at the same height as the quay or two blocks below it: one block below, with a stair down, looks right and is easy to walk.
- Piles that stop at the deck: let them stand one block above it, some with a lantern.
- Bollards, lamps and crates on the steps or the jetty head: keep the ways to the water free.
