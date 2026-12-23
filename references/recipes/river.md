# Recipe: river

A river winding through a meadow valley: one water level, a deeper channel in the middle, shores of
sand and gravel with reeds, a plank footbridge, a ford of stepping stones and a landing stage with a
rowing boat. Use it as the setting of a mill, a village or a castle, or with the bridge recipe.

## Steps

1. **Valley:** a `heightmap` that rises gently away from the river's course, with a little noise, so the river sits in the low ground.
2. **River:** `nature.river(b, ground, points, width, depth)` right after `terrain`: a smooth curve through 4 to 6 points, 5 to 9 wide. It keeps one water level, slopes its banks and closes its ends; it updates `ground` and returns the wet cells. To run from a pool or into a lake, start or end it there and give it the ground of `land.read`: it joins their water.
3. **Crossings:** a footbridge where the river is straight (deck one block above the water, posts every 3 blocks down to the bed, rails along both sides, open at the ends), and a ford of stones in a shallow stretch.
4. **Landing stage:** a short deck on posts out from one bank, a rowing boat moored beside it (`props.boat`), with water all round the hull.
5. **Paths:** a `trail` from each end of the bridge into the meadow.
6. **Banks and woods:** trees away from the water and the paths (`woods` with `keep`), then `undergrowth`.

```python
from mcbuild import Build, nature, props
from mcbuild.families import family
from mcbuild.noise import fbm2


def build(width=7, length=80, seed=0, wood="spruce"):
    half_l, half_w = length // 2, 26
    course = [(-half_l + 2, -6), (-half_l // 2, 8), (0, -1), (half_l // 2, 8), (half_l - 2, -5)]

    def valley(x, z):                                  # low along the river, rising slowly on both sides
        return 4 + int(max(0, abs(z - 2) - 11) / 4) + int(round((fbm2(x, z, 18, seed=seed) - 0.5) * 2))

    b = Build("river")
    ground = nature.terrain(b, -half_l, -half_w, half_l, half_w, 4, 2, seed=seed, heightmap=valley)
    wet = nature.river(b, ground, course, width=width, depth=2, seed=seed)
    wx, wz = min(wet)
    level = max(y for y in range(-16, 64) if b.get(wx, y, wz) == "minecraft:water")   # the river's one level
    f = family(wood)
    deck = level + 1

    # footbridge: 5 wide, rails on the edge planks, posts every 3 blocks
    bx = 0
    zs = sorted(z for x, z in wet if x == bx)
    z0, z1 = zs[0] - 1, zs[-1] + 1
    while ground.get((bx, z0), deck) < deck:
        z0 -= 1
    while ground.get((bx, z1), deck) < deck:
        z1 += 1
    for z in range(z0, z1 + 1):
        for dx in range(-2, 3):
            x = bx + dx
            b.set(x, deck, z, f.planks)
            for up in (1, 2, 3):
                b.set(x, deck + up, z, "air")
            if abs(dx) == 2 and z0 < z < z1:
                b.set(x, deck + 1, z, f.fence)
            if abs(dx) == 2 and (z - z0) % 3 == 0 and ground.get((x, z), deck) < deck:
                for y in range(ground[(x, z)] + 1, deck):
                    b.set(x, y, z, f"{f.log}[axis=y]")
    mid = (z0 + z1) // 2
    for dx in (-2, 2):
        b.set(bx + dx, deck + 2, mid, f.fence)
        b.set(bx + dx, deck + 3, mid, "lantern[hanging=false]")

    # ford: stepping stones one block apart, their tops level with the water
    fx = -half_l // 2 + 2
    for z in sorted(z for x, z in wet if x == fx)[::2]:
        for y in range(ground[(fx, z)] + 1, level + 1):
            b.set(fx, y, z, "mossy_cobblestone" if (y + z) % 3 else "cobblestone")
        b.set(fx, level + 1, z, "air")                    # no lily pad left on a stone
        for x, zz in ((fx + 1, z), (fx - 1, z), (fx, z + 1), (fx, z - 1)):
            y = level + 1                                  # reeds there may have lost their water
            while "sugar_cane" in b.get(x, y, zz):
                b.set(x, y, zz, "air")
                y += 1

    # landing stage on the north bank, and a rowing boat beside it
    lx = half_l // 2 - 4
    north = min(z for x, z in wet if x == lx)
    for z in range(north - 1, north + 3):
        for x in (lx, lx + 1):
            b.set(x, deck, z, f.planks)
            for up in (1, 2):
                b.set(x, deck + up, z, "air")
        if z >= north:
            for y in range(ground[(lx, z)] + 1, deck):
                b.set(lx, y, z, f"{f.log}[axis=y]")
    spots = [(x, z) for x, z in sorted(wet) if lx + 3 <= x <= lx + 8
             and all((x + i, z + j) in wet for i in range(-1, 7) for j in (-2, -1, 0, 1, 2))]
    if spots:
        x, z = spots[0]
        props.boat(b, x, level, z, "east", kind="row", wood=wood, paint="mangrove")

    # paths to the bridge, then trees and grass away from them
    north_path = [(bx, z0 - 1), (bx - 3, z0 - 7), (bx - 6, -half_w + 1)]
    south_path = [(bx, z1 + 1), (bx + 4, z1 + 7), (bx + 9, half_w - 1)]
    for pts in (north_path, south_path):
        nature.trail(b, pts, ground, width=3, seed=seed)
    keep = {(x + i, z + j) for x, z in wet for i in range(-5, 6) for j in range(-5, 6)}     # an open meadow by the water
    for (ax, az), (cx, cz) in zip(north_path + south_path, (north_path + south_path)[1:]):
        for t in range(21):
            px, pz = round(ax + (cx - ax) * t / 20), round(az + (cz - az) * t / 20)
            keep |= {(px + i, pz + j) for i in range(-3, 4) for j in range(-3, 4)}
    nature.woods(b, ground, kinds=("oak", "birch", "willow" if "willow" in nature.KINDS else "oak"),
                 density=0.16, sizes=("small", "medium", "medium"), keep=keep, seed=seed)
    nature.undergrowth(b, ground, density=0.3, seed=seed, keep=keep - {c for c in keep if c not in wet})
    return b
```

## Variations

- **Mill stream:** cut a straight leat off the river with a second, narrower `nature.river` (width 3) whose ends meet the river, and put a wheel (`props.water_wheel`) where it rejoins.
- **Wide lowland river:** `width=11`, `depth=3`, a flatter `valley`, two landing stages and a sailing boat (`props.boat(..., kind="sail")`, it needs 2 blocks of water under it).
- **Mountain river:** a rockier `valley` with `nature.rock_slopes`, boulders in the stream (`nature.boulders` on wet cells), and `nature.cascade` for the steep part upstream.
- **Town river:** stone quays instead of grassy banks (replace the shore cells by a wall of stone bricks up to `deck`), a stone bridge from the bridge recipe.

## Common mistakes

- Water poured by hand along a winding line: it ends up at several levels and flows over the banks. Let `nature.river` set one level for the whole river.
- A river that runs out of the built area: its water floods the world when the build is pasted. End it inside the terrain, or where it meets other water.
- Trees and grass on the shore and in the water: plant `woods` and `undergrowth` after the river, with the water and its banks in `keep`.
- A bridge whose deck stops in the air, or with a step at each end: run the deck on until it meets ground at its own height.
- A boat on two blocks of water with its keel in the bed: leave a free channel under and around the hull.
