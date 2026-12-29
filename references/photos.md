# Building after screenshots or photos

From **screenshots of Minecraft** or photos of a real building, one or, much better, several from different sides. `mcbuild.photos` finds where each was
taken from, puts the walls straight on a grid of blocks, and knows which blocks the pictures show. On a screenshot it also **names each block by its
texture**, by day or by night. **You** do the seeing: naming the corners, counting windows, telling a stair from a slab.

Screenshots of the user's own builds, or of one they may use: when it is plainly somebody else's (a server, a video, a map for sale), it is fine to
learn from it or to have it in their own world, but say once that it should not be published as theirs. In photos of real places, leave out people,
number plates and names on letter boxes. The pictures stay on this computer: never send them anywhere.

## Two versions, in this order

1. **Only what the photos show** (`only_seen`): no block invented, holes where no photo looks. Hand it over first, with what is missing in words
   ("nothing of the north side, half of the roof").
2. **The holes filled**, only when the user asks for it. Offer it in one line.

## Which photos of a real building

Ask for four, one from each corner of the building: each shows two walls, and every wall is on two photos. One from higher up (a window, a slope, a
drone) shows the roof. Two photos from opposite corners are enough for the shape. One alone works when a size is known, and leaves half of the house unseen.
Whole photos, not cropped: the tool counts on the middle of the picture being the middle of the lens.

## Screenshots of Minecraft

Ask for: **F1** before F2 (no hand, no bar), daylight, no shaders, the building filling most of the picture, one from each corner plus one from above; the
closer the better, 15 pixels per block or more. Four are enough for a house. If they can, one more of each with **F3** open, without moving: it gives the exact place.

```python
# no-run
s = photos.Shoot({...the corners...}, sizes={...}, fixed="w", game=70)      # game: the field of view of their settings; True when unknown: it is found
s.add("front", "front.png", {"sw": (.15, .81), ...}, hud=True)               # hud=True: the hand and the bar are in the picture
s.solve(); s.snap(); print(s.report())                                       # whole sizes: a mark is wrong when it is off by more than 0.5%

s = photos.Shoot(game=70)                                                    # or, with F3: no corner to mark
s.stand("front", "front.png", xyz=(10.5, 64, -3.2), yaw=172.4, pitch=8.1)    # XYZ and Facing (the two numbers in brackets) as written there

wall = s.blocks("south", 9, (0, 14), (0, 6)); print(wall)                    # the wall, block by block; small letters: look yourself
b = Build("copy"); left = wall.put(b)                                        # places them where the build is empty; left: the doubtful ones, doors, trapdoors
```

- **The field of view** is in Options (70 is Normal, 110 Quake Pro); sprinting, flying and potions change it: then `game=True`. The game never leans the picture.
- **Each plane at its own depth, or the names are nonsense.** A frame that stands out, a jetty, a wall set back by one: one call to `blocks` for each. The sign of a wrong depth is a wall of
  small letters with many different blocks. `s.wall(...)` first: the grid must fall on the edges of the blocks.
- **Start with the largest wall:** it tells the light, and the small ones read after it on the same photo are named in that light.
- Work from the nearest plane to the farthest, and give what is placed already as `build=b`: the cells it hides are left out instead of being misread.
- `wall.at(3, 2)`, `wall.guesses(3, 2)`, `wall.doubts()`. A block that comes once in a wall of forty others is worth a look. `only=("poplar", "stone")` when the user says what it is made of; `pack=` their
  textures if they are not the usual ones.
- By day, on a wall seen from near, nearly every full block is right. By night count on nine out of ten: pale smooth blocks at the dark end of a wall come out as terracotta, and a door as the
  wood it is made of. The blocks round it, and your eyes on the picture, settle it.
- It knows full blocks, glass, doors and open trapdoors. **Stairs, slabs, fences, walls, plants and lanterns are yours**: read the shape on `wall` and `check`. Once stairs and slabs are placed, `line_up` and `materials` name them (below).
  Smooth and look-alike blocks (white concrete and snow, waxed copper, the inside of a log) are told apart by colour only. The bark on two sides of a log says its axis.
- No screenshot shows what is inside a wall, nor the back of a double chest: version 1 is a shell, and that is right.

## A build in a video

