# Toolkit API sheet

Every function the skill offers, with its exact signature. Read the conventions and the
argument-order traps first: most mistakes come from them.

```python
import os, sys
sys.path.insert(0, os.path.join("<skill dir>", "scripts"))   # once, at the top of a build script
```

**One function:** `python "<skill dir>/scripts/mcbuild" doc roofs.dormer plans` prints its signature and help: no need to read this whole file.

## Conventions

- **Axes:** +x is east, +z is south, +y is up. Positions are integers; centres and radii may be floats (`0.5` centres a shape between cells, for even widths).
- **Block specs:** wherever a function takes a block, it accepts a state string (`"oak_log[axis=x]"`; `minecraft:` is optional), a `Material`, or any function `(x, y, z) -> state`.
- **Ranges are inclusive:** `fill(0, 0, 0, 4, 0, 0, ...)` sets 5 blocks.
- **Overwrite:** every function replaces what is in its way, like `/fill`, except leaves and branches of `nature`, which only grow into air.
- **Return value:** placing functions return how many cells they set.
- **Walls and `facing`:** elements on a wall (`window`, `door`, `balcony`) take the wall cell and `facing`, the direction the **outside** of the wall faces.
- **Roofs** take the wall footprint and `y` = the first layer above the wall tops; they never place anything below `y`.
- **Determinism:** the same call with the same `seed` gives the same blocks on every machine.
- **Finalize:** `finish()` (and every save and render) runs `finalize`, which sets stair corner shapes, connects panes, fences, walls and bars, and completes doors, beds and tall plants. Set `facing`, `half` and `axis` yourself.

- **Round shapes are half a block wider than `r`:** a cylinder of radius 4 is 9 wide. Use 3.5 for 8, 4.5 for 10.
- **Cuts:** `cut="y=12"` uses the coordinates of your build (`"z=4"`, `"x=4"` open it on the side of the camera); `"y:3"` counts layers from the lowest one, terrain included.

## Argument order traps

Pass these with keywords when in doubt.

| Function | Order |
|---|---|
| `shapes.cylinder` | `cx, cz, y0, y1, r` — centre is **x, z**, then the **y range**, then radius |
| `shapes.cone` | `cx, cz, y0, height, r` — **height**, not top y |
| `shapes.ellipsoid` / `sphere` / `dome` | `cx, cy, cz, ...` — centre is **x, y, z** |
| `roofs.spire` | `cx, cz, y, r` — **y before r** |
| `elements.machicolation_ring` | `cx, cz, r, y` — **r before y** (`battlements_ring` is `cx, cz, y, r`) |
| `elements.column` | `x, y, z, height` |
| `elements.chimney` | `x, z, y0, y1` — no y in the position |

## Build (`from mcbuild import Build`)

`Build.set(x, y, z, state)` — one block.
`Build.get(x, y, z)` — the state at a position (`minecraft:air` if empty).
`Build.fill(x1, y1, z1, x2, y2, z2, state)` — a box.
`Build.walls(x1, y1, z1, x2, y2, z2, state)` — the four walls of a box, no floor or ceiling.
`Build.hollow(x1, y1, z1, x2, y2, z2, state)` — a box shell (walls, floor and ceiling).
`Build.clear(x1, y1, z1, x2, y2, z2)` — set a box to air.
`Build.paste(other, dx=0, dy=0, dz=0)` — copy another build in, shifted.
`Build.copy()` — an independent copy.
`Build.rotated(quarter_turns)` — a copy turned clockwise seen from above, states updated; min corner kept.
`Build.mirrored(axis)` — a copy mirrored along `"x"` or `"z"`, states updated.
`Build.bounds()` — `((min_x, min_y, min_z), (width, height, length))` of non-air blocks.
`Build.palette()` — the states used, air first.

## Materials (`from mcbuild import Material`)

`Material.Material(blocks, scale=3.0, seed=0, gradient=None, grain=0.25)` — a textured mix. `blocks`: `["stone", "andesite"]` or `[("stone", 3), ("andesite", 1)]`; `scale`: clump size in blocks; `grain`: 0 calm patches, 1 confetti (keep it under 0.3 on walls); `gradient=(y_bottom, y_top, bottom_blocks)`: below `y_top` the mix shifts towards `bottom_blocks`, fully at `y_bottom` (moss at the foot of a wall).
`material.resolve(spec)` — turn any block spec into a function `(x, y, z) -> state`.

```python
from mcbuild import Build, Material
wall = Material([("stone_bricks", 6), ("cracked_stone_bricks", 1), ("andesite", 1)], seed=2,
                gradient=(0, 4, [("mossy_stone_bricks", 1)]))
b = Build("demo")
b.walls(0, 0, 0, 8, 6, 6, wall)
```

## Painting (`from mcbuild import paint`)

Build in placeholder blocks (one per surface type, e.g. `"white_wool"` for walls), then paint. `weather` repaints that exact block only: trims, battlements and stairs take their final family from the start (since 26.3 wool has stairs and slabs too, so a placeholder there would stay wool, and ask for 26.3).

`paint.weather(b, targets, palette, box=None, reach=4, strength=1.0, scale=4.0, seed=0)` — repaint every `targets` block with a palette ordered light to dark: darker at the foot, in drips below openings and at corners; touching cells never differ by more than one step. Do it after the openings are cut.
`paint.order(blocks, pack=None)` — sort blocks from light to dark.
`paint.jumps(palette, pack=None)` — the neighbours in a palette that will not blend (tint or lightness too far apart); empty when it is fine.
`paint.shade(block, pack=None)` — lightness of a block, 0 to 255.

```python
from mcbuild import Build, elements, paint
b = Build("painted")
b.fill(0, 0, 0, 12, 8, 1, "white_wool")
elements.window(b, 6, 4, 0, "north", width=2, sill="stone_brick")
pale = ["calcite", "white_concrete", "smooth_stone", "andesite", "stone", "stone_bricks"]
print(paint.jumps(pale))                                  # in the textures you render with: these six blend in the game's own
print(paint.jumps(["calcite", "polished_diorite", "diorite", "stone", "stone_bricks"], "bundled"))     # and these in the free pack too
paint.weather(b, "white_wool", pale)
```

## Shapes (`from mcbuild import shapes`)

`shapes.line(b, p0, p1, spec, radius=0.0)` — straight line between two `(x, y, z)` points; `radius > 0` makes it thick.
`shapes.line_cells(p0, p1)` — the cells of that line, without placing them.
`shapes.bezier(b, points, spec, radius=0.0, steps=None)` — smooth curve through control points (roots, branches, bridges).
`shapes.cylinder(b, cx, cz, y0, y1, r, spec, hollow=False)` — vertical; `hollow=True` gives walls only (open top and bottom).
`shapes.cone(b, cx, cz, y0, height, r, spec, hollow=False)` — radius `r` at `y0` to a point.
`shapes.ellipsoid(b, cx, cy, cz, rx, ry, rz, spec, hollow=False, part='all')` — `part`: `"all"`, `"upper"` or `"lower"`.
`shapes.sphere(b, cx, cy, cz, r, spec, hollow=False)`
`shapes.dome(b, cx, cy, cz, r, spec, hollow=True)` — upper half sphere sitting on `y = cy`.
`shapes.torus(b, cx, cy, cz, R, r, spec)` — horizontal ring, major radius `R`, tube radius `r`.
`shapes.arch(b, x0, z0, x1, z1, y, height, thickness, spec, depth=1)` — arch between two feet aligned on x or z, extruded `depth` towards +z (span along x) or +x (span along z).
`shapes.prism(b, points_xz, y0, y1, spec, hollow=False)` — extruded polygon of `(x, z)` points, edges included.
`shapes.rounded_box(b, x0, z0, x1, z1, y0, y1, r, spec, hollow=False)` — a box with its four corners rounded to radius `r` (at most half the shorter side): a rounded keep, a modern block, a basin; `hollow=True` gives walls closed all round.
`shapes.around(cx, cz, r, n=8, start=0)` — `n` spots spread round the wall of `cylinder(..., r, hollow=True)`: `[(x, z, facing)]`, each a wall cell with air outside towards `facing`; `start` in degrees (0 east, 90 south). Windows, doors, buttresses or lamps all round a tower: `for x, z, f in shapes.around(0, 0, 5, 8): elements.window(b, x, y, z, f)`.

