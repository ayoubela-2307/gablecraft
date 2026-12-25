# Recipe: server room

Rows of cabinets whose lights never stop, a control desk, and one lever that must not be pulled: it starts a noise machine hidden under the floor. Use it as the hall of
a data centre, a laboratory, a spaceship, the secret under an ordinary house. Style: [modern](../styles/modern.md). Tools: `signals`, see [machines.md](../machines.md).

## Steps

1. **Dig first.** The circuits live under the floor, in a block of plain rock 6 deep: nothing can appear there, nothing shows.
2. **Draw every circuit before laying one:** `signals.Circuit`, then `busy` (the beat of the lights), one `blinkers` per row, the lever, the `noise`, and the lines between them.
3. **`c.done()`** sets the repeaters and refuses a line that no power reaches. Only then dress the rows.
4. **Dress the rows:** a frame every third block, coloured glass in front of each lamp, vents (iron trapdoors) between, a black top with its pipes.
5. **Light:** strips in the ceiling above each alley. Dark walls, pale floor: the lights are what one sees.
6. **The desk:** screens, chairs, the lever on its red block between two yellow ones, and its sign.
7. **`machines.keep(b)` last**, after the light and the furniture.

```python
from mcbuild import Build, light, machines, physics, props, signals


def build(frame="polished_blackstone_bricks", low="cyan", high="blue", wall="gray_concrete", floor="smooth_stone", length=17, seed=0):
    b = Build("server room")
    end = length + 7                                       # the room is 23 wide, its rows go from z=2 to z=length+1
    b.fill(-1, -6, -1, 23, 8, end + 1, wall)
    b.fill(-1, 9, -1, 23, 9, end + 1, "smooth_stone_slab")
    b.fill(0, 1, 0, 22, 6, end, "air")
    b.fill(0, 0, 0, 22, 0, end, floor)
    rows = (4, 13)

    c = signals.Circuit(b, wall)                           # 1. the lights: one beat for all the rows
    beat = signals.busy(c, 0, -3, 6, "east")
    lamps = [p for x in rows for p in signals.blinkers(c, x, -2, 3, "south", length).lamps]
    c.line(beat.end, (12, -2, 1), (4, -2, 1), (4, -2, 2))  # it passes beside the arrival of the other row
    row = signals.noise(c, 21, -4, end - 2, "west", 3)     # 2. the noise, and its lever on the desk
    start = c.lever(11, 1, end - 3, "south", "red_concrete")
    c.line(start, (11, -1, end), (22, -1, end), (22, -2, end - 1), row.start)
    c.done()

    glass = {1: f"{low}_stained_glass", 3: f"{high}_stained_glass"}
    for x in rows:                                         # 3. the cabinets
        b.fill(x - 2, 6, 2, x + 2, 6, length + 1, "black_concrete")
        for z in range(2, length + 2):
            for s, way in ((-1, "west"), (1, "east")):
                post = z % 3 == 2 or z in (2, length + 1)
                for y in range(1, 6):
                    if b.get(x + s, y, z) == "minecraft:air":
                        b.set(x + s, y, z, "black_concrete")
                    b.set(x + 2 * s, y, z, frame if post or y == 5 else glass.get(y) or f"iron_trapdoor[facing={way},half=bottom,open=true]")
            for y in range(1, 6):
                if (x, y, z) not in c.cells:                # a light at each end of the row
                    b.set(x, y, z, "sea_lantern" if z in (2, length + 1) and 1 < y < 5 else "black_concrete")
    for x in (0, 8, 9, 17, 20):                            # 4. light, over every alley
        for z in range(1, end):
            if z % 6:
                b.set(x, 7, z, "sea_lantern")
    for x in range(5, 18):                                 # 5. the desk
        if x != 11:
            b.set(x, 1, end - 3, "yellow_concrete" if x in (10, 12) else "polished_blackstone")
        if x not in (10, 11, 12):
            b.set(x, 1, end - 4, "polished_blackstone")
            b.set(x, 2, end - 4, f"{low}_stained_glass_pane")
    for x in (7, 15):
        b.set(x, 1, end - 1, "polished_blackstone_stairs[facing=south]")
        b.set(x, 2, end - 3, "comparator[facing=south,mode=compare,powered=false]")
    b.set(11, 1, end - 4, "black_concrete")
    b.set(11, 2, end - 4, "black_concrete")
    props.sign(b, 11, 1, end - 2, "south", ["DO NOT", "TOUCH"], wood="dark_oak", colour="yellow", glow=True)
    b.fill(23, 1, end - 3, 23, 3, end - 1, "air")          # the way in
    light.brighten(b)
    physics.mend(b)
    machines.keep(b)
    return b
```

## Variations

- **A data centre:** two halls like this one on both sides of a tall glass hall, cooling towers in the yard, and the control room upstairs, behind a window:
  `examples/gallery/data_centre.py`.
- **Red lamps that turn with the alarm:** `signals.alarm` on the line of the lever, then a line in the ceiling with a `redstone_lamp` under each block that holds its dust.
- **Colours:** green and light blue with frames of waxed oxidized copper for a room cooled by water; `lamp=lambda n, high, side: ...` leaves some lights out.
- **Quieter:** `long=1`, or a few note blocks of your own beside a line. A machine is heard 48 blocks away: say it to the user.

## Common mistakes

- **Lights that all flash together** look like a shop window. `busy` is uneven on purpose, and the light runs along the row.
- **Dressing before `done()`:** a block beside a line changes the shape of its dust. Circuits first.
- **An empty space under the floor** is a place for monsters. Keep it full except for the machines.
- **A line that passes beside a note** plays it, lever up or not: `done()` refuses it. Keep one block between the noise machine and everything else.
- **A repeater of 4 ticks after another one on a fast beat** stays lit: half of the machine falls silent. The drawings use repeaters of one step.
