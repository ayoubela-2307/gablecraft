# Steampunk (works, stations, clock towers, airships)

For "steampunk", "industrial", "factory", "workshop", "airship", "clockwork", "Victorian" or "Jules Verne" requests.
Copper bars, chains, lanterns and waxed rods need **Minecraft 1.21.9**; for older games, use `older_palette()`.
Worked example: `examples/gallery/airship_works.py`, a workshop by a canal with an airship moored to its clock tower.

## Palette

- **Foundation:** stone bricks with a little tuff and andesite, two or three courses high; paving of the same stones.
- **Walls:** brick. Granite above and bricks at the foot, painted with `paint.weather`, give an old red wall. Mud bricks, mangrove and plain
  terracotta next to bricks make stains.
- **Frame:** polished blackstone bricks round every opening and at the corners; stripped dark oak for posts and beams.
- **Roof:** green copper: weathered cut copper with patches of oxidized, by noise. Bands and verges in exposed copper, half way to brown.
- **Accent:** bright copper only for what turns, carries steam or can be touched: wheels, pipes, boilers, rails. Gold for hubs and nothing else.
- **Light:** copper lanterns, copper bulbs, fires behind grates; one froglight as the glass of a gauge.

Always the **waxed** copper: the plain one turns green in the game, and the bright wheels go with it.

```python
from mcbuild import Material

GRADIENT = ["granite", "bricks"]

def palette():
    return {
        "foundation": Material([("stone_bricks", 5), ("tuff_bricks", 2), ("polished_andesite", 1), ("cracked_stone_bricks", 1)], scale=2.5, seed=3),
        "wall": Material([("bricks", 4), ("granite", 1)], scale=3.0, seed=1),
        "frame": "polished_blackstone_bricks",
        "frame_family": "polished_blackstone_brick",
        "roof": Material([("waxed_weathered_cut_copper", 3), ("waxed_oxidized_cut_copper", 1)], scale=4.5, seed=8),
        "roof_family": "waxed_weathered_cut_copper",
        "trim_family": "waxed_exposed_cut_copper",
        "accent": "waxed_copper_block",
        "hub": "gold_block",
    }

def older_palette():                                  # any version from 1.20.1; with iron_bars, iron chains and plain lanterns
    return dict(palette(), foundation=Material([("stone_bricks", 5), ("polished_andesite", 2), ("cracked_stone_bricks", 1)], seed=3))
```

For large walls build in `white_wool`, then `paint.weather(b, "white_wool", GRADIENT, reach=5)`.

## Shapes and roofs

- One long hall under a round vault: `roofs.barrel`, with ribs and a strip of glass along the crown. A smaller vault across it marks the door.
  Where two vaults meet, give each a `cut`, so that neither shows inside the other.
- A lower wing with a saw-tooth roof: steep glass on one side of each tooth, copper on the other.
- One tower much higher than the rest, with a clock on each side and an open deck on top; a small round room under a dome crowns it.
- Tall windows with round heads in dark bricks, between brick piers.
- Two chimneys of unequal height behind the roofs: `steam.smokestack`, with their smoke.

## Proportions

- Hall about 30 by 18, walls 12 high, vault 9 more. The deck of the tower two and a half times as high as the walls, its dome 15 above, the taller chimney
  about as high as the dome.
- The airship twice as long as the hall, its deck level with the mooring deck, its balloon beside the dome or above it.
- Wheels of 4 to 6 blocks of radius on a front, 1 to 3 on a machine. Below that, teeth are only noise.

## Signature details

- **A cog as a window frame:** `steam.gear` round a round window above the main door. A train of two or three wheels, one gold, on a dark panel under the clock.
- **Clocks** that all show the same time, with a wheel behind each dial in the room inside: `steam.clock`.
- **An airship** (`steam.airship`) moored to the tower: a gangway goes from the deck to its open gate. It returns the places of its gates and helm.
- **What makes the steam, and what uses it:** furnaces under copper boilers, a pipe (`steam.pipe`) that really goes through the wall, an engine with its
  flywheel half sunk in the floor. A visitor should be able to follow the pipes.
- Around it, a railway with its engine, a crane, a water tower, a coal heap, a steamer at the quay; crates where people work.
- Inside, a flying machine under the vault, drawing tables on a gallery, a forge below, spare wheels against a wall.

## Avoid

- Wheels scattered on the walls: each one turns something, or frames something.
- Copper everywhere. Brick and dark stone take most of the surface; bright copper is a tenth of what one sees.
- Lanterns under a top slab: they fall. A lantern hangs from a full block, a chain or a **bottom** slab.
- A canal that stops at the edge of the plot: its water floods the world once pasted. Close it with a lock, a basin or a pond.
- Railings on the treads of a spiral stair: nobody can climb it any more. Rails go round the hole, on the floor above.
- Trees in front of the works: keep the side that is looked at clear, and put the wood behind and at the corners.
- An airship that touches the roofs: leave four blocks of air under its keel.
