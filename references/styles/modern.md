# Modern (contemporary houses, villas, offices)

For "modern", "contemporary", "minimalist", "villa", "glass house" requests.

## Palette

- **Foundation:** smooth stone, polished deepslate or concrete plinth.
- **Walls:** white concrete or smooth quartz (one or the other: side by side their tints clash), with smooth stone or light grey concrete volumes.
- **Frame:** black or dark grey accents (black concrete, polished blackstone) and wood cladding (stripped oak, birch, spruce planks).
- **Roof:** flat (this style only), with a thin edge (smooth stone slabs) and maybe a roof garden.
- **Accent:** large glass (tinted or clear panes), warm wood, water (pools), plants.

```python
from mcbuild import Material

def palette():
    return {
        "foundation": Material([("polished_deepslate", 3), ("smooth_stone", 1)], seed=1),
        "wall": Material([("smooth_quartz", 6), ("quartz_bricks", 1)], seed=2),
        "cladding": Material([("stripped_oak_wood[axis=y]", 3), ("birch_planks", 1)]),
        "frame": "black_concrete",
        "frame_family": "polished_blackstone",
        "roof": "smooth_stone_slab[type=bottom]",
        "roof_family": "smooth_stone",
        "accent": "light_gray_stained_glass_pane",
    }
```

## Shapes and roofs

- Stacked and offset boxes: an upper volume cantilevered 2–4 blocks over the lower one.
- **Flat roofs** are expected here: `lint` will report `flat_roof`; that is fine in this style. Give them a 1-block edge or parapet of a contrasting material.
- **One pitched volume warms it up:** a plain dark gable without overhang (deepslate tiles) laid across a low white bar, its ends all glass
  and wood. Read `examples/gallery/modern_house.py`.
- Big glass walls on the garden side, solid walls on the street side.
- Pools, terraces and straight paths.

## Proportions

- Storeys 4 blocks; long horizontal volumes (2–3× wider than tall).
- Glass walls floor to ceiling; window bands rather than single windows.
- Overhangs (cantilevers) 2–4 blocks, never unsupported more than 5.

## Signature details

- Thin black frames around glass (black concrete edges), wood cladding on one volume.
- Recessed lighting (sea lanterns or light blocks in the ceiling edge), a pool with a deck, planters with bushes.
- **"Cozy":** honey wood on one volume and under the overhangs, a fireplace seen from outside, warm lamps, a reading corner, plants on the
  roof and the terrace, a sunken fire pit.
- **Inside:** open living room and kitchen; an island in smooth quartz slabs, cupboards behind trapdoors rather than barrels, long low sofas
  in one colour, big rugs, a wall of books; `interiors.furnish(..., "bathroom", wood="birch", accent="light_blue", hearth=None)`.
- Garage or carport, a straight driveway, minimal fences (glass or iron bars).

## Data centres, laboratories, offices

- **Long white boxes, one glass volume in the middle:** pale fins over dark walls, slits of black glass, a line of light under the edge of the roof, the name in lamps over the door.
- **What says "it works":** lights that flash behind coloured glass (`signals.blinkers`), vents of iron trapdoors, copper pipes in two colours (warm ones leave, green ones come
  back), fans and cooling units on the roof, towers that smoke (a campfire on hay, down a chimney), water that bubbles in glass tubes, generators and transformers behind a fence.
- **One thing to remember:** a core of light in the glass hall, seen from the entrance and from the control room.
- Recipe: [server room](../recipes/server-room.md). Worked example: `examples/gallery/data_centre.py`.

## Avoid

- Ornament: no shutters, no stairs on flat roofs, no cobblestone.
- A single white box: modern still needs depth — offsets, recessed glass, a second material.
- Flat white walls with no variation: the `flat_wall` lint still applies; break them with cladding, glass and offsets.