## Block families (`from mcbuild.families import family`)

`families.family(name)` — `family("spruce").stairs` → `"minecraft:spruce_stairs"`. Variants: `block, stairs, slab, wall, fence, fence_gate, door, trapdoor, button, pressure_plate, log, stripped_log, wood, planks`; a missing one is `None`, and `family(...).get("stairs")` raises a clear error instead. Names: every wood (`oak` … `cherry`, `pale_oak`, `bamboo`, `crimson`, `warped`) and the stone families (`stone_brick`, `deepslate_tile`, `cobblestone`, `sandstone`, `brick`, `mud_brick`, `tuff_brick`, `blackstone`, `quartz`, `purpur`, `prismarine`, copper...). Typos get a "did you mean".
`families.all_families()` — every family.

## Roofs (`from mcbuild import roofs`)

`roofs.gable(b, x0, z0, x1, z1, y, material, ridge='x', overhang=1, gable_fill=None)` — two slopes, ridge along `"x"` or `"z"`; `material` is a family name (`"spruce"`, `"deepslate_tile"`); odd spans end in a slab ridge; `gable_fill` fills the end triangles.
`roofs.pitched(b, x0, z0, x1, z1, y, material, ridge='x', pitch='classic', overhang=1, trim=None, gable_fill=None, gable_frame=None)` — the gable to prefer. `pitch`: `"low"` (slabs, 1 in 2: alpine), `"classic"` (45°), `"steep"` (2 in 1: nordic), `"swept"` (flat eaves curving up to a steep ridge: storybook), `"gambrel"` (steep then flat: barns). `material`: a family, or a list from the eaves to the ridge. `trim`: a second family for the verges, their underside and the ridge. `gable_frame`: a wood family that timbers the filled gables.
`roofs.lean_to(b, x0, z0, x1, z1, y, facing, material, trim=None)` — one gentle slope falling towards `facing`, over exactly this rectangle: a shed, a workshop, a porch against a wall. `y`: its lowest edge. Returns its highest layer.
`roofs.irimoya(b, x0, z0, x1, z1, y, material, ridge='x', overhang=2, skirt=4, trim=None, gable_fill=None)` — Japanese hip-and-gable roof: a wide hipped skirt with lifted corners under a smaller gable.
`roofs.barrel(b, x0, z0, x1, z1, y, material, ridge='x', rise=None, overhang=1, rib=None, rib_every=6, glass=None, gable_fill=None, cut=None)` — a round vault for stations, markets, workshops, greenhouses; `rib`: a family for bands across it; `glass`: a skylight along the crown; `cut(x, y, z)`: cells left out where another roof crosses.
`roofs.dormer(b, x, y, z, facing, material, wall, glass='glass_pane', trim=None)` — a 3-wide gabled window on a slope falling towards `facing`; `(x, y, z)` = the middle of its front wall, raised to the slope if needed. Call it after the roof. On a house up to 9 deep there is only room right above the wall: give the `z` of the wall itself.
`roofs.hip(b, x0, z0, x1, z1, y, material, overhang=1)` — four slopes.
`roofs.mansard(b, x0, z0, x1, z1, y, material, steep_height=3, top='hip')` — steep lower part, then `"hip"` or `"flat"`.
`roofs.cone_roof(b, cx, cz, y, r, spec, overhang=1, tip=None, rise=1)` — round tower roof; `rise=2` or `3` makes a steep spire; `tip` is a block placed on top.

`roofs.spire(b, cx, cz, y, r, spec, height=None, overhang=1, flare=0.25, tip=None, square=False)` — slender tower roof with flared eaves; default height about 3.5× the radius; `square=True` for square towers (`r` = half the width). On a square tower less than 13 wide take `hip`: this one is full blocks. Prefer it to `cone_roof`.

## Free plans (`from mcbuild import plans`)

L, T, U and courtyard buildings with roofs that meet: see the [wings](recipes/wings.md) recipe.

`plans.Plan(*rects)` — union of rectangles `(x0, z0, x1, z1)`, 5 or more wide. `.grown(north=0, south=0, west=0, east=0)`: outer sides moved out (a jetty); `.cells`, `.ring` (frame), `.inner` (wall behind it), `.room`.
`plans.base(b, plan, y0, y1, spec)` — solid foundation, its top layer `y1` carries the walls.
`plans.storey(b, plan, y0, y1, frame, infill, step=4)` — framed walls from `y0` to the beam at `y1`, emptied inside; `step={"south": 5}`: posts further apart on one side, so that an odd number of bays leaves the middle to the door; `frame=None`: thick masonry. Returns the `Bay`s, to print once before choosing: `facing, x, z, width, y0, y1`, `.middle`, `.outside`. `x, z` lie in the wall itself, one block behind the posts; what stands on the outer face (a dormer, a sign) is one block further out.
`plans.window(b, bay, y, width=0, height=2, wood='spruce', shutters=False, flowers=False, glass='glass_pane')` — as wide as fits; `False` if the bay is too small.
`plans.door(b, bay, wood='dark_oak', step='stone_brick', light=True)` — returns the `(x, z)` in front of it, for the path.
`plans.floor(b, plan, y, spec)` — floorboards inside the walls.
`plans.loft(b, plan, y, spec)` — the floor of a storey under the roof, after the roof and before its stairs: boards over the inner walls too, knee walls where nobody can stand. Returns the `(x, z)` where one stands.
`plans.brackets(b, below, above, y, wood, every=2)` — upside-down stairs under a jetty.
`plans.roof(b, wings, y, material, trim=None, pitch='classic', overhang=1, gable_fill=None, gable_frame=None)` — `wings`: `(x0, z0, x1, z1, ridge)` or `(..., ridge, y)`; valleys where they meet; the eaves of a wing stop at a gable flush with its side. Returns the highest layer.

## Architectural elements (`from mcbuild import elements`)

`elements.column(b, x, y, z, height, spec, base=None, capital=None)`
`elements.beam(b, p0, p1, wood)` — axis-aligned log beam with the right `axis`; `wood`: `"oak"`, `"stripped_spruce"`...
`elements.window(b, x, y, z, facing, width=1, height=2, glass='glass_pane', sill=None, shutters=None, lintel=None, recess=1)` — opening in an existing wall; the pane is recessed only as deep as the wall is thick; on a wall two blocks thick keep `recess=1`, or cut the block behind yourself; `sill` and `shutters` accept a family name (`"spruce"`).
`elements.flower_box(b, x, y, z, facing, width=1, wood='spruce', flowers=('poppy', 'dandelion', 'azure_bluet', 'oxeye_daisy'))` — potted flowers on a ledge outside a window: same position, facing and width as `window`; replaces its sill.
`elements.door(b, x, y, z, facing, wood='oak', hinge='left', step=None, frame=None)` — two-block door in the wall cell; `step="spruce"` puts a stair outside at `y - 1` when the floor is above the ground (always pass it when the floor is raised); `frame="spruce"` adds log posts on both sides and a lintel.

`elements.flush_doors(b)` — whole glass in every window that touches a door (panes leave a gap, and a window half panes, half blocks looks patched); `door` does it for glass already there, call this when windows come after the doors.

