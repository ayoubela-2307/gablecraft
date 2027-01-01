# Changelog

## 0.33.0 (2027-01-01)

- **A whole world to open in the game** (Minecraft 26.4 or newer): `world.save` writes a build as a world of its own, with rock below, the sea, fields or
  nothing around, biomes, a start point, and a Nether if you like. No Litematica needed.
- `world.travel`: signs that take who clicks them to another place. A sign that would lead into a wall or over a drop is refused.
- One line for a schematic you already have: `mcbuild world castle.litematic --name "My castle"`.
- A world that was opened, or that is not ours, is never replaced; a game too old for these files does not receive one.

## 0.32.0 (2026-12-31)

- `machines.secret_stairs(wall="tuff_bricks")`: the stairwell and the steps are dressed in the block of the room below, no more bare rock. Only what one sees changes.
- The guide says how to put a secret room under a house that is already there, without cutting its cellar in two or touching the rest of the land.

## 0.31.1 (2026-12-30)

- **Films have the sky of the Nether** when the build stands on netherrack, nylium or soul sand: dark red, with the glow of lava behind the towers. A box in the window, or `--sky`, changes it.
- Films: fewer stray dots left in the sky by the compression.
- Gablecraft and Circuit Lab now live at [github.com/gablecraft](https://github.com/gablecraft). The old links lead there.

## 0.31.0 (2026-12-30)

- **A film of the build**, from the 3D editor: a button, and a video comes out where the build rises block by block while the camera goes round. Wide, square or tall for phones, 5 to 30 seconds, with a few words on it
  if you like. The land, the cliffs and the lakes are there from the start. It is an MP4, made on your computer by the browser and kept in `films/`. Claude makes one with `mcbuild live film`.
- In the 3D editor, iron bars and other thin blocks no longer vanish when seen from afar.

## 0.30.0 (2026-12-29)

Two Claudes who only had the skills built a tavern with a hidden door 3x3 and a wizard tower with stairs that come out of the wall. Both worked in the real game. This is what they stumbled on.

- **The stair tower of the recipe `wings` ends on its last step.** The floor of the upper door covered it, and one had to jump.
- **`circuits.watch(machine)`:** the secret door, the secret stairs and the hidden stairs that come with Gablecraft take part in the trial of the finished build.
- **`circuits.hidden_door(..., draft=True)`** draws the door at once, without the lab, to work on the place.
- The trial says what it left out, and a build that passed is recognised when its script runs again. A disk that is nearly full is said in plain words.
- `unreachable` knows that a secret way opens: the rooms behind it are no longer reported.
- `mcbuild doc interiors.ROOMS` shows the value of a list or a table; the guide says how deep a cellar must be, and which stairs to choose.

## 0.29.0 (2026-12-29)

- **Works with [Circuit Lab](https://github.com/gablecraft/circuit-lab)**, the skill that tries redstone in the real game: `circuits.load` and `circuits.place` set its mechanisms in a build by one of their ports, with their contents and their
  author, and `circuits.trial(b)` plays their trial again inside the finished build, walls, lamps and furniture included. It says where something disturbs them. Without Circuit Lab nothing changes.
- **A hidden door three wide and three high**, `circuits.hidden_door`: each leaf wears the block of the wall it stands behind, a button on each side, set shut. It takes the door of SacredRedstone from the library of Circuit Lab.
- `finish` names the authors to credit, and says which mechanism was not tried in the build as it stands.

## 0.28.0 (2026-12-29)

- **Roofs get their real materials:** `Shoot.materials(build)` names every block that the images show, stairs and slabs too, each by its own pattern, and `put` gives them to the build without touching a shape. On images of a real video,
  the stairs of a house with one right name in three came out with nine in ten; on the roofs of two houses it had never seen, nine in ten and three in four.
- **The build corrects the cameras:** `Shoot.line_up(build)` looks for small pieces of the first version on each image. Marks read by eye left the camera 3 to 15 pixels off, it is now under 2, and it says so when the image and the build do not agree.
- `lens` reads floors from any side: nobody knows where north lies on a picture.

## 0.27.0 (2026-12-29)

Three Claudes who only had the skill rebuilt the same house from three images of a video, and the result was compared with the real one. This is what they stumbled on.

- **The picture tools look for the game's own textures.** `lens`, `blocks`, `trial` and `compare` read the client `.jar` of the launcher by themselves; `lens` and `blocks` say so when they only have the free ones, with which they answered "glowstone" for planks.
- **One field of view for a whole video:** `game="video"` first tries the same one for all images. Marks on a single wall could put the camera ten blocks too high with "0.1% off"; `report` now names such images too.
- **Large screenshots are read in a second instead of thirty** when Pillow is installed, in eight without it, and JPEG images keep all their pixels, up to 4096 across. `photos.ruler` is five times faster.
- **`only_seen` keeps what holds things up:** the floor under a carpet or a door, the wall behind a ladder.
- `Shoot.save` and `Shoot.load` keep the solved cameras from one script to the next.
- `mcbuild doc photos.Shoot` lists what it can do, `doc photos.Shoot.wall` explains one.

## 0.26.0 (2026-12-29)

- **A magnifier for materials:** `photos.lens` (or `Shoot.lens`) says which block a wall of a picture is made of. It lays a few blocks over each other, makes every texture as soft and grey as the picture,
  and compares the patterns; it draws a sheet to judge by eye, and says when to ask the user. On clean places of a real video it named nine materials out of ten, where reading cell by cell named three.

## 0.25.0 (2026-12-27)

- **Screenshots of Minecraft into a build:** `Shoot(game=70)` knows the lens of the game, up to Quake Pro, `stand` takes the numbers of F3, `blocks` names every block of a wall by its texture, by day,
  by night or by the light of a torch, says which ones it doubts, and `put` places them. A small wall is read in the light of the large one beside it.
  `trial` draws several blocks in the same place, from the same camera, to tell a sign from a stair.
  Tried on a house of a video, then compared with the real one: the walls were in the right place to the block, and what was wrong with the blocks went into the guide.
  Images of a video work too: `game="video"` finds the view of each one, `photos.frame` cuts the black bars.
- **Building after photos** (`photos`, `references/photos.md`): mark a few corners on several photos of the same building, and the tool finds where each was taken from and the sizes
  nobody told it. It draws every wall straight, one square per block, reads its colours, compares the build with each photo from the same place, and says where they differ.
- **Two versions:** `only_seen` keeps the blocks the photos show and nothing invented, `gaps` says what they do not show; the rest is filled in on request.
- **`photos.mural`:** a drawing or a logo in blocks, on a wall or on the ground.
- `photos.picture`: the build in perspective, from any place.
- **Halls too big to mark block by block:** the guide says how to measure their rhythm from a few images of a video, and how to name each material by its pattern rather than its colour.
- Photos taken with the phone upright are no longer read lying down.

## 0.24.0 (2026-12-26)

Three Claudes who only had the skill built a house, a survival base and a watchtower from one sentence each. This is what they stumbled on.

- **Survival base recipe:** a starter house in cheap blocks, with a labelled storage wing, furnaces, a loft and a field.
- **New tools:** `props.farm`, a field that is watered, fenced, lit and reached by a gate; `interiors.chest_wall`, double chests with their labels; `plans.loft`, the floor and the
  knee walls of a storey under the roof; `roofs.lean_to`, a roof with one slope for sheds and porches.
- **`plans.roof`:** the eaves of a wing no longer run across the gable of another, no end of a verge is left in them, and there is no slit in the valleys nor hole in the inner corner.
- **Clearer messages:** `finish` names the blocks that ask for a recent version, and says which older one would do; a window in front of a wall names the block behind it; a dormer that
  does not fit is named by the place it was given; `doc` goes on after a wrong name, and says where the right one is.
- The critique compares the roof with the panels of a timber-framed wall, not with its posts. Pictures of floors have no empty bands. The chimney of an annex stops above its own roof,
  not above the tower beside it.

## 0.23.0 (2026-12-25)

- **Elven style**, with its palette, proportions and pitfalls, and a new example, `elven_city.py`: six giant trees with golden leaves, a market, a great hall, a home, four small
  houses, a library, a hanging garden and a lookout, all reached on foot without a jump. Tried in the real game.
- **Giant trees to live in** (`grove`): `trunk` and `giant`; `Walks`, which plans decks, winding ramps and hanging bridges together, opens the decks where a ramp comes up and puts
  a railing at every edge; `bower`, a round house under a swept roof, on a deck or round a trunk. The leaves grow round what is built.
- **Tree house recipe:** a round house in a giant tree, its ramp, and a bridge to a lookout in a second tree.

## 0.22.0 (2026-12-25)

- **Sound and light** (`signals`): lights that flash for ever in rows of cabinets, an alarm for red lamps, a machine that makes an unbearable noise, and the lines that link them.
  Lines get their repeaters by themselves, and a line where no power arrives is refused. Tried in the real game.
- **Signs with words:** `props.sign`. The words of signs are now kept when a schematic is opened, turned, copied and saved, in the three formats.
- **Server room recipe**, a section on data centres in the modern style, and a new example, `data_centre.py`: two halls of servers, a core of light, a control room with the
  lever nobody should pull, cooling towers that smoke, solar panels, generators, a car park.
- The critique of a big build is much faster with the textures of the game: they were opened again for every kind of block.
- `physics.troubles` finds standing signs and banners with nothing under them.

## 0.21.0 (2026-12-24)

- **Gothic style**, with its palette, proportions and pitfalls, and a new example, `gothic_cathedral.py`: a cathedral with two towers, a crypt, a choir with five chapels,
  an organ, bells one climbs to, the oak frame under the roof, a cloister, a graveyard and a square.
- **Gothic stonework** (`gothic`): `arch`, `window` (coloured glass, mullions, tracery), `rose`, `portal`, `arcade`, `gable`, `rib_vault`, `apse_vault`, `apse_openings`, `round_roof`,
  `buttress`, `flying_buttress`, `pinnacle` and `spire`.
- **Chapel recipe:** a small vaulted church for a village, a graveyard or a castle.
- `elements.spiral_stairs`: with some heights, a landing hung two blocks above the steps that lead to it, and nobody could climb past it. The next flight now starts further on.
- `light.dark` and `light.brighten` see the floor of very long rooms (a nave, a tunnel): they were taken for outdoors.
- `lint` finds doorways half hidden by a pillar, a partition or a cupboard (`door_hidden`): it happened where rooms were cut into a hall whose pillars already stood.
- `lint`: a flying buttress is no longer taken for a bad flight of stairs, nor a rib before a corner of a window for a wall nobody cut (`bad_steps`, `blind_window`).
- Walls (`stone_brick_wall`...) get the exact shape the game gives them: posts under lanterns, fences, chests or signs, tall sides under stairs, slabs, leaves and carpets, no post
  at a plain crossing. Checked against the game with 37 blocks and 16 patterns.

## 0.20.0 (2026-12-24)

- **Villages** (`mcbuild.village` and the [village](references/recipes/village.md) recipe): `house` and `relatives` make furnished houses that look related without being
  twins; `settle` turns one to its street, levels its plot on a slope and refuses to run into a neighbour; `street` and `square` are paved, follow the ground and are walked
  without a jump; `doorstep` joins each door to its street; `stall` sets up the market.
- `light.dark` and `light.brighten` now see dark corners under sloping roofs (the cap of a mill, a low attic): monsters could appear there.
- `physics.mend`: sand and gravel at the bottom of a lake with nothing below become stone where they would have fallen and let the water out.

## 0.19.0 (2026-12-24)

- **A floor that opens on stairs** (`machines.secret_stairs`): pull a lever, six blocks of the floor slide aside and stairs two wide come out of both walls
  below; pull again and there is only a floor. 5 to 12 blocks deep, on every side, one lever above and one below.
- `machines.hidden_stairs`: its levers are held by plain blocks and its observers no longer show. It is now for floors above that are already open.
- **No furnace burns with nothing in it:** `physics.mend` and `light.brighten` put out empty furnaces, blast furnaces and smokers, and `lint` reports them
  (`lit_empty`).

## 0.18.0 (2026-12-23)

- **Stairs that come out of a wall** (`machines.hidden_stairs`): pull a lever and 2 to 12 steps come out, pull again and the wall is smooth. One lever below, one
  on the floor above; tested in the real game on every side, both ways up, with pulls far too fast. For cellars, laboratories, vaults and attics.

## 0.17.0 (2026-12-23)

- **Steampunk style**, with its palette, shapes and pitfalls, and a new example, `airship_works.py`: a brick and copper workshop by a canal, with a steam
  engine, a clock tower, a railway, and an airship moored to it that can be visited.
- **Steam and copper** (`steam`): `gear` (cog wheels that mesh, on a wall, in a floor or round a window), `clock`, `pipe`, `smokestack` and `airship`.
- `roofs.barrel`: a round vault with ribs and a skylight, for stations, markets, workshops and greenhouses.
- Copper bars join their neighbours and are drawn as bars, as iron bars are.
- Panes, bars, fences and walls join the tall side of a stair and every other closed face, as in the game; walls also join panes and bars.
- `physics.mend` turns grass, mycelium and nylium shut in under a block or under water into dirt or netherrack, as the game does: fewer blocks that
  only a silk touch tool gives in the list of a survival build.
- A post standing on one end of a wall no longer makes the arms of that wall tall.

## 0.16.1 (2026-12-23)

- In the 3D editor and the renders with the game's own textures, redstone dust is red again (it was green), dead leaves are brown, melon and
  pumpkin stems turn yellow as they grow, and pale oak leaves, powder snow and the blade of the stonecutter are no longer green.

## 0.16.0 (2026-12-23)

- **Redstone inside a build** (`machines`, guide `references/machines.md`): `secret_door` hides a door two wide and two high in a wall or a cliff,
  opened and closed by a button on each side; `fit` sets a circuit from a file in a wall with the blocks of that wall; `dust` lays redstone with
  its real connections; `keep`, called last, puts back what lamps, plants or paint changed in a machine, and the lint says when one is damaged.
- Pistons, observers, droppers, dispensers, repeaters, comparators, redstone dust and lit copper bulbs are drawn with their own shapes and textures in the renders.
- The three formats keep what a lit comparator gives: a machine saved while it is on stays on once pasted.
- `light.brighten` hangs its lamps beside a machine, never in it, and `light.dark` no longer counts dust, buttons or rails, where the game puts no monster.
- A path or a field under a slab, a step, a fence, a chest or a campfire is saved as dirt, as the game would make it.

## 0.15.0 (2026-12-23)

- **Nether style**, with its palette, shapes and pitfalls, and a new example, `nether_fortress.py`: a black fortress with red roofs on a
  crag in a lake of lava, with a skull for a gate, a throne hall, a broken bridge and two Nether forests.
- **The land tools work in the Nether**: on netherrack, nylium, basalt or blackstone, lakes, waterfalls, rivers and torrents are of lava, the
  new rock is that of the Nether, and no snow, moss or gravel appears. `land.sea(..., fluid="lava")` starts a scene from a sea of lava.
- Huge crimson and warped fungi (`trees.tree`, `nature.woods`), with their roots, small fungi and hanging vines.
- `nature.basalt`: pillars side by side, for the edge of the lava or a volcanic coast.
- `physics` knows what Nether plants need: fungi, roots, sprouts, vines and nether wart, and that a lit portal goes out unless its whole frame is of obsidian.
- `light.brighten` hangs no lamps under the caps of huge fungi, and plants grow below them; a roof of the same block is still a roof.
- `nature.cascade` stops at the lake it meets instead of running under it.
- Nether wart and fire are drawn with their own textures.

## 0.14.0 (2026-12-23)

- New example, `waterfall_manor.py`: a manor below a waterfall, on land made with the terraforming tools (mountain, waterfall, river, lake), with a
  water mill, a stone bridge, a garden and a jetty. Every room and path was walked through in the real game.
- `props.water_wheel`: the wheel of a water mill, with its rims, spokes, boards and axle.
- `nature.river` joins the lake or the pool where it starts or ends, at the same level (with the ground of `land.read`).
- The pebbles of `nature.boulders` and of river banks stay off the paths, where they would drop.

## 0.13.0 (2026-12-23)

- **Waterfalls**: `land.waterfall` makes a curved cliff with level beds of rock, a stream that drops from it straight into a pool, and a gentle
  side to walk up (`path=True` lays a trail there). It works on flat land, on a hillside or against a mountain, and leaves buildings,
  cellars and rivers alone.
- `physics.troubles` no longer reports a waterfall that stays in place.
- Terraforming a copy from a server that hides its ores no longer makes cliffs of raw gold or ancient debris: the rock is the real one.
- The small stones beside a trail are no longer taken for a building: they follow the land.

## 0.12.3 (2026-12-23)

- Checked in the real game: nothing that needs flat ground holds on a dirt path or a field (torches, lanterns, buttons, levers,
  pressure plates, rails, redstone, doors, leaf litter). `finish`, `save` and `physics.mend` now put dirt under them, and `physics.troubles` tells.
- `physics.troubles` and `physics.mend` also know that a button or a lever drops from a fence, and an azalea from anything but earth,
  moss or clay.
- A trail that crosses an earlier one no longer leaves its pebbles on the path, where they dropped.
- The cart of flowers (`props.cart(..., load="flowers")`) carries azaleas in pots; without them they dropped.

## 0.12.2 (2026-12-22)

- A tree, a stump, a fallen trunk or a rock that takes the place of one half of a tall plant (tall grass, a large fern, a rose
  bush) now takes the other half away too. Before, `nature.woods` on a meadow could leave the top of the grass in the air, and it
  dropped in the game.

## 0.12.1 (2026-12-22)

- An arch out at sea is as green as the coast nearby; it was covered with sand.
- A cave opens at its way in and nowhere else: its tunnel could cut a trench through a small valley above it.
- Every side chamber of a cave can be reached on foot: a tunnel that met the way in at another height was closed by rubble.

## 0.12.0 (2026-12-22)

- **Canyons** (`land.canyon`): a gorge that winds, with walls in steps, level beds of rock (terracotta in red sand), a floor
  to walk on from end to end, and a stream if you want one.
- **Caves** (`land.cave`): a way in from a slope, or a ramp on flat land, a hall and side chambers, with dripstone, or moss
  and glow berries. Every floor can be reached on foot, no corner is dark enough for monsters, and the land above does not move.
- **Arches** (`land.arch`): natural arches of rock, on land or in the sea, green on top.

## 0.11.0 (2026-12-22)

- **Mountains** (`land.mountain`): ridges, spurs and valleys shaped by simulated rain, with rock faces, gravel in the
  gullies and snow on the high ones. A long area makes a range. Rivers and houses inside stay at the bottom of the valleys.
- **Islands** (`land.island`, `land.sea`): beaches, rocky capes, shallow water around, in a sea the user has or in an empty
  one made for it.

## 0.10.0 (2026-12-22)

- **Terraforming** (`land`, with a guide): change land that is already there. Hills, hollows, lakes, bays, cliffs, level
  places and gentler slopes, in an area given by hand or selected in the 3D editor. The change joins the land around it;
  buildings, cellars and rivers stay as they are, trees and flowers follow the ground, and water does not spill.
- `physics.mend` removes a whole curtain of vines when its wall is gone, not only the first one.

## 0.9.1 (2026-12-22)

- **Fix: a save in the 3D editor could replace the user's original.** When the file was opened from the game's own schematics folder,
  the copy made for the game took its place. It now takes another name, and the original stays as it was.
- **Chests look like chests:** in the 3D editor and on the pictures they were cubes of planks. They now have a lid, a latch in
  front and the textures of the user's game (single, double, trapped, ender and copper chests); the two halves of a double chest join.
- **So does every other block the game draws on its own:** shulker boxes, banners, heads and skulls (dragon and piglin too), decorated
  pots, conduits, copper golem statues in their four poses, bells, the book of enchanting tables and lecterns, End portals, and the beds and
  signs of versions before 26.2. They have their real shape, their direction and the textures of the user's game, in the 3D editor and on the
  pictures. What only the world knows stays out: banner patterns, player skins, pottery sherds, the text of signs.
- Heavy cores have their texture; bubble columns look like water; pictures no longer cut a banner that stands on the highest block.

## 0.9.0 (2026-12-21)

- **Three new recipes:** a river (one water level, banks, footbridge, ford, landing stage with a boat), a harbour (quay, jetty on
  piles, breakwater, boats) and a town street (road, pavements, crossing, terraced houses with shops, rooms and stairs inside).
- **Round shapes:** `shapes.rounded_box` (boxes with rounded corners), `shapes.around` (windows or doors spread all round a round
  wall, each facing out), `interiors.furnish_round` (furniture in a round room, along the curved wall).
- **Water and boats:** `nature.river` carves a river that keeps one level and never spills; `props.boat` puts a rowing boat or a
  sailing boat afloat, its bow where you want.
- **Fix:** `props.crates` no longer puts a lantern on a chest, where it would drop.

## 0.8.5 (2026-12-15)

- **Shared recipes:** when a user liked a build that no recipe covered, Claude offers to share it. `mcbuild share` turns the script into
  a recipe (steps, code, variations, mistakes, a picture) without names, folders or e-mail addresses, builds it to be sure, and gives a
  GitHub link where the user drops the files and accepts the licence. Recipes that pass review join `references/recipes/community/`;
  `mcbuild new community/<name>` starts from one.
- **No code that could harm:** `mcbuild check-recipe` (for the maintainer) and `recipes.check` refuse code that reaches files, the
  network or other programs, and build recipes in a separate Python with a time limit; `new` refuses such a recipe. Claude must read
  any Python it did not write and check it before running it.

## 0.8.4 (2026-12-15)

- **Bug reports:** when Claude meets a bug of the skill itself, it offers a report. `mcbuild report` (or `report.report`) writes it
  without names, home folders or e-mail addresses, saves it in `reports/` of the shared folder, and gives two links filled in with it:
  [a form](https://tally.so/r/aOBRx2) that needs no account, and a GitHub issue. Nothing is sent until the user reads it and presses Submit.

## 0.8.3 (2026-12-15)

- **Played in the game:** the gallery was walked through in Minecraft, and what a player found is now fixed for every build:
  - A pane beside a door leaves a gap (the pane stands in the middle of its block, the door on the edge). A window that touches a door is now
    all in glass blocks: `elements.door` does it, `elements.flush_doors` for windows added later, lint `door_gap` finds the rest.
  - Outdoor stairs could not be climbed: their landings were one block too high, and steps that followed a curve turned at every block.
    `elements.flight` and `lay_flight` make straight flights with flat landings; lint `bad_steps` (a bug) and `zigzag_steps` (advice).
  - Waterfalls: `nature.cascade`, a stream that falls from ledge to ledge in its gully, between rock banks, instead of a sheet of water out of a wall.
  - A turf roof in full blocks looked like a terrain bug: the Viking byre has a wooden roof, and the Nordic style says why.
  - Taverns and storerooms got a barrel the game could not read (`facing={in}`); the lint now finds any broken block state.
- **Always a `.litematic`:** the skill hands over the Litematica file with every build and edit; other formats only in addition.
- Gallery: the wizard's cliff, the alpine chalet, the longhouse and the modern house are rebuilt, with new pictures.

## 0.8.2 (2026-12-13)

- **License:** Apache 2.0 with the Commons Clause instead of MIT: whoever shares the code or a version of it keeps the credit (`NOTICE`), and nobody may sell it. What you build with the skill is yours.

## 0.8.1 (2026-12-13)

- **The whole gallery is new:** the same seventeen requests, each given to a Claude that had never seen the project, with only the skill and without the example of its own request.
- What they stumbled on:
  - lint `blind_window`: glass in front of a wall nobody cut; `unreachable` now starts from the edge of the plot, so a gate or a bridge that leads nowhere is found; a deck on the ground is no longer called a flat roof.
  - `interiors.furnish(..., "bathroom")`; `plans.storey(..., step={"south": 5})` for the posts of one side.
  - `study` leaves garden trees out; nothing grows at the foot of steps any more; big builds get bigger pictures.
  - `info` and the 3D editor forgot that a file written for a recent game uses recent names (`iron_chain`) when they gave its minimum version.
  - About a hundred small blocks (flowers, copper lanterns, sugar cane, leaf litter...) were taken for full ones and stopped the light; the list now follows the game's own models.
  - Roofs: no daylight under a `low`, `swept` or `gambrel` roof, nor where one wing's eaves pass in front of another's gable.
  - `light.brighten` leaves no dark corner where a lamp does not fit: glow lichen on the floor.
  - Plants and overgrowth stay out of caves, rooms and water; a bench on a slope has legs; the cut side of the ground is no flat wall.
  - A plain list of blocks works wherever a palette does; lily pads, leaf litter and potted bamboo are drawn properly.
  - Styles and recipes: plain plaster between timbers, pagodas, longhouses, desert terraces, chalets, Japanese houses, total height of a tower, what `span` counts.
  - `from mcbuild import lint` then `lint.lint(b)` or `lint.BUGS` works.

## 0.8.0 (2026-12-13)

**Blockwright is now Gablecraft**: some thirty projects shared the old name. The old variables (`BLOCKWRIGHT_*`) and folder (`~/Blockwright`) still work.

- **Light against monsters:** `light.brighten(b)` lights every dark indoor corner with the game's light rules; lint `dark`; `mcbuild light` for a file you have.
- **What the game breaks:** `would_drop`, `would_flow`, `would_melt`, and `physics.mend(b)` to repair it: hanging lanterns, falling sand, flowers on stone, water that spreads...
- **Only the blocks you have:** `stock` counts what a build costs and makes it again with your own list, walls first; `mcbuild materials`.
- **After a picture:** `likeness.compare` measures how close the outline is to a photo or a drawing, and says where it differs; `mcbuild compare`.
- **Notes on places** in the 3D editor: "to change" with your words, "I like it"; Claude does them and answers on each.
- `study.contrast`: the roof must stand out from the walls.
- The lint tells bugs (`fix`) from advice (`consider`). New guide `references/survival.md`.
- Fixed in the examples and recipes: a castle without light or furniture, dry pits under the bridge, lanterns and signs that held on nothing.

## 0.7.0 (2026-12-13)

Five Claudes who only had the skill built a tavern (twice), a farm, a wizard's tower and a Paris street corner. What they stumbled on is fixed; what they did best is now in the skill.

- **Free plans:** `plans` builds L, T and U houses with jetties and roofs that meet in valleys; new recipe "house with wings" for inns and manors.
- **Worked examples** in the package: a windmill farm, a wizard's tower on a cliff, a Parisian corner building, a coaching inn.
- **New checks:** doors nobody can walk to (`unreachable`), lanterns and paths the game would drop (`would_drop`).
- `render.floors` looks into each storey; `finish(area=...)` adds a close-up; `cut="y=12"` uses the coordinates of the build.
- `mcbuild doc` prints the help of a function, `mcbuild new` starts a script from a recipe.
- Spiral stairs arrive in front of a door and have landings; taverns get a real bar; `"gambrel"` barn roofs.
- **Calmer walls:** mixes come in patches, and the pale palettes no longer use diorite, far too busy in the official textures. `nature.path` is a worn trail.
- Fixed: dormers over explicit air; lanterns, chains and torches invisible in renders; vines inside closed buildings; the minimum version of renamed blocks (`iron_chain`: 1.21.9); `BLOCKWRIGHT_GAME=none` still copied into the game; `live wait` took a sleeping computer for a closed session.

## 0.6.0 (2026-12-12)

Talk to Claude without leaving the 3D page.

- **Chat beside the build:** a panel shows the conversation of the Claude Code session, and what you write there reaches Claude at once (`live wait`), with the blocks selected at that moment. Hide it with its button; T writes, Escape goes back to the build.
- **Claude selects for you:** `s.select(cells, "why")` lights up blocks with a reason, and Claude is told what you add or remove.
- **Adjust any selection:** arrows on its six sides, "Only" and "−" for each kind of block, previous selection (P).
- The page loads its new version by itself after an update of the skill.

## 0.5.0 (2026-12-12)

Nature and small details, learnt from about 190 hand-made trees, Mojang's features and builders' tutorials.

- **Trees grow:** uneven roots, trunks that lean and taper, boughs that fork, small tufts with sky between them, bark on every side. Sixteen kinds (new: pine, willow, palm, cypress, azalea, poplar, dead), four sizes or any height up to 60 and more, other leaves with `leaves=`. They never grow into a build.
- `nature.woods`: mixed ages, groves, clearings, and the right floor (podzol, leaf litter, petals, fallen trunks).
- `nature.trail`, `boulders`, `fallen_log`, `stump`, `overgrow`; ponds with reeds, lily pads and natural banks; two-tone bushes; rocks with broken faces.
- `props`: wells, lamp posts, benches, carts, woodpiles, crates, garden and flower beds, fences that follow the ground, campfires, scarecrows.
- **Chimneys come out of the roof** instead of climbing the wall from the ground: `elements.chimney(b, x, z)` finds the roof and the ridge by itself; house recipe and examples corrected.
- Guide `references/nature.md`, giant tree recipe rewritten, new gallery build: a cottage in the woods.

## 0.4.1 (2026-12-12)

- Every release from 1.20.1 to 26.4 is accepted as a version (1.21, 1.21.7, 1.21.9, 26.1.1... were refused).
- Heads, copper chests and golem statues, wall and hanging signs, candle cakes, wall corals and cocoa are drawn with their shape instead of as plain cubes.
- After a crash, `live status` says how to start again, and `live open` says where the unsaved work is.

## 0.4.0 (2026-12-12)

See a build in 3D and edit it together with Claude; the skill knows the user's game.

- **Live 3D editor:** `mcbuild live open <file>` shows a build in the browser, with the user's textures and, with a client jar, Minecraft's own block models. Fly (WASD, ZQSD or arrows), hide layers, select (right click extends the current selection), place, break, replace, rotate, pick, undo, redo, save. Claude sees the selection and every change (`live status`) and pushes its own (`live.connect()`). Nothing to install, nothing leaves the computer, originals are never overwritten, unsaved work is backed up.
- **Settings remembered between conversations:** `mcbuild setup` finds the user's Minecraft (official launcher, Prism, MultiMC, Modrinth, CurseForge) and keeps their textures, formats, version and the game folder where finished schematics are copied. Only our own earlier copies are ever replaced.
- **Studying real builds:** `render.sheet` (several builds in one picture), `study.section` (a slice as text), and the guide `references/studying-builds.md`.
- **All blocks up to 26.4, with their version:** 44 new families (calcite, snow bricks, packed ice bricks, cinnabar, sulfur, wool and concrete stairs and slabs...), `nature.icicles`, a frozen style, plausible colours in the bundled pack. `versions.needs` gives the minimum version of a build and why: shown by `finish`, `info`, `live status` and the 3D page, with a warning when the user's game is older. `tools/update_blocks.py` refreshes the list.
- With an older client jar or a partial pack, missing textures and models come from the newest Minecraft found on the computer.
- New guides: `live-editor.md`, `user-setup.md`, `studying-builds.md`, `new-blocks.md`. Everything in the repository is now in English.
- Fixed: packed ice was drawn see-through; `lint` knows every block of the game whatever the pack.
- Fixed: textures in grey with one transparent level (leaves overlay, grass sides) were read as opaque.

## 0.3.0 (2026-12-12)

Techniques learnt from studying professional builds, building guides and about 400 real schematics.

- `paint.weather`: ordered light-to-dark gradients driven by the foot of walls, openings and corners, one shade at a time; `paint.order`, `paint.shade`, `paint.jumps` to choose a palette.
- `roofs.spire`: slender tower roofs with flared eaves, round or square.
- `elements.machicolation` and `machicolation_ring`: corbelled tower heads.
- `nature.crag`, `nature.rock_slopes`, `nature.undergrowth`: rocky hills, rock only where it is steep, planting in drifts.
- Principles section 12, checklist, castle and tower recipes updated; the gallery castle is rebuilt.
- One shared folder for every build (`~/Blockwright`, or `BLOCKWRIGHT_DIR`): schematics at the top, scripts in `scripts/`, renders in `previews/`; `finish(..., formats=)` saves only the wanted formats; the schematic is the deliverable, not the script.
- `study`: measure any schematic (relief, detail, glass, materials, interior), also on the command line; principles section 13 gives the ranges found in about 400 real buildings.
- `interiors.furnish` (eight kinds of room, always walkable) and `interiors.staircase`.
- `roofs.pitched` (low, classic, steep, swept; trims, shades, timbered gables), `roofs.irimoya`, `roofs.dormer`; `elements.flower_box`; stripped logs in `timber_frame` and `door`.
- Styles: alpine, nordic, desert, each with a gallery build; a Japanese house; the house recipe has stairs, furnished rooms, timbered gables and a trimmed roof.
- Fixed: structure `.nbt` files for 26.3 and later use the new palette keys (`id`, `properties`), and those files can be read.
- Fixed: plaster mixes no longer turn pink and white in the vanilla textures; large spruces end in a point; water, bamboo and furniture render properly.
- Fixed: the tips of large spruces could float.

## 0.2.0 (2026-12-10)

- `elements.timber_frame`: closed timber frames (posts over the full height, beams top and bottom, infill in the panels).
- `elements.door(..., step=, frame=)`: a stair in front of raised floors, log posts and a lintel around the door.
- lint: `log_infill` (wall panels of horizontal bark logs), `door_step`, `door_blocked`.
- Knowledge from an in-game review: logs only as frame, closed frames, the asked material everywhere, the same care on towers and gables, steps and headroom at doors, editing a user's world, checking elevations up close.
- Poplar wood family; lint knows the blocks of the user's pack or client jar; magma block renders.
- Fishing village: the net cottage's floor no longer blocks its door.

## 0.1.0 (2026-12-10)

First version.

- **Formats:** write Sponge `.schem` (v2), Litematica `.litematic` (v6) and vanilla structure
  `.nbt`; read `.schem` v2/v3, `.litematic` and `.nbt`; convert between them. Data versions from
  1.20.1 to the latest Java release (26.4).
- **Rendering:** isometric and side PNG previews, cut views, the bundled Pixel Perfection Fidelity
  textures or any user resource pack (folder, zip or client jar).
- **Toolkit:** shapes, block families, textured materials, roofs, architectural elements
  (windows, doors, beams, chimneys, battlements, spiral stairs…), nature (trees, canopies,
  rocks, terrain, paths, ponds), composition, automatic connections (stairs, fences, panes,
  doors), `lint` critique and `finish()`.
- **Knowledge:** building principles, critique checklist, API and block-state cheat sheets,
  four styles, five tested recipes, a subagent brief template.
- **Skill:** `SKILL.md` with direct and subagent modes; `tools/package_skill.py` builds the zip.
