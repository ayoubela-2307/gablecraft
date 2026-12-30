"""The film of a build: the order in which it rises, the video file, where it is kept, and how Claude asks for one."""
import contextlib
import http.client
import io
import json
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import unittest
from unittest import mock

from _paths import SCRIPTS
from mcbuild import Build
from mcbuild.live import client, server
from mcbuild.live.session import Session
from mcbuild.render.textures import TextureChain

NODE = shutil.which("node")
PAGE = os.path.join(SCRIPTS, "mcbuild", "live", "page")
MP4 = b"\0\0\0\x18ftypisom" + b"\0" * 40


def boxes(data, at=0, end=None):
    """[(kind, start of the content, end)] of the boxes of an MP4."""
    out, end = [], len(data) if end is None else end
    while at < end:
        size, kind = struct.unpack_from(">I4s", data, at)
        out.append((kind.decode(), at + 8, at + size))
        at += size
    return out


def inside(data, *path):
    lo, hi = 0, len(data)
    for name in path:
        lo, hi = next((a, z) for k, a, z in boxes(data, lo, hi) if k == name)
        lo += {"stsd": 8, "dref": 8}.get(name, 0)
    return lo, hi


@unittest.skipUnless(NODE, "needs Node to run the page's code")
class Page(unittest.TestCase):
    def js(self, code):
        """Run code after film.js; what it returns, through JSON."""
        with open(os.path.join(PAGE, "film.js"), encoding="utf-8") as f:
            text = "class Scene {}\n" + f.read() + "\nconsole.log(JSON.stringify((() => {" + code + "})()));"
        r = subprocess.run([NODE, "-"], input=text, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        return json.loads(r.stdout)

    def test_the_video_file(self):
        data = bytes(self.js("""
            const shots = [[9, 8, 7, 6], [5, 4], [3, 2, 1]].map((b, i) => ({data: Uint8Array.from(b), key: i !== 1}));
            return [...videoFile({width: 1080, height: 1920, fps: 30, config: Uint8Array.from([1, 100, 0, 40]), shots})];"""))
        self.assertEqual([k for k, *_ in boxes(data)], ["ftyp", "moov", "mdat"])         # moov first: it plays while it loads
        way = ("moov", "trak", "mdia", "minf", "stbl")
        lo, _ = inside(data, *way, "stsz")
        self.assertEqual(struct.unpack_from(">6I", data, lo), (0, 0, 3, 4, 2, 3))
        lo, _ = inside(data, *way, "stco")
        first = struct.unpack_from(">3I", data, lo)[2]
        self.assertEqual(data[first:first + 9], bytes([9, 8, 7, 6, 5, 4, 3, 2, 1]))
        lo, _ = inside(data, *way, "stss")
        self.assertEqual(struct.unpack_from(">4I", data, lo), (0, 2, 1, 3))
        lo, _ = inside(data, *way, "stts")
        entries, count, each = struct.unpack_from(">3I", data, lo + 4)
        lo, _ = inside(data, "moov", "trak", "mdia", "mdhd")
        scale, length = struct.unpack_from(">2I", data, lo + 12)
        self.assertEqual((entries, count, each / scale, length / scale), (1, 3, 1 / 30, 0.1))
        lo, hi = inside(data, *way, "stsd", "avc1")
        self.assertEqual(struct.unpack_from(">2H", data, lo + 24), (1080, 1920))
        self.assertEqual(data[lo + 78:hi], struct.pack(">I4s", 12, b"avcC") + bytes([1, 100, 0, 40]))

    def rise(self, blocks):
        """{cell: when it comes, 0 to 1, or -1 for the ground}."""
        got = self.js(f"const all = {json.dumps([[*p, s] for p, s in blocks.items()])}; return risingOrder(all.map(b => b.slice(0, 3)), all.map(b => b[3]));")
        return dict(zip(blocks, got))

    def test_the_ground_is_there_and_the_house_rises(self):
        b = Build("house")
        b.fill(0, 0, 0, 20, 2, 20, "dirt")
        b.fill(0, 3, 0, 20, 3, 20, "grass_block")
        b.fill(6, 3, 6, 12, 3, 12, "stone_bricks")                       # its floor, level with the lawn
        b.walls(6, 4, 6, 12, 9, 12, "stone")                             # a wall of plain stone is no ground
        b.fill(5, 10, 5, 13, 10, 13, "spruce_planks")
        b.set(2, 4, 2, "poppy")
        when = self.rise({p: s for p, s in b})
        self.assertEqual({when[p] for p in when if p[1] < 3}, {-1})
        self.assertEqual(when[(0, 3, 0)], -1)
        self.assertTrue(all(0 <= t <= 1 for p, t in when.items() if p[1] > 3), "what stands on the ground comes")
        self.assertGreaterEqual(when[(8, 3, 8)], 0)
        mean = lambda y: sum(t for p, t in when.items() if p[1] == y and t >= 0) / sum(1 for p, t in when.items() if p[1] == y and t >= 0)
        self.assertEqual(sorted(range(4, 11), key=mean), list(range(4, 11)))
        self.assertGreater(max(when.values()), .97)

    def test_cliffs_and_cellars_are_ground_and_a_waterfall_is_not(self):
        b = Build("cliff")
        b.fill(0, 0, 0, 40, 4, 20, "deepslate")
        b.fill(0, 5, 0, 40, 5, 20, "grass_block")
        b.fill(0, 5, 0, 15, 20, 20, "stone")
        b.fill(0, 9, 0, 15, 9, 20, "cobbled_deepslate")
        b.fill(3, 12, 3, 9, 12, 9, "polished_andesite")                  # a band that is no natural rock
        b.fill(0, 21, 0, 15, 21, 20, "grass_block")
        b.fill(16, 5, 8, 20, 5, 12, "water")
        b.fill(16, 6, 10, 16, 21, 10, "water")                           # falls from the top into the pond
        b.fill(24, 1, 2, 38, 8, 18, "air")
        b.fill(24, 1, 2, 38, 1, 18, "white_concrete")
        b.walls(24, 1, 2, 38, 8, 18, "white_concrete")
        when = self.rise({p: s for p, s in b if s != "minecraft:air"})
        self.assertEqual({when[(x, y, z)] for x in range(16) for y in range(22) for z in range(21)}, {-1})
        self.assertEqual(when[(18, 5, 9)], -1, "the pond")
        self.assertGreaterEqual(when[(16, 14, 10)], 0, "the fall")
        self.assertEqual(when[(30, 0, 10)], -1, "under the cellar")
        self.assertGreaterEqual(when[(30, 1, 10)], 0, "the cellar")

    def test_a_build_without_ground_rises_whole(self):
        when = self.rise({(x, y, 0): "minecraft:stone_bricks" for x in range(4) for y in range(6)})
        self.assertGreaterEqual(min(when.values()), 0)

    def test_the_picture_is_about_the_house_not_the_lamps_far_away(self):
        house = [[x, y, z] for x in range(50, 70) for y in range(5, 15) for z in range(40, 52)]
        spire = [[68, y, 50] for y in range(15, 40)]
        lamps = [[x, 6, z] for x in range(0, 120, 12) for z in (0, 110)]
        lo, hi = self.js(f"return subject({json.dumps(house + spire + lamps)});")
        self.assertTrue(all(a <= b for a, b in zip(lo, (50, 5, 40))) and all(a >= b for a, b in zip(hi, (69, 39, 51))), (lo, hi))
        self.assertLess(max(hi[0] - lo[0], hi[2] - lo[2]), 32)
        rocks = [[x, y, z] for x in range(0, 120, 20) for y in (5, 6) for z in range(0, 110, 4)]       # a tenth of the blocks
        lo, hi = self.js(f"return subject({json.dumps(house + spire + lamps + rocks)});")
        self.assertLess(max(hi[0] - lo[0], hi[2] - lo[2]), 40)
        yard = [[x, 5, z] for x in range(60) for z in range(40)]
        self.assertEqual(self.js(f"return subject({json.dumps(yard)});"), [[0, 5, 0], [59, 5, 39]], "an even build shows whole")
        self.assertEqual(self.js("return subject([[3, 4, 5]]);"), [[3, 4, 5], [3, 4, 5]])

    def sky(self, **blocks):
        return self.js(f"return skyOf({json.dumps(['minecraft:' + n for n, k in blocks.items() for _ in range(k)])});")

    def test_a_build_in_the_nether_has_the_sky_of_the_nether(self):
        self.assertEqual(self.sky(netherrack=50, crimson_nylium=10, polished_blackstone_bricks=60, lava=20), "nether")
        self.assertEqual(self.sky(warped_nylium=4, soul_sand=4, basalt=30, nether_bricks=30), "nether")
        self.assertEqual(self.sky(grass_block=30, dirt=60, nether_bricks=100, netherrack=20), "day", "a portal in a meadow")
        self.assertEqual(self.sky(stone_bricks=300, netherrack=3), "day", "a fireplace")
        self.assertEqual(self.sky(nether_bricks=100, blackstone=40), "day", "no land: nobody knows where it stands")
        self.assertEqual(self.sky(), "day")

    def test_the_words_share_the_lines(self):
        wrap = lambda text, most: self.js(f"return wrapped({json.dumps(text)}, {most}, s => s.length);")
        self.assertEqual(wrap("Wizard tower", 40), ["Wizard tower"])
        self.assertEqual(wrap("The village below the manor, built by Claude", 40), ["The village below the", "manor, built by Claude"])
        self.assertEqual(wrap("Supercalifragilistic", 5), ["Supercalifragilistic"])

    def test_everything_stays_in_the_picture(self):
        for w, h in ((1920, 1080), (1080, 1080), (1080, 1920)):
            for size in ((10, 60, 10), (90, 12, 70), (20, 20, 20)):
                for turn in (True, False):
                    far = self.js(f"""const lo = [0, 0, 0], hi = {list(size)}, dist = fitting(lo, hi, {{yaw: 1, pitch: .4, fov: .7, wide: {w / h}, turn: {str(turn).lower()}}});
                        return [...Array({64 if turn else 1}).keys()].map(i => reach(lo, hi, dist, {{yaw: 1 + i / 64 * 2 * Math.PI, pitch: .4, fov: .7, wide: {w / h}}}));""")
                    worst = [max(abs(r[i]) for r in far) for i in range(4)]
                    self.assertLessEqual(max(worst), .93)
                    self.assertGreater(max(worst), .7, "and it fills it")


class Keep(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        env = mock.patch.dict(os.environ, {"GABLECRAFT_DIR": self.home})
        env.start()
        self.addCleanup(env.stop)
        b = Build("My tower")
        b.fill(0, 0, 0, 2, 2, 2, "stone")
        self.s = Session(b, chain=TextureChain("bundled"))
        self.srv = server.make_server(self.s, port=0)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def post(self, path, raw, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("POST", path, raw, {"X-Gablecraft": "1", **headers})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        return r.status, data

    def test_a_film_goes_to_the_shared_folder(self):
        status, one = self.post("/api/film", MP4)
        self.assertEqual(status, 200)
        self.assertEqual(one["path"], os.path.join(os.path.abspath(self.home), "films", "My tower.mp4"))
        with open(one["path"], "rb") as f:
            self.assertEqual(f.read(), MP4)
        self.assertEqual(os.path.basename(self.post("/api/film", MP4)[1]["path"]), "My tower 2.mp4")       # never over another
        self.assertEqual(sorted(os.listdir(os.path.join(self.home, "films"))), ["My tower 2.mp4", "My tower.mp4"])

    def test_only_a_video_from_our_page(self):
        self.assertEqual(self.post("/api/film", b"MZ not a video at all")[0], 400)
        self.assertEqual(self.post("/api/film", MP4, Origin="http://evil.example")[0], 403)
        self.assertFalse(os.path.exists(os.path.join(self.home, "films")))
        self.s.build.name = "../..\\up:*?"
        path = self.post("/api/film", MP4)[1]["path"]
        self.assertEqual(os.path.dirname(path), os.path.join(os.path.abspath(self.home), "films"))

    def page(self, seen, answer):
        """What the page does: hear the request, take it, send the film."""
        n = 0
        while True:
            for e in self.s.events_since(n) or []:
                n = e["n"]
                if e["type"] == "film":
                    seen.append(e)
                    ask = lambda path, body: self.post(path, json.dumps(body).encode())[1]
                    took = [ask("/api/film_take", {"id": e["id"]})["yours"] for _ in range(2)]
                    seen.append(took)
                    ask("/api/film_state", {"id": e["id"], "done": .5})
                    return answer(e["id"])

    def test_claude_asks_for_a_film(self):
        live, seen = client.Live(self.port), []
        self.srv.listeners = 1
        t = threading.Thread(target=self.page, args=(seen, lambda i: self.post(f"/api/film?id={i}", MP4)))
        t.start()
        path = live.film(shape="tall", seconds=8, text="Built in one evening", turn=False, timeout=30)
        t.join()
        self.assertTrue(os.path.isfile(path))
        self.assertEqual({k: seen[0][k] for k in ("shape", "seconds", "text", "turn", "sky")}, {"shape": "tall", "seconds": 8, "text": "Built in one evening", "turn": False, "sky": "auto"})
        self.assertEqual(seen[1], [True, False])                                          # two pages open: one film

    def test_a_page_that_is_still_loading_is_waited_for(self):
        def arrive():
            self.srv.listeners = 1
            self.page([], lambda i: self.post(f"/api/film?id={i}", MP4))
        t = threading.Timer(1.5, arrive)
        t.start()
        self.assertTrue(os.path.isfile(client.Live(self.port).film(timeout=20)))
        t.join()

    def test_a_page_closed_in_the_middle_is_said_soon(self):
        self.srv.listeners = 1

        def leave(number):
            self.srv.listeners = 0
        t = threading.Thread(target=self.page, args=([], leave))
        t.start()
        start = time.time()
        with mock.patch.object(client, "GONE", 1), self.assertRaisesRegex(ValueError, "page was closed"):
            client.Live(self.port).film(timeout=30)
        self.assertLess(time.time() - start, 8)
        t.join()

    def test_what_goes_wrong_is_said(self):
        live = client.Live(self.port)
        with self.assertRaisesRegex(ValueError, "open the page"):
            live.film(timeout=1)
        self.srv.listeners = 1
        for bad in ({"shape": "round"}, {"seconds": 0}, {"seconds": 900}, {"text": "x" * 500}, {"sky": "green"}):
            with self.assertRaises(ValueError):
                live.film(timeout=5, **bad)
        t = threading.Thread(target=self.page, args=([], lambda i: self.post("/api/film_state", json.dumps({"id": i, "error": "no video here"}).encode())))
        t.start()
        with self.assertRaisesRegex(ValueError, "no video here"):
            live.film(timeout=30)
        t.join()

    def test_the_command(self):
        out = io.StringIO()
        with mock.patch.object(client, "connect") as c, contextlib.redirect_stdout(out):
            c.return_value.film.return_value = "C:/films/a.mp4"
            from mcbuild.__main__ import main
            self.assertEqual(main(["live", "film", "--shape", "square", "--seconds", "6", "--text", "Hi", "--still", "--sky", "nether"]), 0)
        c.return_value.film.assert_called_once_with(shape="square", seconds=6, text="Hi", turn=False, sky="nether")
        self.assertIn("C:/films/a.mp4", out.getvalue())


if __name__ == "__main__":
    unittest.main()
