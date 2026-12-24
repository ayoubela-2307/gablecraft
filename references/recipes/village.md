# Recipe: village

Houses that look related without being twins, set along a street that follows the slope, round a paved square with its well and its
market. Every door opens on a way, every house is furnished and lit, and one can walk everywhere without a jump.

For a town of terraced houses on flat ground take [street](street.md); for a port add [harbour](harbour.md).

## Steps

1. **Ground first:** `nature.terrain`, or `land.read(b)` on land that is already there. A village likes a gentle slope: roofs rise one behind the other.
2. **Street and square before the houses:** `village.square` on the flattest place, then `village.street` through it, curved, 4 wide. Smaller ways are 3 wide.
3. **One big building on the square** (an inn, a hall, a chapel with its tower): the one roof that stands above the others and that one sees first.
4. **The houses:** `village.relatives(n)` draws a family (same frame, same stone, same slope of roof), `village.house` builds each one, `village.settle` puts its
   door 3 to 5 blocks from the street and levels its plot. Turn some gables to the street, leave gaps for gardens.
5. **Doors to the street:** `village.doorstep` for every house.
6. **Life:** stalls and a well on the square, gardens and woodpiles beside the houses, lamps along the street, trees behind the roofs, a wood on the high side.
7. **Last:** `light.brighten`, `physics.mend`, then a look from the height of a player in the street.

```python
from mcbuild import Build, land, light, nature, physics, props, village
from mcbuild.noise import fbm2


def build(seed=0, wood="dark_oak"):
    b = Build("village")
    nature.terrain(b, -44, -34, 44, 34, 0, 0, seed=seed,
                   heightmap=lambda x, z: round(4 - z / 9 + 2.2 * fbm2(x, z, 30, seed=3 + seed)))
    ground = land.read(b)
    ways = dict(village.square(b, ground, 0, 0, 10, seed=seed))
    for points, width in ((((-43, 6), (-24, 3), (-9, 0)), 4), (((9, 0), (26, -4), (43, -2)), 4), (((0, 9), (3, 20), (-2, 33)), 3)):
        ways.update({c: y for c, y in village.street(b, ground, points, width, seed=seed).items() if c not in ways})

    plots = [((-1, -13), "south"), ((17, -9), "south"), ((34, -8), "south"), ((-19, -4), "south"), ((-35, -1), "south"),
             ((-17, 8), "north"), ((-34, 11), "north"), ((18, 5), "north"), ((34, 3), "north"), ((9, 26), "west"), ((-6, 26), "east")]
    spots = []
    for k, (at, side) in zip(village.relatives(len(plots), wood, seed=seed + 1), plots):
        if at == plots[0][0]:                                   # the inn: wider, and the highest roof of the village
            k.update(width=15, depth=11, storeys=2, ridge="x", dormers=2, ground="stone", roof="mangrove", trim=wood, flip=False)
        for back in range(4):                                   # further from the street if it does not fit
            i, j = village.SIDES[side]
            try:
                spots.append(village.settle(b, ground, *village.house(**k), at=(at[0] - i * back, at[1] - j * back), side=side))
                break
            except ValueError:
                continue
        else:
            print("no room for a house at", at)
    for s in spots:
        village.doorstep(b, ground, s, ways)

    y = ways[(0, 0)] + 1
    props.well(b, 0, y, 0, wood=wood, seed=seed)
    for (x, z), side, goods, colour in (((-6, -3), "east", "fruit", "red"), ((6, 3), "west", "bread", "yellow"), ((-4, 6), "north", "cloth", "blue")):
        village.stall(b, x, y, z, side, goods, colour)
    for x, z in ((-20, 0), (-38, 8), (20, -1), (38, 1), (-1, 15), (4, 28)):
        c = min((c for c in ground if c not in ways and c not in ground.built), key=lambda c: abs(c[0] - x) + abs(c[1] - z))
        props.lamp_post(b, c[0], ground[c] + 1, c[1], style="lantern", wood=wood)
        ground.built.add(c)

    keep = set(ways) | ground.built | {(s.door[0] + i, s.door[1] + j) for s in spots for i in range(-4, 5) for j in range(-4, 5)}
    high = {c: h for c, h in ground.items() if c[1] < -20 or abs(c[0]) > 24 and c[1] > 20}
    nature.woods(b, high, ("birch", "spruce", "oak"), density=.45, keep=keep, seed=seed)
    nature.undergrowth(b, ground, density=.2, seed=seed, keep=keep)
    light.brighten(b)
    physics.mend(b)
    return b
```

## Variations

- **On land that exists:** `ground = land.read(b)` instead of `nature.terrain`; `settle` refuses to run into what is already built.
- **Another country:** `village.relatives(n, wood="spruce")`, `wall="cream"` and `ground="rubble"` for the south; pale birch walls and `deepslate_tile` roofs for the north.
- **A port, a mill, a farm:** the quay and the boats of [harbour](harbour.md), the tower mill of `examples/gallery/windmill_farm.py` on a hill nearby, fields with `props.garden_bed`.
- **A secret:** `machines.secret_stairs` under one of the houses (`rooms=(None, ...)` leaves the ground floor to you).
- **Your own buildings:** `settle` takes any build with its front to the south and the street at y = 0, and the cell in front of its door.

## Common mistakes

- The same house ten times: `relatives` changes two things at least from one to the next; look at a street, no two roofs side by side should match.
- White walls spotted with grey: one white block, not two of different lightness.
- Houses in a row at the same distance and the same angle, like a model town: move some back, turn some gables, leave a gap.
- A street that jumps up whole blocks: `village.street` puts a slab before each step. For a trail that you lay by hand, do the same.
- Roofs that run into each other: roofs stick out by a block on every side. `settle` counts them, but only against what is already there: set the big building first.
- An empty square: a well, three stalls and lamps, or it looks like a car park.
