# Nether (black fortresses, infernal castles, strongholds over lava)

For "Nether", "hell", "infernal", "demon", "wither", "blackstone castle", "lava" requests, in the Nether or as a dark castle in the
Overworld. The red roofs need **Minecraft 26.2** (cinnabar); for older games, use `older_palette()`.
Worked example: `examples/gallery/nether_fortress.py`, a fortress on a crag in a lake of lava.

## Palette

- **Foundation:** blackstone, straight out of the rock: nobody should see where the cliff ends and the wall begins.
- **Walls:** a gradient from deepslate bricks (top) to blackstone (foot), painted with `paint.weather`: plain blackstone is a black hole on every picture.
- **Frame:** polished basalt, upright: the only pale grey, for pilasters, corners and pillars.
- **Roof:** cinnabar bricks, a clear red. `red_nether_bricks` are almost as dark as blackstone: they draw lines, never a whole roof next to black walls.
- **Accent:** red nether bricks for string courses and window frames; a little gold or gilded blackstone; one pale thing (bone, quartz) as a focal point.
- **Light:** orange stained glass, shroomlights and fires for warmth; soul lanterns and soul campfires outside, as the only blue.

```python
from mcbuild import Material

GRADIENT = ["deepslate_bricks", "smooth_basalt", "polished_blackstone", "polished_blackstone_bricks", "blackstone"]

def palette():
    return {
        "foundation": Material([("blackstone", 4), ("polished_blackstone_bricks", 2), ("basalt[axis=y]", 1)], scale=3.0, seed=1),
        "wall": Material([("polished_blackstone_bricks", 5), ("polished_blackstone", 2), ("smooth_basalt", 2)], scale=3.0, seed=2),
        "frame": "polished_basalt[axis=y]",
        "frame_family": "polished_blackstone_brick",
        "roof": Material([("cinnabar_bricks", 5), ("polished_cinnabar", 2)], scale=2.0, seed=3),
        "roof_family": "cinnabar_brick",
        "trim_family": "red_nether_brick",
        "accent": "gilded_blackstone",
    }

def older_palette():                                  # any version from 1.20.1
    return dict(palette(), roof=Material([("nether_wart_block", 1)]), roof_family="crimson")
```

For large walls build in `white_wool`, then `paint.weather(b, "white_wool", GRADIENT, reach=5)`: grey above, black at the foot.

## Shapes and roofs

- Height first: a keep in the middle, towers of different heights around it, one spire far above the others (`roofs.spire`, 5 to 7 times as tall as its radius).
- Not every tower gets a spire: about half keep an open deck with battlements and a fire. A crown of equal cones looks like a toy.
- Pointed windows, tall and narrow, in threes; a rose of orange and red glass over the great door.
- Bridges on tall piers with red arches, over lava or a chasm; one of them may be broken in the middle.

## Proportions

- Walls 10 high, towers 1.5 to 2 times that, the keep 2 times, its spire up to 7 times.
- A crag at least as high as the curtain wall, with sheer ledges: the fortress grows out of it.
- One red line about every 7 blocks of height; black surfaces between two lines or two pilasters at most 6 wide.

## The land

- `land.read` sees that the ground is the Nether: `land.dig(..., water=True)`, `land.waterfall`, `nature.river` and `nature.cascade` then make
  lava, on beds of blackstone and magma. `land.sea(..., fluid="lava")` starts a scene from a sea of lava.
- Forests: `nature.woods(b, ground, ("crimson", "warped"))`: each huge fungus keeps to its own nylium; then `nature.undergrowth` for roots, small fungi
  and vines. Keep the two forests apart, one on each side.
- `nature.basalt` for pillars at the edge of the lava; `nature.trail` and `nature.boulders` choose soul soil and blackstone by themselves.
- Behind red roofs, a grey mountain of basalt and blackstone. Red netherrack behind them swallows the outline.

## Signature details

- A gate that is a face: a skull of bone blocks between two towers, its eyes of shroomlight, its mouth the passage.
- A fountain of lava in the court, lined up with the gate so that it glows through it; braziers (`campfire` on a ring of upside-down stairs).
- A bed of nether wart on soul sand, an old portal (crying obsidian only at its corners, or it goes out), ribs of a giant skeleton in the soul sand outside.
- A throne on a dais between basalt pillars, red carpet, lamps on long chains.

## Avoid

- Water: it dries up in the Nether. No grass, dirt, oak or flowers either.
- Lava beside wool, planks or leaves: it sets them on fire. Crimson and warped wood do not burn.
- Everything in black: without pale frames, red lines and lit windows the shape disappears at night and in the fog.
- Beds in the Nether, and respawn anchors in the Overworld: they explode when used.
- Counting on lamps to keep monsters away: zombified piglins, piglins and hoglins appear up to a light of 11. Put lamps closer (every 6 blocks), or
  floor the rooms that matter with bottom slabs or carpets.
- Lava at the edge of an open floor without a rim: it runs seven blocks there, against three in the Overworld.