`elements.flight(points, top, foot, width=2, side='left')` — plan of an outdoor stair `{(x, z): (y, facing)}` along straight legs, with flat landings at the turns; `top` and `foot` are the y of the ground blocks at both ends. Use the plan in the heightmap too, so that the ledge follows it.

`elements.lay_flight(b, plan, spec, landing=None, under=None, deep=2, headroom=3)` — builds it.
`elements.timber_frame(b, x0, z0, x1, z1, y0, y1, frame, infill, step=4)` — `frame`: `"spruce"` or `"stripped_spruce"`; the four walls of one storey as a closed timber frame: log posts at the corners and every `step` blocks over the full height, log beams at `y0` and `y1`, `infill` (planks, a `Material`, plaster) in the panels. Stack storeys by sharing the beam row (`y1` of one = `y0` of the next). Put windows in the middle of the panels.
`elements.balcony(b, x, y, z, facing, width, depth, floor, railing)`
`elements.chimney(b, x, z, y0=None, y1=None, spec='bricks', cap='auto', smoke=False)` — comes out of the roof at `(x, z)` (build the roof first) and ends just above the ridge; give `y0`, `y1` only for another height. `smoke=True` ends it with a smoking campfire hidden by trapdoors; otherwise a wall tops it.
`elements.trim(b, x0, z0, x1, z1, y, spec, outward=1)` — cornice ring; a family name gives upside-down stairs facing inward.
`elements.battlements(b, x0, z0, x1, z1, y, spec, merlon=1, gap=1)` — crenellations on a rectangle ring; corners always solid.
`elements.battlements_ring(b, cx, cz, y, r, spec, merlon=1, gap=1)` — crenellations on a round tower.
`elements.machicolation(b, x0, z0, x1, z1, y, spec, corbel='stone_brick', spacing=2, battlement=True)` — corbelled head of a square tower: a parapet one block out on upside-down stairs with shadow gaps. `y` = first layer above the wall; it uses `y .. y + 2`, merlons at `y + 3`. With `battlement=False` put a `spire` at `y + 3`.
`elements.machicolation_ring(b, cx, cz, r, y, spec, corbel='stone_brick', spacing=2, battlement=True)` — the same on a round tower of radius `r`.
`elements.spiral_stairs(b, cx, cz, y0, y1, r, material, core=None, clockwise=True, arrive=None, landings=())` — one step per layer around a centre column (integer centre only); put it in a hollow tower of radius `r + 1` so steps rest on the wall. `arrive="north"`: the last step ends on that side, at the upper door; `landings`: the floor layers in between that also open on that side. It does not cut the floors it goes through: clear the ring `r` in each. With `r=2` a gap stays around the core: prefer `r=1`, or a core of 3x3.

## Interiors (`from mcbuild import interiors`)

Call these last, once walls, floors, ceilings, doors and windows are in place.

`interiors.furnish(b, x0, z0, x1, z1, y, room='living', wood='spruce', accent='red', hearth='brick', keep=(), seed=0)` — furnish the room between the walls `x0..x1, z0..z1`, `y` = first air layer. `room`: `living, bedroom, kitchen, dining, tavern, library, workshop, storage, bathroom`. Doors, stairs and windows stay usable and the whole floor stays walkable. `hearth`: stone family of the fireplace, or `None`. Split a big space (over about 60 cells) into zones with one call each, and look at it with `render.floors`: a room full of stairs and posts may stay half empty.
`interiors.furnish_round(b, cx, cz, r, y, room='living', wood='spruce', accent='red', hearth='brick', keep=(), seed=0)` — `furnish` for the round room inside `shapes.cylinder(b, cx, cz, ..., r, hollow=True)`: `r` is the wall's radius, `y` the first air layer; furniture against the curved wall, facing the middle, stairs and doors kept free.
`interiors.staircase(b, x, y, z, facing, rise, wood='spruce', railing=True)` — a straight flight climbing towards `facing`, `rise` steps, the last one level with the upper floor (floor blocks at `y + rise - 1`); opens and rails the floor above. Returns the cells to pass as `keep=` to `furnish` on both floors.
`interiors.chest_wall(b, x, y, z, facing, length, height=2, labels=(), wood='spruce')` — real storage: double chests side by side along a wall, from `(x, y, z)` towards the east or the south, with a sign above each pair (`labels=("Wood", "Stone")`). Returns the number of double chests.

```python
from mcbuild import Build, elements, interiors
b = Build("two_rooms")
b.fill(0, 0, 0, 10, 9, 8, "calcite")
for floor in (0, 4):
    b.fill(1, floor, 1, 9, floor, 7, "oak_planks")
    b.fill(1, floor + 1, 1, 9, floor + 3, 7, "air")
elements.door(b, 5, 1, 8, "south")
stairs = interiors.staircase(b, 3, 1, 1, "east", 4)
interiors.furnish(b, 1, 1, 9, 7, 1, "living", keep=stairs)
interiors.furnish(b, 1, 1, 9, 7, 5, "bedroom", accent="blue", keep=stairs)
```

## Nature (`from mcbuild import nature`)

How to use it all: [nature.md](nature.md).

`trees.tree(b, x, y, z, kind='oak', height=None, seed=0, size='medium', leaves=None, lean=None, details=True)` — also `nature.tree`. Kinds: `oak, birch, spruce, pine, dark_oak, pale_oak, cherry, azalea, jungle, acacia, mangrove, willow, palm, cypress, poplar` (26.3)`, dead`; sizes `small, medium, large, huge`; `height` up to 60 and more; `leaves`: other leaf kinds on the same shape. Stands on `(x, y - 1, z)`; never grows into a build.
`nature.woods(b, ground, kinds=('oak', 'birch'), density=0.6, sizes=('small', 'medium', 'medium', 'large'), keep=(), clearings=0.3, floor=True, litter=None, seed=0)` — plant a wood with its floor; `keep`: `(x, z)` cells left open. Returns the trees placed.
`nature.fallen_log(b, x, y, z, kind='oak', length=None, facing='east', seed=0, with_stump=True)` — stump and mossy trunk.
`nature.stump(b, x, y, z, kind='oak', height=1, seed=0)`
`nature.boulders(b, x, z, ground, size=2.0, n=3, seed=0, palette=None)` — a group of rocks set in the ground, with pebbles and ferns.
`nature.trail(b, points_xz, ground, width=3, mix=('dirt_path', 'dirt_path', 'coarse_dirt', 'rooted_dirt'), stones='gravel', edge=True, seed=0)` — a curved, worn path; `mix` from the middle to the rim. Prefer it to `path`. On a slope steeper than a block every 2, add the steps yourself: a stair in each cell where the trail climbs.
`nature.overgrow(b, box=None, amount=0.35, seed=0)` — vines, leaves and moss on the outside of built walls. `box=((x0, y0, z0), (x1, y1, z1))`.
`nature.bush(b, x, y, z, size=1, seed=0, kind='oak', shade=True)` — kind: any leaves; darker ones below unless `shade=False`.
`nature.canopy(b, cx, cy, cz, r, kind='oak', seed=0, flat=0.7)` — a noisy leaf crown centred on a point (for big custom trees); grows only into air.
`nature.rock(b, cx, cy, cz, size, seed=0, palette=None)`
`nature.terrain(b, x0, z0, x1, z1, base_y, amplitude, scale=24.0, seed=0, surface='grass_block', under='dirt', depth=3, fill='stone', heightmap=None)` — returns `ground`, a dict `{(x, z): surface_y}` that `path`, `pond` and `place_along` use. `heightmap(x, z)` gives the height itself, `base_y` is not added to it.
`nature.crag(cx, cz, r, height, reach=14.0, ledges=3, seed=0)` — a `heightmap` for `terrain`: a rocky hill with a flat top of radius `r`, falling to 0 in cliffs and ledges.