Often what the user has: images of a tour or a timelapse, of a build that is not theirs (see above: for their own world, or to learn from).

- **Ask for** the best quality the player offers (1080p; at 480p, blocks seen from far or from the side get wrong names), full screen, paused where the camera hardly moves, as many angles as
  they can: the four corners, one from above, a close view of each front. The bar of the player hidden, the image never cropped: `photos.frame("shot.png", "f1.png")` cuts the black bars.
- **`Shoot(..., game="video")`:** one field of view for all the images when the marks allow it, else one for each, for players run, fly and film with zooms. Mark at least 7 corners on each, **never all on one wall**: a front alone
  fits several views from several places with "0.1% off", and only the sides come out wrong. `report()` names such images: add the foot of a side wall, a wing, the ridge. Images of one scene with 79, 92 and 99 degrees are a bad sign.
  Take four to eight good images for the shape; the others serve to look at details.
- A scrollbar or a thin border of the player: leave the image whole when it is already 16:9 (2560x1440, 1920x1080), and put `hide=` on it. Cutting one side moves the middle.
- `hide=` for captions, the face of the person filming, players and the like; `hud=True` when the hand shows.
- **Shaders, or textures that are not the game's:** the shape is as good, the names are not. A wall of small letters with many blocks says so. Then use `pack=` if the user has the same textures, or `cells`
  and your eyes, and ask what the walls are made of when it matters. A recipe, a list of materials or a caption in the video helps too.
- Count the blocks of the longest wall on a close view and make it `fixed`. The same wall counted on two images settles a doubt.
- **Panels set back between posts are the usual trap.** Put a corner of a panel on the plane of the posts and every height comes out a little wrong, with marks that still fit. Signs: heights that end in .4 or
  .6 where the blocks are whole, feet of the posts 10 pixels off while the rest is right. Mark posts with posts and panels with panels (`"-1*back"`, a size of its own), or try a few depths and keep the one with whole heights.
- **Storeys that jut out hide what is under them.** If the build seen from the camera hides a row that the image shows, the overhang starts one block higher, or is less deep.
- Inside: one image per room is enough to furnish it in the same spirit; say that it is not measured.
- **Names on a video are a first draft:** compared with the real build, the walls were in the right place to the block, but only two bare blocks out of three had the right name. Put each material under the magnifier (`lens`, next), then the roofs with `materials`, then the small things with `trial`, below.

### The magnifier: what is this wall made of?

