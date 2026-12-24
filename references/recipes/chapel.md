# Recipe: chapel

A small Gothic church with rib vaults, coloured windows, stepped buttresses, a round choir and an open bell arch. Use it in a village or a graveyard, against a castle
wall, or as the first bay of something larger. Style: [gothic](../styles/gothic.md). Tools: `gothic`.

## Steps

1. **Draw the bays first.** One bay is 6 long; its lines (`z = -1, -7, -13 ...`) carry the ribs inside and the buttresses outside, and a window stands in the middle of each.
2. **Walls** two blocks thick, so that the glass sits back from the face; the vault springs six blocks above the floor.
3. **Vaults:** one `gothic.rib_vault` per bay, sharing the lines, and `gothic.apse_vault` over the round end.
4. **Openings:** `gothic.window` in each bay, `gothic.apse_openings` round the choir, a `gothic.portal` in a porch, a small `gothic.rose` above it.
5. **Buttresses** on every line (`gothic.buttress`), each with its pinnacle in front of the gutter.
6. **Roof:** steep and dark, `roofs.pitched` then `gothic.round_roof` round the choir; the bell hangs in an arch on top of the front gable.
7. **Inside:** benches, a carpet, the altar on its step, a lamp under each boss. Then the graves, the path and the trees.

```python
from mcbuild import Build, Material, elements, gothic, light, nature, physics, roofs
from mcbuild.families import family


def build(bays=3, wall="calcite", dress="polished_andesite", stone="stone_brick", roof="deepslate_tile", glass="blue", wood="dark_oak", seed=0):
    b = Build("chapel")
    plinth = Material([("stone_bricks", 5), ("andesite", 1), ("cracked_stone_bricks", 1)], scale=2.5, seed=seed)
    end, spring, top = -1 - 6 * bays, 8, 15            # the centre of the round end, the springing, the top of the walls
    lines = [-1 - 6 * i for i in range(bays + 1)]
    round_ = lambda x, z: (x * x + (z - end) ** 2) ** .5
    ground = nature.terrain(b, -20, end - 16, 20, 18, 0, 0, seed=seed)

    b.fill(-6, 2, end, 6, top, 1, wall)                # walls, foundations and floor
    b.fill(-4, 2, end, 4, top, -1, "air")
    for x in range(-6, 7):
        for z in range(end - 6, 2):
            r = round_(x, z)
            if z >= end or r < 6.5:
                b.fill(x, -2, z, x, 1, z, plinth)
                if z < end and r >= 4.5:
                    b.fill(x, 2, z, x, top, z, wall)
                elif abs(x) <= 4 and z < 0:
                    b.set(x, 1, z, dress if x in (-4, 4) or z in lines else "polished_diorite" if (x + z) % 2 else "stone_bricks")

    for z1, z0 in zip(lines, lines[1:]):               # vaults
        gothic.rib_vault(b, -4, z0, 4, z1, spring, 6, web=wall, rib=dress, walls="x")
    gothic.apse_vault(b, 0, end, "north", 4.5, spring, 6, web=wall, rib=dress, bays=3)
    for x in range(-4, 5):                             # rubble between the vaults and the roof
        for z in range(end - 4, 0):
            y = top
            while y > spring and (z >= end or round_(x, z) < 4.5) and b.get(x, y, z) == "minecraft:air":
                b.set(x, y, z, "stone")
                y -= 1

    for z in lines[:-1]:                               # windows
        for s, side in ((1, "east"), (-1, "west")):
            gothic.window(b, s * 6, 4, z - 3, side, 3, 8, depth=2, frame=dress, glass=glass, sill=stone)
    gothic.apse_openings(b, 0, end, "north", 4.5, 6.5, 4, 3, 8, bays=3, glass=glass, frame=dress)
    b.fill(-5, -2, 2, 5, 1, 2, plinth)                 # the porch, its door and the rose
    b.fill(-5, 2, 2, 5, 9, 2, wall)
    b.fill(-5, 10, 2, 5, 10, 2, f"{family(stone).stairs}[facing=north]")
    gothic.portal(b, 0, 2, 2, "south", 3, 6, 2, 3, stones=(dress, "stone_bricks"), wood=wood, rise=3)
    gothic.rose(b, 0, 13, 1, "south", 2, 2, dress, glass)
    b.fill(-3, 1, 3, 3, 1, 3, f"{family(stone).stairs}[facing=north]")

    for z in lines:                                    # buttresses, gutter and pinnacles
        for s, side in ((1, "east"), (-1, "west")):
            b.fill(s * 7, -1, z, s * 7, top, z, wall)
            gothic.buttress(b, s * 7, -1, z, side, [(8, 3), (12, 2)], width=1, spec=wall, cap=stone)
            gothic.pinnacle(b, s * 7, top + 1, z, 6, stone)
    for s, side in ((1, "west"), (-1, "east")):
        for z in range(end, 2):
            if z not in lines:
                b.set(s * 7, top, z, f"{family(stone).stairs}[facing={side},half=top]")
    for x in range(-8, 9):
        for z in range(end - 8, end):
            if 6.5 <= round_(x, z) < 7.5:
                b.set(x, top, z, f"{family(stone).slab}[type=top]")

    roofs.pitched(b, -6, end, 6, 1, top + 1, roof, ridge="z", pitch="steep", overhang=0, gable_fill=wall)
    gothic.round_roof(b, 0, end, "north", 6.5, top + 1)
    b.fill(-2, 24, 0, 2, 33, 1, wall)                  # the bell arch
    gothic.arch(b, 0, 29, 1, "south", 3, 4, 2, 2, frame=dress)
    b.set(0, 32, 0, wall)
    b.set(0, 31, 0, "bell[attachment=ceiling,facing=south]")
    gothic.pinnacle(b, 0, 34, 1, 5, stone)

    for z in range(end + 3, -3, 2):                    # inside
        for s in (1, -1):
            b.fill(s * 2, 2, z, s * 3, 2, z, f"{wood}_stairs[facing=south]")
    b.fill(0, 2, end, 0, 2, -2, "red_carpet")
    b.fill(-2, 2, end - 3, 2, 2, end - 1, "polished_diorite")
    b.fill(-2, 2, end, 2, 2, end, "polished_diorite_stairs[facing=north]")
    b.fill(-1, 3, end - 2, 1, 3, end - 2, "chiseled_stone_bricks")
    b.set(0, 4, end - 2, "gold_block")
    for x in (-1, 1):
        b.set(x, 4, end - 2, "candle[candles=3,lit=true]")
    for z in lines[:-1]:
        b.fill(0, 9, z - 3, 0, 12, z - 3, "iron_chain[axis=y]")
        b.set(0, 8, z - 3, "lantern[hanging=true]")

    free = {c: h for c, h in ground.items() if b.get(c[0], 1, c[1]) == "minecraft:air"}      # outside
    nature.trail(b, [(4, 18), (1, 11), (0, 4)], free, width=3, seed=seed)
    ways = {c for c in free if b.get(c[0], 0, c[1]) != "minecraft:grass_block"}
    graves = [(x, z) for x in (-16, -12, 12, 16) for z in range(end + 2, 6, 5) if (x * 7 + z) % 5]
    for i, (x, z) in enumerate(graves):
        b.set(x, 1, z, ("stone_brick_wall", "mossy_cobblestone_wall", "chiseled_stone_bricks")[i % 3])
        b.set(x, 0, z + 1, "coarse_dirt")
        b.set(x, 0, z + 2, "podzol")
    near = {(x + i, z + k) for x, z in graves for i in range(-2, 3) for k in range(-2, 4)} | {(x, z) for x, z in free if z > 2 and abs(x) < 12}
    nature.woods(b, free, kinds=("oak", "birch"), density=.35, keep=ways | near, seed=seed + 3)
    nature.undergrowth(b, free, density=.25, keep=ways, seed=seed)
    light.brighten(b)
    physics.mend(b)
    return b
```

## Variations

- **Longer:** `bays=5`. Wider than 9 inside, raise the springing and the rise by the same amount: the vault stays pointed.
- **Village church:** put a square tower with a spire in front of the first bay instead of the bell arch (see `examples/gallery/gothic_cathedral.py`).
- **Castle chapel:** leave out the porch and the graves, stand it against the curtain wall, `glass="red"`.
- **Ruin:** no roof; clear a slanted bite out of the walls and vaults with `shapes.sphere(..., "air")`, keep the choir and one arch, then `nature.overgrow`.
- **Brick or sandstone:** `wall="bricks", dress="smooth_sandstone"`; `wall="smooth_sandstone", dress="cut_sandstone", stone="sandstone", roof="spruce"`.

## Common mistakes

- Windows on the lines and buttresses between them: it is the other way round.
- Flat ceilings behind pointed windows. Even a small vault changes the room.
- Glass flush with the wall: set it back one block, the shadow draws the arch.
- A low roof: a Gothic roof is as high as the wall under it.
- Hollow, unlit pockets above the vaults: fill them, or monsters wait there.