`nature.cascade(b, ground, points_xz, width=3, rock=None, gully=4, seed=0)` — a stream that falls from ledge to ledge down the terrain, in its gully; returns the wet cells. Shape the cliffs in the heightmap first. It stops at the lake it meets.
`nature.basalt(b, cells, ground, height=10, width=3.5, seed=0)` — basalt pillars side by side on the `(x, z)` cells, the tallest in the middle; updates `ground`. For the edge of a sea of lava or a volcanic coast.
`nature.rock_slopes(b, ground, rock=None, steep=2, seed=0)` — bare rock in strata where the ground is steep, soil untouched where it is flat. Call it right after `terrain`.
`nature.icicles(b, x, y, z, length, up=False, kind='icicle')` — one icicle (or `"pointed_dripstone"`, `"sulfur_spike"`) from `(x, y, z)` down, with the right shape at each level; stops at what is in its way.
`nature.undergrowth(b, ground, density=0.25, flowers=('oxeye_daisy', 'cornflower', 'poppy'), seed=0, keep=())` — grass, ferns, flowers and low bushes in drifts, denser at the foot of walls. `keep`: `(x, z)` cells left bare. Call it last.
`nature.path(b, points_xz, width, spec=None, ground=None, y=None)` — paving with its own `spec` and an exact width; without a `spec` on natural ground it is a `trail`.
`nature.river(b, ground, points_xz, width=5, depth=2, seed=0, decor=True)` — a river along a smooth curve through the points, carved into the terrain at one water level, deeper in the middle, sloping banks, closed ends, reeds and lily pads; updates `ground` (the bed under water) and returns the wet `(x, z)` cells. Call it right after `terrain`. With the ground of `land.read`, a river that starts or ends in a lake or a pool takes its level and joins it. See the [river](recipes/river.md) recipe.
`nature.pond(b, cx, cz, r, ground, depth=2, seed=0, decor=True)` — carves and fills a pond with a living bank; updates `ground`.

## A world to open in the game (`from mcbuild import world`)

Needs Minecraft 26.4 or newer. How to plan one: [worlds.md](worlds.md).

`world.save(b, name, spawn=None, yaw=180, around='sea', level=None, biome='plains', biomes=(), nether=None, nether_biome='nether_wastes', mode='creative', seed=0, version=None, folder=None)` — writes the build as a world at its own coordinates (sea at y=62) and returns the folder. `around`: sea, grass, void; `mode`: creative, adventure, survival. Never replaces a world that was opened.
`world.travel(b, x, y, z, facing, lines, to, yaw=0, dim=None, wood='oak', colour='black')` — a sign that takes who clicks it to the block `to`; `dim="nether"` or `"overworld"` to change dimension. Place these last.

## Changing land that exists (`from mcbuild import land`)

`area`: cells `(x, z)` or `(x, y, z)` (the selection of the editor), or two opposite corners. Each tool updates `ground` and returns the `(x, z)` columns changed. How to choose: [terraforming.md](terraforming.md).

`land.read(b)` — the ground of a build, `{(x, z): y}` under plants and trees, with `.water` (`{(x, z): level}`), `.built` and `.trees`. The tools of `nature` take it as `ground`. Read again after building or after `nature`.
`land.columns(area, grow=0)` — the set of `(x, z)` columns of an area, `grow` blocks wider on every side.
`land.hill(b, ground, area, height=8, seed=0, rock=None)` — a natural hill, highest in the middle of the area, nothing at its limits. `rock`: a block spec for steep faces instead of the rock of the place.
`land.mountain(b, ground, area, height=None, seed=0, rock=None, snow=None)` — a mountain with ridges and valleys worn by the rain, that lead down to the limits of the area, rivers and houses. `snow`: `True`, `False` or the y where it begins.
`land.island(b, ground, area, height=None, seed=0, rock=None, snow=None)` — an island in open water, with beaches, rocky capes and shallows; `height` is above the water.
`land.sea(b, area, y=62, depth=12, seed=0, fluid='water')` — open water with its bed, to start a scene of islands; returns the ground. `fluid="lava"`: the sea of the Nether.
`land.canyon(b, ground, area, depth=None, width=None, path=None, water=False, seed=0, rock=None)` — a winding gorge with walls in steps, level beds of rock and a floor to walk on. `path`: its middle line; `water=True`: a stream.
`land.cave(b, ground, area, size=None, lush=False, lit=True, seed=0)` — a cave you walk into, with a hall and side chambers; the land above does not move. `lit`: glow lichen where monsters could appear.
`land.arch(b, ground, area, height=None, seed=0, rock=None)` — a natural arch of rock along the length of the area, on land or in the water.
`land.dig(b, ground, area, depth=4, water=False, seed=0, rock=None)` — a hollow; the river beside comes in at its level; `water=True` makes a lake.
`land.flatten(b, ground, area, y=None, seed=0, rock=None)` — a level place; the slope around it is taken inside the area.
`land.cliff(b, ground, area, height=None, facing=None, seed=0, rock=None)` — a rock face with ledges looking at `facing`; both are found from the slope when left out.
`land.waterfall(b, ground, area, height=None, facing=None, width=None, path=False, seed=0, rock=None)` — a stream that drops from a curved cliff straight into a pool, with a gentle side to walk up. `height`: from the pool to the lip; `width`: columns of falling water; `path=True`: a trail up.
`land.smooth(b, ground, area, amount=1.0, steepest=None, seed=0, rock=None)` — gentler land; `steepest=1`: no step higher than a block.

## Villages (`from mcbuild import village`)

See the [village](recipes/village.md) recipe. `ground` is what `land.read(b)` or `nature.terrain` returned (`land.read` for `settle`: it knows the buildings).

`village.house(width=11, depth=9, storeys=2, wing=None, ground='stone', jetty=('south',), ridge='x', roof='mangrove', trim='dark_oak', pitch='swept', wall='white', wood='dark_oak', colour='spruce', dormers=1, flowers=True, shutters=True, rooms=('living', 'bedroom', 'storage'), chimney='left', accent='red', flip=False, seed=0)` — a furnished house, front to the south: returns `(build, gate)`, `gate` the `(x, z)` in front of its door. `ground`: stone, rubble, brick, timber; `wing=(x0, z0, x1, z1)` comes out of one side by 5 blocks or more; two storeys need 11 wide.
`village.relatives(n, wood='dark_oak', seed=0)` — the arguments of `n` houses of one family, no two neighbours alike: `village.house(**k)`.
`village.settle(b, ground, part, gate, at, side='south', y=None, margin=2)` — turns a building so that its door looks to `side`, sets the cell in front of the door at `at`, levels its plot and joins the slope. `ValueError` if it would run into another building. Returns a `Spot`: `door, side, y, foot`.
`village.street(b, ground, points, width=4, spec=PAVING, slab='cobblestone', fray=0.5, seed=0)` — paved, curved, follows the slope with a slab before each step. Returns `{(x, z): y}`, the ways.
`village.square(b, ground, x, z, radius=11, spec=PAVING, ring='polished_andesite', y=None, seed=0)` — level and paved; returns its ways too.
`village.doorstep(b, ground, spot, ways, spec=PAVING, width=3)` — paves from a door to the nearest way.
`village.stall(b, x, y, z, facing='south', goods='fruit', colour='red', wood='spruce')` — a market stall; `(x, y, z)`: the middle of its counter; goods: fruit, fish, flowers, bread, cloth.

## Steam and copper (`from mcbuild import steam`)

For the [steampunk](styles/steampunk.md) style, but also clock towers, mills and stations. The copper is waxed, so it keeps its colour.