**Do this for every material before building with it,** as soon as the cameras are solved, and write the names at the top of your script. The picture tools compare with the textures of the game, found in the user's launcher
by themselves (the user's own pack if they chose one). When an answer begins with "read with the free textures", the names are worth nothing: ask for the client `.jar`, or go by your eyes and say so. The shape comes out right; wrong blocks are what the user sees at once. `lens` lays a few blocks of one material over each other,
makes every texture of the game as soft and as grey as the picture, and compares the patterns:

```python
# no-run
r = photos.lens("f1.png", [(.31, .22), (.42, .24), (.42, .39), (.31, .38)], 5, 4, out="lens.png"); print(r)   # four corners, 5 blocks across, 4 down
r = s.lens("south", 9, [(x, y) for x in range(2, 7) for y in (1, 2, 3)], out="lens.png")                    # the same with a Shoot that is solved
r.best, r.names(3), r.sure, r.question()
```

- **Frame bare blocks of one material only,** 4 to 20 of them, away from lamps, signs, corners and what stands in front; read the corners on `ruler`, zoomed, and count the blocks. No camera to solve: one image is enough.
- **Always open the sheet.** Top left is what the picture shows, three by three blocks; then ten blocks, above as this picture would show them, below as the game draws them. If the first square is a jumble
  (two materials, a post, bricks that do not meet), the frame or the count is wrong: take another place. If it is clean, your eye and the list usually agree.
- **`r.sure`:** the pattern fits and nothing else comes near. When it is False, look at the sheet; when two still look the same, ask the user `r.question()`, once, for all the doubtful materials together.
- `sure={"stone_bricks": (corners, 5, 2)}` (or cells, with a Shoot): a block you know in the same light. Use it at night, by torches, with shaders. `only=("deepslate", "tuff")` between the members of a family. `side="up"` for a floor.
- On clean places of a real video it found nine materials out of ten, where `blocks` alone, cell by cell, found three. Under 7 pixels per block it refuses: find a closer image.
- **When `blocks` and `lens` disagree, believe `lens`:** read the wall with `blocks` to see where each material starts and ends, then name each material with `lens`.

### Roofs, and all the names at once

`lens` reads flat walls. A roof is stairs and slabs, and there the marks are the trouble: read by eye, they leave the camera 5 to 15 pixels off, a third of a block. That is nothing for the shape, and too much to read a pattern. So once the first version
stands, **let it correct the cameras, then let the images name its blocks:**

```python
# no-run
moved = s.line_up(b); print(moved)        # {"front": 6.7, "side": None}: pixels each camera moved; None: photo and build do not agree, nothing changed
m = s.materials(b); print(m)              # how many blocks of each material, how many sure, and what the build had there
m.at((3, 14, 0)); m.guesses((3, 14, 0)); m.doubts()
m.put(b)                                  # gives them these materials; shapes and directions stay
```

- **When:** after the shapes are placed (walls, slopes, storeys) and `lens` has named the large walls. The build needs its blocks in the right cells, and something the image shows too: with a third of the blocks out of place, `line_up` says `None`.
  Then correct the shape (`check`, `compare`) and call it again. `s.save("cams.json")` keeps the better cameras; `solve` would lose them.
- **It reads each block by itself,** all images and all sides together, so a roof mixed from two dark stairs comes out mixed. It never changes a shape: stairs stay stairs. A slope that is wrong by one block gets wrong names.
- **`print(m)` first, `put` after.** An odd name on one or two blocks is not believed: there the image shows something that the build does not have yet (a sign, a trapdoor), and the block keeps its name. `put(b, doubtful=False)` changes only what is sure.
  Then draw the build from the place of the image and look: one block in a hundred still gets a silly name, where the shape is wrong or something hangs in front.
- A name of the build is kept when another is only a little likelier, the more so when the images confirm it elsewhere. If the names there are only placeholders, `trust=0`. `cells=` for a part, `only=("deepslate", "blackstone")` for a family you are sure of.
- **What it is worth,** measured on real images of a video: the stairs of a house, with one right name in three, came out right nine times in ten; on two houses nearby, with every name wrong at the start, the stairs and slabs of the roofs were right nine times in ten on the nearer one,
  three in four on the farther one (12 to 16 pixels a block). What it called sure was wrong three times in a hundred. Small walls far away stay doubtful, one block in two: look at them with `lens`. `_wood` and `_log` look the same from the side, waxed copper and plain copper too: you choose.
- It takes about half a minute per image for each of the two. Run it in the background, once: a second round changes nothing, unless `line_up` said `None` for an image the first time.

### A huge interior in a video

Halls and storage rooms are too big to mark block by block. Measure the rhythm, then build it with loops:

1. **Skim first:** one small frame every 5 to 8 seconds, then 8 to 12 large frames, taken before anything is broken: two directions in each room, one close to a wall, one from above.
2. **Find something of a sure size** (barrels, a door pattern that repeats) and solve the camera on it: turn, tilt, field of view, place. Players look with about 90 degrees from top to bottom, less or more when they run.
3. **Lay the planes flat** with that camera: the floor gives the plan, a wall gives the heights. Rule a line every 5 blocks and read the sizes. What stands in front of the plane looks too big: divide by the distance.
4. **Read the period:** shelves every 7 blocks, storeys every 6, bays every 25. A period that is not a whole number means that the scale is wrong.
5. **Check with the same camera:** render the build from the place of each frame, side by side. Two or three rounds correct the depth of pillars, galleries and floors better than more measuring.
6. **Name every material by its pattern, not its colour,** and do it before building: `photos.lens` on the sharpest frame (the highest quality the video has), one call for each. Brightness settings and warm lamps turn
   grey deepslate into greenish tuff: the grain (flat lenses, diagonal streaks, bricks, a line round each block) does not change. The same grey may be another block in the next room: look again there.
   A builder keeps to a family: once one wall is deepslate, expect its bricks and polished form around it. A smooth floor with no line between blocks and a thin dark edge is **carpet**; a pale line with dark edges is
   **polished basalt** laid along it. Then compare again in close-up, material by material (`shot(..., box=...)` draws a part of the picture): a whole view hides wrong blocks, and the user sees them at once.
7. **Stop where the video stops:** leave the far end open, and say how many bays you repeated.

### Relief: what builders put on a wall

Good builders hardly leave a bare block, and `blocks` cannot name what is in front of it. When a row of a wall shows thin lines, or gets odd names, think of these before stairs and slabs:

| What one sees | What it often is |
|---|---|
| a brown band between two thin pale lines, on a row | wall signs of a dark wood flat on planks of a pale one |
| a row of small dark bars with pale dots | closed fence gates in front of planks |
| a dented dark edge along a post | fences in front of the post |
| a thin dark line under a storey that juts out | slabs on top of their cell, open trapdoors on the sides |
| bricks set back round a window | walls (`mud_brick_wall`) instead of full blocks, a log beside the glass |
| a wooden edge under the tiles of a gable | upside-down stairs of a dark wood just inside the stairs of the roof |

**`trial` draws each of them in the same place, from the same camera:**

```python
# no-run
cells = [(x, 3, -1) for x in (1, 2, 3)]                                      # a whole band, not one block
print(s.trial("shot1", cells, photos.trims("spruce", "oak"), build=house, out="trial.png")[:5])
```

**Open the picture and choose by eye.** The numbers sort the options, and on a video the right one may come third or much further: the row above or below may be wrong too. Look for the lines: how many, how thick, pale or dark.
Give your own options for the rest: `{"gate": "oak_fence_gate[facing=south,open=false]", "sign on bricks": {(0, 0, 0): "bricks", (0, 0, 1): "oak_wall_sign[facing=south]"}}`.
What stays unsure goes into the build as the likeliest one, and the user is told.

## Steps

The same for screenshots and photos; what is only for photos says so.

```python
# no-run
from mcbuild import photos

photos.ruler("front.jpg", "r1.png")                              # 1. the photo under a ruled grid
photos.ruler("front.jpg", "r2.png", box=(.2, .5, .7, .9))        #    closer, for the corners

s = photos.Shoot({                                               # 2. the corners one recognises, as formulas
    "sw": (0, 0, "d"), "se": ("w", 0, "d"), "ne": ("w", 0, 0), "nw": (0, 0, 0),
    "sw eaves": (0, "eaves", "d"), "se eaves": ("w", "eaves", "d"), "ne eaves": ("w", "eaves", 0), "nw eaves": (0, "eaves", 0),
    "ridge w": (0, "ridge", "d/2"), "ridge e": ("w", "ridge", "d/2")},
    sizes={"w": 14, "d": 9, "eaves": 6, "ridge": 11}, fixed="w")   # guesses in blocks; w is the one you choose
s.add("front", "front.jpg", {"sw": (.153, .812), "se": (.774, .845), "se eaves": (.776, .402)})     # and at least three more
s.add("back", "back.jpg", {"ne": (.21, .80)}, hide=[[(.0, .5), (.2, .4), (.2, 1), (0, 1)]])         # hide: the tree in front of it

s.solve(); print(s.report())                                     # 3. from where, how big, which marks to read again
s.check("front", "check.png")                                    #    the plan drawn over the photo
s.snap()                                                         # 4. whole blocks

s.wall("south", 9, (0, 14), (0, 6), "south.png")                 # 5. a wall straight, one square per block
print(s.cells("south", 9, (0, 14), (0, 6)))                      #    the same in letters, with blocks for each colour

house = build(...)                                               # 6. your script, the whole house as you understand it
r = s.compare(house, "compare.png"); print(r["score"], r["notes"])   # 7. until the notes are few
seen = s.only_seen(house); print(s.gaps(house))                  # 8. version 1, and what it lacks
```

1. **Look at every photo and name the sides before any number.** Choose the front, call it south, and find on each photo which way it looks: a door, a
   chimney, a wing or an annexe on the left or on the right settles it. A photo named after the opposite side is the commonest mistake: `report` then says that the marks do not agree.
2. **Marks** are read on a `ruler`, zoomed on each corner, to 0.002 or so. Six per photo or more, on two walls and at several heights; feet of the walls, eaves,
   ends of the ridge, corners of a wing. The same point of the building every time: the corner of the *wall*, not of the gutter. Leave out what a hedge
   hides. Any size may be unknown (an overhang `"-1*o"`, the length of a wing `"w + out"`): the tool finds it, if two photos or two walls show it.
3. **On a photo, the scale is your choice, and it decides the build** (on a screenshot, count the blocks of one wall: that is `fixed`). `fixed` is the longest wall: an error of a hair on a small size is an error of a block on a long one. One block for 1 m gives walls too low for doors and windows; about 1.3 blocks for a metre (a storey of 4
   blocks with its floor) looks right and leaves room to furnish. Take the count that makes one window, one pillar, one shutter a whole number of blocks.
   Solving takes 10 seconds to a minute: `if not s.load("cams.json"): s.solve(); s.snap(); s.save("cams.json")` keeps the cameras for your next scripts, until a mark changes.
4. **`report`**: under 1% off is good, above 2% read the marks it names again. Then `check` with your own eyes.
5. **Each plane at its own depth.** What sticks out (a frame, a balcony, a wing) is not on the plane of the wall and looks shifted on it: straighten it again at its own `at`.
   `s.slope(...)` does the same for a slope of the roof; `s.spot({"front": (u, v), "back": (u, v)})` finds a chimney or a dormer seen on two photos, `s.spot({"front": (u, v)}, z=9)` something on a known wall.
6. **Materials, on a photo** (on a screenshot, `blocks`): `s.white("front", (u, v))` on something white takes the light of the hour out of a photo; then `photos.match(s.colour("front", (u, v)), kinds=("brick", "stone"))`. The photo
   gives the colour, you give the matter: roof tiles are not concrete because the red is right. Prefer the palette of real building blocks, and paint large walls as usual (`paint.weather`).
7. **`compare`** puts photo, build and differences (red) side by side, from the same place. Notes name the side and the blocks: "the photo shows the sky: the build is too big here", "the photo
   something like black_wool" (a window?). A whole edge in red is a size or a pitch to change, not a detail: try the pitches of `plans.roof` and keep the best score. What the photo has and the build lacks is not in the score:
   look for it in the picture. **The score speaks of the shape, never of the names:** birch instead of oak still gives 98. Materials are checked with `lens`, details in close-up (`photos.picture` or `shot` with `box=`). Grass, hedges and cars count as differences: `hide` them.
8. **Never tell the user that a hidden side is right.** `gaps` gives the share of each side that the photos show; below 60 say so.

Save version 1 as a `.litematic` like any build, named "... (seen)". `finish` will complain about its holes, its dark corners and floating pieces: that is what it is, no `light.brighten` nor added lamp in this version. `only_seen` keeps the hidden blocks
that seen ones hang on or stand on.

## Filling the holes, when asked

Nothing seen may change: `new.blocks.update(seen.blocks)` at the end, then `compare` must give the same score as before.

1. **What the building says itself:** a gable has a twin, a row of windows goes on, a roof has two slopes alike, a chimney goes down to a hearth.
2. **Hidden sides are calmer than the front:** same foot, same corners, same eaves and materials; fewer and smaller windows, a back door, a lean-to or a wood pile. No balcony nor bay window nobody saw.
3. **Windows follow rooms.** Lay out the inside from the windows one sees (a small high one is a bathroom, a tall one between storeys the stairs), then give each blind room its window on the hidden side.
4. **Then the usual rules:** floors, stairs and furniture (`interiors.furnish`), light, no trap of `physics`, the ground and plants of the photos, and only a little beyond them.
5. **Say what was invented**, in one or two lines: "the back, the inside and the east half of the roof are mine".

## A drawing or a logo

`photos.mural("logo.png", 48)` gives it in blocks, one per square, standing or `flat=True` on the ground; `kinds=("wool",)` limits the blocks. Good for flat colours; crop the picture first.

## What it cannot do

A round tower, a dome or a thatched roof has no corners: mark what is straight around it, and place it with `spot` and `compare`. Photos of a fish eye (action cameras), panoramas and strongly cropped
pictures bend the plan: marks stay 2 to 4% off, the sizes are then only a guide. With a single photo of a front seen straight on, `likeness.compare` on the outline ([survival.md](survival.md)) is simpler.
