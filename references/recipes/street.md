# Recipe: street

A town street lined on both sides by narrow terraced houses of two to four storeys: a paved road with
gutters, raised pavements, a zebra crossing, lamp posts, street trees and benches. Each house has a
shop or a workshop on the ground floor with an awning, rooms upstairs, stairs inside and its own roof,
so the skyline changes from house to house.

## Steps

1. **Ground:** one flat layer; the road at y 0 in mixed stone with smoother gutters, the pavements a slab higher (a half step, easy to walk), the kerb in a smoother slab.
2. **Plots:** cut each side into plots 5 to 7 wide with no gap; give each house its own height (2 to 4 storeys of 4 blocks), wall colour and roof (gable to the street, or eaves to the street).
3. **Houses:** the floor one block above the road, walls with corner quoins, a floor every 4 blocks, a straight stair inside to each floor, windows on every storey of the front and back, a door and a shop window with an awning on the ground floor.
4. **Inside:** `interiors.furnish` each floor, keeping the stair cells free.
5. **Street furniture:** lamp posts every 10 blocks on alternate sides, trees in planters between them, benches facing the road, a crossing in the middle.

```python
from mcbuild import Build, Material, elements, interiors, light, nature, props, roofs
from mcbuild.noise import hash01

WALLS = ("bricks", "calcite", "smooth_sandstone", "mud_bricks", "white_terracotta", "light_gray_terracotta",
         "yellow_terracotta", "stripped_birch_wood[axis=y]")
ROOFS = ("deepslate_tile", "spruce", "dark_oak", "brick", "mud_brick")
AWNINGS = (("red_wool", "white_wool"), ("green_wool", "white_wool"), ("blue_wool", "light_gray_wool"), ("orange_wool", "brown_wool"))


def build(length=56, seed=0, wood="spruce"):
    L = length // 2
    road = Material([("andesite", 3), ("cobblestone", 2), ("stone", 2), ("tuff", 1)], scale=2.0, seed=seed)
    b = Build("street")
    b.fill(-L - 2, -3, -18, L + 2, -1, 18, "stone")
    for x in range(-L - 2, L + 3):
        for z in range(-18, 19):
            if abs(z) <= 3:
                b.set(x, 0, z, "polished_andesite" if abs(z) == 3 else road(x, 0, z))
            else:
                b.set(x, 0, z, "stone_bricks" if abs(z) <= 15 else "grass_block")   # yards behind the houses
            if 4 <= abs(z) <= 6 or abs(z) > 6 and not -L <= x <= L:
                b.set(x, 1, z, "smooth_stone_slab[type=bottom]" if abs(z) == 4 else "polished_andesite_slab[type=bottom]")
    for x in (-1, 0, 1):                              # the crossing
        for z in range(-3, 4):
            if z % 2 == 0:
                b.set(x, 0, z, "white_concrete")

    keep = set()
    for side, facing in ((-1, "south"), (1, "north")):
        front, back = 7 * side, 15 * side
        x, k = -L, 0
        while x < L - 3:
            w = min(5 + int(hash01(x, side, 3, seed) * 3), L - x)
            if w < 5:
                break
            x0, x1 = x, x + w - 1
            storeys = 2 + int(hash01(x, side, 5, seed) * 3)
            wall = WALLS[int(hash01(x, side, 7, seed) * len(WALLS))]
            keep |= house(b, x0, x1, front, back, side, facing, storeys, wall, seed + k, wood)
            x, k = x1 + 1, k + 1

    for i, x in enumerate(range(-L + 4, L - 2, 10)):    # lamps, trees, benches on the pavements
        z = 5 if i % 2 else -5
        props.lamp_post(b, x, 2, z, style="hanging", wood="dark_oak", height=5, facing="south" if z < 0 else "north")
        props.bench(b, x + 3, 2, z, facing="south" if z < 0 else "north", wood="dark_oak")
        b.set(x, 1, -z, "grass_block")                    # a tree in a planter on the other pavement
        nature.tree(b, x, 2, -z, kind="birch", size="small", seed=seed + i)
    light.brighten(b)
    return b


def house(b, x0, x1, front, back, side, facing, storeys, wall, seed, wood):
    """One terraced house; front and back are the z of its two long walls. Returns the cells to keep clear."""
    zf, zb = front, back
    za, zc = min(zf, zb), max(zf, zb)
    top = 1 + 4 * storeys
    b.fill(x0, 1, za, x1, 1, zc, "stone_bricks")                            # plinth and ground floor
    b.walls(x0, 2, za, x1, top, zc, wall)
    for x in (x0, x1):                                                       # quoins on the street corners
        for y in range(2, top + 1):
            b.set(x, y, zf, "stone_bricks" if y % 2 else "polished_andesite")
    for s in range(1, storeys):
        b.fill(x0 + 1, 1 + 4 * s, za + 1, x1 - 1, 1 + 4 * s, zc - 1, f"{wood}_planks")
        b.fill(x0, 1 + 4 * s, zf, x1, 1 + 4 * s, zf, "stone_bricks")        # a string course
    b.fill(x0 + 1, top, za + 1, x1 - 1, top, zc - 1, f"{wood}_planks")
    keep = set()
    sx = x1 - 1                                                              # stairs up the side wall, from the back
    for s in range(storeys - 1):
        y, z = 2 + 4 * s, zb - 2 * side
        keep |= interiors.staircase(b, sx, y, z, facing, 4, wood=wood)
    ridge = "z" if hash01(x0, side, 9, seed) < 0.6 else "x"
    roofs.gable(b, x0, za, x1, zc, top + 1, ROOFS[int(hash01(x0, side, 11, seed) * len(ROOFS))], ridge=ridge,
                overhang=0, gable_fill=wall)
    out = -side
    mid = (x0 + x1) // 2
    door = x0 + 1
    elements.door(b, door, 2, zf, facing, wood=wood)
    for x in range(door + 2, x1):                                            # the shop window, above a sill
        elements.window(b, x, 3, zf, facing, height=2)
    stripes = AWNINGS[int(hash01(x0, side, 13, seed) * len(AWNINGS))]
    for x in range(x0 + 1, x1):
        b.set(x, 5, zf + out, stripes[x % 2])
    for s in range(1, storeys):
        y = 3 + 4 * s
        for x in sorted({mid - 1, mid + 1} if x1 - x0 >= 5 else {mid}):
            if x0 < x < x1:
                elements.window(b, x, y, zf, facing, height=2, sill=wood, shutters=wood if s % 2 else None)
                if x != sx:
                    elements.window(b, x, y, zb, "north" if facing == "south" else "south", height=2)
    rooms = ("workshop", "kitchen", "living", "bedroom", "library")
    for s in range(storeys):
        try:
            interiors.furnish(b, x0 + 1, za + 1, x1 - 1, zc - 1, 2 + 4 * s, rooms[min(s, 4)] if s else
                              ("workshop", "kitchen", "tavern")[seed % 3], wood=wood, keep=keep, seed=seed + s)
        except ValueError:
            pass
    return keep
```

## Variations

- **Old town:** timber-framed upper storeys (`elements.timber_frame`) that jetty out one block over the pavement (`plans` and `plans.brackets`), cobbles on the road, hanging signs.
- **Wider avenue:** a road of 11 with a row of trees down the middle, pavements of 5, houses of 4 to 6 storeys with a mansard roof (`roofs.mansard`).
- **Market street:** stalls (`props.cart`, `props.crates`, awnings on posts) on one pavement, a well in a small square where two streets meet.
- **Canal street:** replace the road by water between two quays from the harbour recipe, with small footbridges.

## Common mistakes

- All houses the same height, colour and roof: change at least two of the three from one house to the next.
- Pavements a full block above the road: a slab is enough and people walk up it without jumping.
- Houses with a front only: upper floors need stairs inside, windows at the back too, and light.
- Gaps between terraced houses, or roofs that overlap their neighbours': no gap, and `overhang=0` on the side walls.
- Lamps and trees in front of doors: put them on the kerb side of the pavement, between the doors.