`steam.gear(b, x, y, z, axis='z', radius=4, spec='waxed_cut_copper', tooth=None, teeth=None, spokes=4, hub='gold_block', rim=1.2, turn=0.0)` — a cog wheel one block thick; `axis="y"` lays it in a floor; `spokes=0, hub=None` makes a ring round a window. Two wheels mesh when their centres are `radius + radius + 1` apart and one has `turn=.5`.
`steam.clock(b, x, y, z, facing='south', radius=4, hour=10, minute=10, dial='smooth_quartz', ring='waxed_cut_copper', hand='polished_blackstone', mark=None, hub='waxed_copper_block')` — `(x, y, z)`: the middle of the dial, in the wall.
`steam.pipe(b, points, spec='waxed_copper_block', joint='waxed_exposed_copper', thin=False)` — legs along x, y or z through `points`; `thin=True`: a tube of rods.
`steam.smokestack(b, x, z, y0, y1, radius=3, top=None, spec='bricks', band='waxed_cut_copper', cap='polished_blackstone_bricks', smoke=True)` — a round factory chimney that narrows, with bands, a crown and smoke.
`steam.airship(b, x, y, z, facing='south', length=60, radius=None, canvas='smooth_sandstone', stripe='red_wool', metal='waxed_cut_copper', wood='spruce', frame='dark_oak', emblem='gold_block')` — balloon, fins, ship, cabin, hold and propellers; `(x, y, z)`: the middle of the floor of its deck. Returns `.port`, `.starboard` (its gates), `.helm`, `.balloon`.

## Gothic stonework (`from mcbuild import gothic`)

For the [gothic](styles/gothic.md) style and the [chapel](recipes/chapel.md) recipe, but also castles, colleges and ruins. On a wall, `(x, y, z)` is a cell of its **outer face** and
`facing` the side it looks to; the tools work inwards from there. Widths are odd. `rise`: height of the curve from the springing to the point, half the span at least.

`gothic.arch(b, x, y, z, facing, width=5, height=9, rise=None, depth=1, frame=None)` — cuts a pointed opening; `(x, y, z)`: its lowest middle cell; `frame`: the stone round it on the face. Returns the cells opened.
`gothic.window(b, x, y, z, facing, width=5, height=12, rise=None, depth=2, frame='stone_bricks', glass='blue', sill=None)` — set back in the last of its `depth` layers, with mullions from 5 wide and an eye from 7. Glass: blue, red, green, gold, purple, pale, or four colours; `sill`: a family.
`gothic.rose(b, x, y, z, facing, radius=6, depth=2, stone='stone_bricks', glass='blue')` — a round window; `(x, y, z)`: its middle. Radius 2 to 8.
`gothic.portal(b, x, y, z, facing, width=3, height=9, orders=3, depth=None, stones=('polished_andesite', 'stone_bricks'), tympanum='chiseled_stone_bricks', doors=True, wood='dark_oak', rise=None)` — a deep doorway in a wall `orders + 1` thick at least; `y`: walking height. The outer opening is `2 * orders` wider.
`gothic.arcade(b, x, y, z, facing, arches, height=4, stone='stone_brick', post=None, back=None)` — small arches between thin posts, `3 * arches + 1` long towards +x or +z from `(x, y, z)`: gallery, cloister.
`gothic.gable(b, x, y, z, facing, width, height, stone='stone_brick', fill=None)` — a steep gable with crockets, one block in front of the wall, over a door or a window.
`gothic.rib_vault(b, x0, z0, x1, z1, y, rise, web='calcite', rib='stone_bricks', boss='chiseled_stone_bricks', walls='xz')` — one bay over the **free** cells. `walls`: where a wall stands beside it: "xz" a closed room, "x" a nave along z whose bays share the rows z0 and z1, "z" a nave along x, "" a bay on four pillars. Returns the layer above the crown.
`gothic.apse_vault(b, cx, cz, facing, radius, y, rise, web='calcite', rib='stone_bricks', boss='chiseled_stone_bricks', bays=5, inner=0.0)` — the round end; `radius`: of its free cells (6.5 for a nave 13 wide); `inner`: the ring over an ambulatory.
`gothic.apse_openings(b, cx, cz, facing, inner, outer, y, width=3, height=10, rise=None, bays=5, glass=None, frame=None)` — one arch, or window with `glass`, in the middle of each bay of a round wall between `inner` and `outer`. `facing` may be any direction `(dx, dz)`: chapels round a choir.
`gothic.round_roof(b, cx, cz, facing, radius, y0, y1=None)` — carries a straight roof round the apse, with the same slope.
`gothic.buttress(b, x, y, z, facing, stages, width=3, spec='stone_bricks', cap='stone_brick')` — steps back as it rises; `stages=[(top, depth), ...]`, the deepest first; `(x, y, z)`: its middle cell at the foot, against the wall.
`gothic.flying_buttress(b, x, y, z, facing, reach, drop, spec='stone_bricks', coping='stone_brick')` — from the free cell against the high wall to a pier `reach` blocks away, `drop` lower. `facing` may be `(dx, dz)`.
`gothic.pinnacle(b, x, y, z, height=6, stone='stone_brick', size=1)` — 1 or 3 wide.
`gothic.spire(b, cx, cz, y, radius, height, spec='stone_bricks', rib='polished_andesite', crocket='stone_brick')` — hollow, eight sides.
`gothic.rise_at(u, span, rise)` — the curve itself, for shapes of your own.

## Giant trees to live in (`from mcbuild import grove`)

For the [elven](styles/elven.md) style and the [tree house](recipes/treehouse.md) recipe, but also stilt villages, perched harbours and cliff villages: `Walks` needs no tree.
Angles in degrees: 0 = east, 90 = south. Every height is that of the feet: a deck at 20 has its floor at 19. Order: trunks, ways, houses, crowns.

`grove.trunk(b, x, y, z, height, girth, seed=0, bark=BARK, **shape)` — a bare trunk, planted at once; `y`: the first layer above the ground; `girth`: its radius. Returns the `Giant`. `shape`: `lean`, `twist`, `ridges`.
`grove.giant(b, x, y, z, height=56, girth=4, seed=0, keep=(), ground=None, crown=0.6, spread=15, boughs=9, bark=BARK, leaves=GOLD, plant=True, **shape)` — a whole giant tree at once, which grows round the cells of `keep`.
On a `Giant` t: `t.centre(h)` and `t.girth(h)`, h above its foot; `t.crown(start=0.6, spread=15, boughs=9, ground=None)`, `t.brackets(y, r, n=7)` under a deck, `t.limb(points, r0, r1=0.3)`, then `t.plant(b, keep=(), leaves=GOLD)`.
`grove.Walks(trees=(), floor='spruce_planks', rim='dark_oak_planks', slabs='spruce', rail='dark_oak', lamp='lantern')` — decks, ramps and bridges, planned together; `trees`: the giants that go through the decks.
On `Walks` w: `w.deck(cx, cz, r, y)`; `w.ramp(cx, cz, r, y0, y1, end=90, width=2, clockwise=True)` returns the cell where it starts; `w.bridge((x, z, y), (x, z, y), width=3, sag=2)` from the middle of a deck to the middle of another.
Then `w.build(b, lamps=8)` lays them with their railings, `w.clear()` gives the cells to keep free, and `w.cells()` says what is where: `{(x, z): {height in half blocks: "deck" | "ramp" | "bridge" | "under"}}`.
`grove.bower(b, cx, y, cz, r=5, doors=(90,), height=4, bays=None, wall='pale_oak', frame='stripped_dark_oak_log', roof='dark_prismarine', rib='waxed_oxidized_cut_copper', glass='glass', eaves=2.4, pitch=1.7, tip='lightning_rod', trunk=None, floor=None)` — a round house under a swept roof; `doors`: angles; `trunk`: the giant it goes round; `glass=None`: an open pavilion. Returns the cells to add to `keep`.

## Machines (`from mcbuild import machines`)

Redstone that must still work once the build is finished. Call `keep(b)` last. How to use them: [machines.md](machines.md).

`machines.secret_door(b, x, y, z, facing='south', rock=None)` — a door two wide and two high that looks like the wall, with a button outside and one inside (Minecraft 1.21+). `(x, y, z)`: lowest cell of the opening, on the left seen from outside, one block behind the face; needs rock 10 wide, 6 high, 6 thick. Returns the door: `.close()`, `.open()`, `.opening`, `.outside`, `.inside`, `.cells`.
`machines.secret_stairs(b, x, y, z, going='east', depth=8, tread=None, rim=None, lamp='ochre_froglight', rock=None, wall=None)` — a floor that opens on stairs two wide that come out of both walls below, and closes again, one lever above and one below (Minecraft 1.21+). `(x, y, z)`: first cell of the opening for who goes down, on the left hand, `y` the floor itself; `going`: the way down; `depth` 5 to 12: one comes out at `y - depth`, `depth` cells further. The floor slides under what stands on each side, two deep and three long. Returns `.opening`, `.steps`, `.top`, `.foot`, `.cells`, `.open()`, `.close()`.
`machines.hidden_stairs(b, x, y, z, facing='south', up='left', steps=7, tread=None, rock=None)` — 2 to 12 steps that come out of one wall, up to a floor above that is already open, and go back in (Minecraft 1.21+). `(x, y, z)`: the wall's block that is the lowest step, `y` the first layer of air; the floor above is `y + steps + 1`; needs a wall 6 thick and 9 blocks of it beyond the lowest step. Returns `.steps`, `.sill`, `.foot`, `.top`, `.cells`, `.out()`, `.back()`.
`machines.fit(b, machine, x, y, z, facing='south', skin=None)` — a tested circuit (a file or a `Build`) set in the build with its air. `skin={"white_concrete": "stone"}`: other blocks for those that show.
`machines.dust(b, cells, on='stone')` — redstone dust with the connections the game gives it; it climbs steps of one block.
`machines.keep(b)` — every machine as it was set, painted rock aside; returns how many blocks had changed. Call it after `light`, `physics` and planting.
`machines.damaged(b)` — the changed cells of each machine that no longer is as it was set.
`machines.movable(state)` — whether a sticky piston can carry this block and it carries power: a plain full block.

## Mechanisms from Circuit Lab (`from mcbuild import circuits`)

Circuits that another skill, `redstone`, tested in the real game; the finished build is tested there too. How to use them: [circuit-lab.md](circuit-lab.md).

`circuits.where()` — the folder of Circuit Lab, or None when it is not on this computer (then the others raise `RuntimeError`, which says what to do).
`circuits.shelf(*words)` — what it has tested, one line each: name, size, ports.
`circuits.load(name)` — a `Mechanism` of its library: `ports`, `credits`, `scenario`, `box()`, `after(("press", "outside"))` (as the game leaves it after that gesture).
`circuits.wrap(circuit, scenario=None, name='circuit', spam=None)` — a `Mechanism` from a circuit just made with its toolkit, `redkit`.
`circuits.place(b, mechanism, x, y, z, port=None, facing='south', front='south', skin=None, hollow=True)` — set in the build, `port` at `(x, y, z)`. Returns `ports` in the build and `cells`; `machines.keep(b)` protects it.
`circuits.hidden_door(b, x, y, z, facing='south', rock=None, lamp='ochre_froglight', draft=False)` — a door three wide and three high that looks like the wall, with a button outside and one inside. Set as `machines.secret_door`, in a wall 15 wide, 11 high and 8 thick behind its face. `open()`, `close()`, `opening`, `outside`, `inside`. `draft=True`: the look alone, without redstone nor lab.
`circuits.watch(machine)` — a `secret_door`, `secret_stairs` or `hidden_stairs` takes part in the trial too; call it when the walls are painted and the machine shut.
`circuits.trial(b, margin=2)` — every mechanism tried again in the real game, in the finished build; `.ok`, and `print()` says where something goes wrong. Some minutes.

## Sound and light (`from mcbuild import signals`)

Lights that flash for ever, an alarm, a machine that makes an unbearable noise, and the lines between them. How to use them: [machines.md](machines.md).

`signals.Circuit(b, on='stone')` — a circuit being drawn; `on` holds the dust. Draw every part first, lay them with `done()`. Its methods:

- `c.lever(x, y, z, going='south', block='red_concrete', facing='north')`: a lever on a plain block that stands on the floor, its wire under that floor. Returns the cell where the line begins.
- `c.line(corner, corner, ...)`: dust from corner to corner in the direction of the power, flat or one up or down a step; repeaters come by themselves.
- `c.part(drawing, x, y, z, turns=0)`: a drawing of your own, `{(i, j, k): block or "wire"}`; `c.add(cells)`: blocks already set that belong to the circuit (a lamp under a line).
- `c.done()`: lays the dust and the repeaters, remembers the machine; `ValueError` where no power arrives.

Each part returns `.start` (where the line that feeds it ends), `.end` (where a line leaves it), `.voices`, `.lamps` and `.cells`:

`signals.noise(c, x, y, z, going='east', long=4)` — the noise machine: 7 + `long` blocks along `going`, 12 across, 3 high; heard 48 blocks away through any wall (Minecraft 1.20+).
`signals.alarm(c, x, y, z, going='east')` — a slow beat for red lamps, as long as it is fed: 4 long, 3 across, 1 high.
`signals.busy(c, x, y, z, going='east')` — an uneven beat that starts by itself and never stops: 12 long, 8 across, 3 high, in the dark.
`signals.blinkers(c, x, y, z, going='south', length=24, delays=(1, 2, 2, 3, 4), sides=(-1, 1), lamp=None, body='black_concrete')` — the inside of a row of cabinets whose lights run along it, fed from under the floor. `sides`: 1 the left of `going`, -1 its right.
`signals.starved(b, cells)` — the dust, repeaters, lamps and notes among `cells` that no power can reach.

## Outdoor props (`from mcbuild import props`)

`(x, y, z)` is the first free block above the ground. Where to put them: [nature.md](nature.md).

`props.well(b, x, y, z, wood='spruce', stone='cobblestone', seed=0)` — 5 wide with its roof.
`props.lamp_post(b, x, y, z, style='hanging', wood='spruce', height=4, facing='south', light='lantern')` — styles: `lantern, hanging, double, stone`.
`props.bench(b, x, y, z, facing='south', wood='spruce', length=2)`
`props.sign(b, x, y, z, facing='south', lines=('',), wood='oak', colour='black', glow=False)` — a sign with its words, 1 to 4 lines of 15 letters, on the wall behind it or standing. `glow` with white or yellow on dark wood is read from afar. The words are saved in every format; the renders show the board only.
`props.cart(b, x, y, z, facing='south', wood='spruce', load='hay', seed=0)` — loads: `hay, barrels, pumpkins, logs, flowers, empty`.
`props.woodpile(b, x, y, z, facing='south', kind='spruce', length=4, height=2, seed=0)`
`props.crates(b, x, y, z, n=5, seed=0)`
`props.garden_bed(b, x0, z0, x1, z1, y, crops=('wheat', 'carrots', 'potatoes', 'beetroots'), wood='spruce', seed=0)` — `y` is the soil layer.
`props.farm(b, x0, z0, x1, z1, y, crops=('wheat', 'carrots', 'potatoes', 'beetroots'), wood='spruce', gate='south', seed=0)` — a field to live from: the box is its fence; water within 4 blocks of every plant, a gate, lanterns, a composter. Returns the number of plants. `garden_bed` is only pretty.
`props.flower_bed(b, x0, z0, x1, z1, y, back='north', edge=None, seed=0, tall=('rose_bush', 'peony', 'lilac'), middle=('allium', 'cornflower', 'oxeye_daisy', 'fern'), low=('azure_bluet', 'poppy', 'pink_petals[flower_amount=4,facing=north]'))` — tall plants at the `back`.
`props.fence_line(b, points_xz, ground, wood='spruce', posts=5, worn=0.08, gates=(), seed=0)` — follows the ground.
`props.campfire_ring(b, x, y, z, wood='spruce', seed=0)`
`props.scarecrow(b, x, y, z, facing='south')`
`props.water_wheel(b, x, y, z, radius=4, axis='x', width=3, shaft=0, wood='spruce', hub='dark_oak')` — the wheel of a water mill, its hub at `(x, y, z)`: rims, spokes, boards between them. `axis` is the way of its axle; put the hub `radius` - 1 above the top layer of the water; `shaft` is how far the axle goes towards the mill (negative: west or north).
`props.boat(b, x, y, z, facing='east', kind='row', wood='spruce', paint='spruce', sail='white_wool', raised=True, gear=True)` — a boat afloat: `(x, z)` the middle of its stern, `y` the top layer of the water, the bow towards `facing`. `kind="row"`: 6 long, 3 wide; `"sail"`: 13 long (15 with the bowsprit), 5 wide, a mast 12 high, a keel one block under the water. `paint`: the wood family of the gunwale (`mangrove` red, `warped` teal, `cherry` pink, `bamboo` yellow). Leave a free block between hulls, piles and quays.

## Composition (`from mcbuild import compose`)

`compose.repeat(b, part, count, dx=0, dy=0, dz=0, origin=(0, 0, 0))`
`compose.place_along(b, part, points_xz, spacing, y=None, face_path=True, ground=None)` — draw `part` around `(0, 0, 0)` as if the path ran east; copies turn to follow it.
`compose.symmetric(b, part, axis, centre)` — the part and its mirror across `axis = centre` (half-integers allowed).

## Finishing and checking

`workflow.finish(build, base, views=('sw', 'ne'), scale=None, version=None, cut=None, pack=None, formats=None, area=None)` — `base` is a bare name (`"cabin"`: the shared folder, renders in its `previews/`) or a path. Finalize, save `<base>.schem`, `.litematic` and (≤ 48 per side) `.nbt`, render `<base>_<view>.png`, lint, print a summary; returns `{"files", "copies", "images", "issues", "notes", "size", "blocks", "needs"}` (`needs`: the minimum version, `None` for 1.20.1). `formats`, `version` and `pack` default to what `setup` remembers; with a bare name, the schematic is also copied into the game folder it knows. `cut="y:12"` keeps layers up to 12 above the bottom (also `x:` and `z:`).
`workflow.shared_folder()` — the folder that collects every build: `~/Gablecraft`, or `GABLECRAFT_DIR` if set.
`lint.lint(build, pack=None)` (or `lint(build)` after `from mcbuild import lint`) — list of `Issue(kind, message, where)`; kinds `flat_wall`, `flat_roof`, `floating`, `unknown_block`, `log_infill` (a panel of horizontal bark logs), `door_step` (a door a block above the ground: add a stair), `door_blocked`, `door_hidden` (a pillar or a cupboard right in front of a part of a doorway, with or without a door), `unreachable` (a door nobody can walk to from the edge of the plot: a closed courtyard, missing stairs or landing, furniture in the way), `would_drop` (a lantern that hangs from nothing, sand over a void...), `would_flow`, `would_melt`, `blind_window` (glass in front of a wall nobody cut), `dark` (indoor floor without light), `contrast` (a roof that melts into the walls). `lint.BUGS`: the kinds that are bugs, not advice. Blocks newer than the bundled pack (e.g. poplar, 26.x) count as unknown unless `pack=` is the user's pack or client jar; `finish(pack=...)` passes it on.
`study.study(build)` — measures a build as a viewer sees it: facade relief, share of small detail, glass, materials of walls and roof, furnishings per 100 floor cells, lights. Use it on your build, or on a schematic whose style the user wants you to match.
`study.section(build, axis, at)` — one slice as text (plane `x = at` or `z = at`), to read how a wall, an eave or a roof is made.
`study.report(m)` — the same as readable lines (also `python scripts/mcbuild study file`).
`study.contrast(build, pack=None, area=None)` — roof against walls: `roof`, `walls` (main material, lightness), `gap`, `hue`, `enough`, `light` (share of light blocks on each side); `None` without a pitched roof.
`connect.finalize(build)` — the copy with connections and shapes fixed (done for you by `finish`).

```python
from mcbuild import Build, finish
b = Build("hut")
b.fill(0, 0, 0, 6, 0, 6, "cobblestone")
b.walls(0, 1, 0, 6, 3, 6, "oak_planks")
result = finish(b, "out/hut", scale=4)
assert result["files"]
```

## In the game (`from mcbuild import light, physics, stock, likeness`)

How and when: [survival.md](survival.md).

`light.brighten(build, lamp='lantern', area=None, limit=400)` — a lamp in every dark indoor place; `area=((x0, y0, z0), (x1, y1, z1))`. Returns how many. Call it last.
`light.dark(build, light=None)` — indoor cells at light 0.
`light.levels(build)` — `{cell: block light}`.
`light.level(state)` — the light a block gives, 0 to 15.
`light.rooms(cells)` — cells grouped by place, the largest first.
`physics.mend(build)` — repair or remove what the game would drop, turn grass shut in under a block into dirt and put out empty furnaces; returns the number of blocks changed.
`physics.put_out(build)` — put out the furnaces, blast furnaces and smokers, which a schematic leaves empty; returns their number. `physics.mend` and `light.brighten` do it.
`physics.troubles(build)` — what the game would change: `(kind, message, where)`.
`stock.Stock(spec)` — the blocks somebody has: a file, a text, a list or a dict.
`stock.materials(build, ground=False)` — `{item: number}`.
`stock.items(state)` — the items that one block costs.
`stock.amount(n)` — a number in shulkers and stacks.
`stock.missing(build, stock, ground=False)` — `[(item, needed, there)]`.
`stock.fit(build, stock, ground=False, pack=None)` — `(build, {"swapped", "missing"})` with the blocks of the stock.
`stock.table(build, have=None, ground=False)` — the list as text.
`likeness.compare(build, picture, view='south', out=None, above=None, area=None, outline=None, crop=None, mirror=False)` — `score` (0 to 100), `proportions` (picture, build), `notes`, `image`.
`likeness.load_picture(path, most=1200)` — `(width, height, rgba)`; formats other than PNG are made no larger than `most` on their long side.
`likeness.outline_of_picture(width, height, rgba, tolerance=26)` — what stands before a plain background.
`likeness.outline_of_points(points, width, height)` — the inside of a polygon.
`likeness.outline_of_build(build, view='south', above=None, area=None)` — the shadow of the build.

## Building after screenshots or photos (`from mcbuild import photos`)

The method is in [photos.md](photos.md). Places are corners of blocks (numbers, sizes, sums: `"d/2"`, `"eaves + 4"`), marks are shares of the photo from its top left corner.

`photos.ruler(path, out, box=None, width=1000)` — the photo, or a part of it, under a ruled grid to read marks on.
`photos.frame(path, out, box=None)` — the image of a video without the black bars of the player.
`photos.picture(build, camera, out, width=640, pack=None, sky=(200, 215, 230))` — the build in perspective; `camera.Camera(yaw, pitch, roll, zoom, at, tall)`.
`photos.lens(path, corners, across, down, out=None, only=(), sure=None, side='south', pack=None)` — the magnifier: which block a few blocks of one material are; `.best`, `.names(3)`, `.sure`, `.question()`, and a sheet to look at.
`photos.match(rgb, n=5, kinds=(), pack=None)` — the building blocks nearest to a colour; `kinds=("planks", "log")`.
`photos.mural(path, width, kinds=('concrete', 'wool', 'terracotta'), flat=False, pack=None)` — a drawing or a logo in blocks.
`photos.Shoot(corners, sizes, fixed, game=None)` — several photos of one building; `game=70`: screenshots of Minecraft with this field of view, `game=True`: not known, `game="video"`: one for all the images if the marks allow it, else one for each.
`photos.trims(wood, other, side='south')` — the usual ways to dress a band of wall, as options for `Shoot.trial`.
`photos.game_zoom(fov, tall)` — the zoom of a `Camera` like the game's. The methods of `Shoot`:

- `add(name, path, marks, hide=(), tall=None, hud=False)`: a photo and its marks; `hide`: outlines of what stands in front; `hud=True`: the hand and the bar of the game are in it.
- `stand(name, path, xyz, yaw, pitch, hud=False)`: a screenshot whose place is known, with the numbers of F3; no mark needed.
- `blocks(side, at, across, heights, build=None, only=(), pack=None)`: screenshots only, the wall with each block named by its texture: `print()` it, `.at(across, y)`, `.guesses(across, y)`, `.doubts()`,
  `.put(build, doubtful=False)` places them and returns the cells left out.
- `solve(keep=False)`: the cameras and the sizes; `report()`: in words; `misses()`, `worst()`: the marks and their errors; `check(name, out)`: the plan over the photo.
- `save(path)`, `load(path)`: the solved cameras, for the next script; `load` is False when a mark has changed.
- `snap(**sizes)`: whole blocks; `place(corner)`: where a corner is; `spot(marks, **plane)`: where something seen on two photos is, or on one with `z=9`.
- `wall(side, at, across, heights, out, scale=24, ruler=True, build=None)`, `slope(start, along, up, out)`: a wall or a roof put straight.
- `cells(side, at, across, heights, build=None, apart=9)`: the same in letters: `print()` it, `.at(across, y)`, `.blocks(letter, n, kinds)`.
- `lens(side, at, cells, out=None, build=None, only=(), sure=None, pack=None)`: the magnifier on blocks of a wall, `cells=[(across, y), ...]`.
- `line_up(build, width=1280, pack=None)`: corrects the cameras with the build so far; `{photo: pixels moved}`, None where they do not agree.
- `materials(build, cells=None, only=(), trust=0.12, pack=None)`: the material of every block, stairs and slabs too; `print`, `.at(cell)`, `.guesses(cell)`, `.sure(cell)`, `.doubts()`, `.put(build)`.
- `trial(name, cells, options, build=None, out=None, width=260, pack=None)`: several blocks drawn in the same place of a photo, `[(difference, option), ...]`; `out`: the picture to choose from.
- `colour(name, spot)`, `white(name, spot, white=225)`: a colour, and the light of the hour taken out.
- `compare(build, out=None, width=480, pack=None, apart=24)`: `score`, `notes`, `image`.
- `seen(build)`, `only_seen(build, held=True)`, `gaps(build, area=None)`: what the photos show of it, the build with nothing else (but what its blocks hang on or stand on), and the share of each side in %.

## Live editor (`from mcbuild import live`)

`live.connect()` — the running session (`mcbuild live open <file>` starts one). `.build`: the `Build` as it is now, to change with the toolkit; `.selection`: the cells the user selected; `.push(label)`: show your changes in the page, returns `{"seq", "count", "kept"}`; `.refresh()`: read the build again; `.select(cells)`: point at cells in the page; `.save(path=None)`; `.film(shape="wide", seconds=10, text="", turn=True, sky="auto")`: a video of the build that rises block by block, returns its path (the page must be open); `.report(mark=True)`: selection and user changes as a dict.
`live.open_file(path, copy_to=None, port=None)` — open a schematic, starting the server when needed.

Command line: `mcbuild live open FILE [--copy-to FOLDER]`, `status [--all] [--keep] [--json]`, `film [--shape wide|square|tall] [--seconds N] [--text T] [--still] [--sky auto|day|nether]`, `save [OUT]`, `undo`, `stop`.

## Bug reports (`from mcbuild import report`)

`report.report(title, what, steps='', expected='')` — a report on a bug of the skill itself, saved in `reports/` of the shared folder: `{"text", "form", "url", "path"}`; `form` opens a form filled in with it (no account needed), `url` a GitHub issue. Sends nothing; home folders and e-mail addresses are taken out.

`report.form_link(text)` — the form link alone.

`report.link(title, body)` — the GitHub link, cut to a length browsers accept.

`report.skill_version()` — the version of the skill.

## Shared recipes (`from mcbuild import recipes`)

`recipes.share(script, name, notes, author=None)` — a recipe from a script that defines `build()`, for the user to send: `{"text", "path", "picture", "url"}`, in `shared/<name>/` of the shared folder. `notes`: markdown, one paragraph then `## Steps`, `## Variations`, `## Common mistakes`. Takes out `sys.path`, `finish` and the `__main__` block, home folders and e-mail addresses; `author` only if the user wants credit. Sends nothing.

`recipes.review(path, timeout=180)` — for the maintainer: `{"problems", "blocks", "picture", "advice"}`; reads the code, builds it only if it looks safe, lints it, draws it next to the file.

`recipes.check(code)` — what makes code unfit for a recipe, without running it (files, network, other programs, `finish`): `[]` when fine. A first filter, not a sandbox.

`recipes.run(code, timeout=180)` — builds it in a separate Python, stopped after `timeout`; returns the Build.

`recipes.code_of(markdown)` — the Python block of a recipe that defines `build()`.

## Rendering and files

`render.render(build, path, view='sw', scale=8, pack=None, cut=None, background=(0, 0, 0, 0), chain=None)` — one PNG. Views: `sw, se, ne, nw` (3/4), `south, east, north, west`, `top`.
`render.floors(build, path, levels, area=None, pack=None, cell=0)` — look inside: one picture per storey with its ceiling off; `cell`: width of one picture in pixels (900 to check furniture; never more than 16 pixels a block, so a small room stays small: for those use `render.render(render.crop(...), scale=30)`); `levels`: the y of each floor, the block people stand on (not the air above it); `area=(x0, z0, x1, z1)`: the building without its garden. **Use it to check every furnished build.**
`render.crop(build, area)` — that part alone, to render a close-up (`finish(..., area=...)` adds one).
`render.render_set(build, out_dir, views=('sw', 'ne'), scale=8, pack=None, cut=None)`
`render.sheet(builds, path, columns=4, cell=420, view='sw', pack=None, cut=None, background=(232, 236, 240, 255), tight=False)` — several builds side by side in one picture; `tight`: no empty bands around flat ones.
`formats.save(build, path, version=None, finalize=True)` — format from the extension.
`formats.load(path)` — read `.schem` (v2/v3), `.litematic` or `.nbt` to edit an existing build. **It starts at (0, 0, 0)**, not at the coordinates of the script that made it: `crop` and `area` count from there.
`formats.save_all(build, base_path, version=None)`

`versions.needs(build, version=None)` — `(minimum version or None, [the blocks that ask for it])`; `version`: the release the file is written for.
`versions.block_version(name)` — the version that brought a block, `None` if 1.20.1 had it.
`settings.get(key, default=None)` — what is remembered about the user: `pack`, `formats`, `version` or `game_folder` (also `mcbuild setup`).
`settings.update(**values)` — remember values; `None` forgets one.
`settings.find_game()` — Minecraft on this computer: `{"jars": [{"version", "path"}], "schematics": [folders]}`.
`settings.deliver(source, folder, known=())` — copy a schematic into a folder, replacing only our own earlier copy.
`render.textures.set_default_pack(path)` — remember the user's textures for every later render, lint and `paint` call (also `mcbuild pack <path>`); `None` goes back to the bundled pack.
`render.textures.default_pack()` — the current choice, or `None`. The `GABLECRAFT_PACK` variable overrides it.

`pack=` takes a resource pack for one call: a folder, a `.zip` or a Minecraft client `.jar`; `"bundled"` forces the free pack.
