"""Films of the build: the page draws them, this keeps the files and passes on what Claude asks for."""
import os
import re
import threading
from typing import Optional

SHAPES = ("wide", "square", "tall")
SKIES = ("auto", "day", "nether")


class Films:
    def __init__(self):
        self.lock = threading.Lock()
        self.asked = {}                              # id -> {"taken", "done", "path", "error"}

    def ask(self, ask: dict, start: bool = True) -> dict:
        """A request, checked: what the page needs to draw the film. Its id is None when it cannot start yet."""
        sky = ask.get("sky", "auto")
        shape, seconds, text = ask.get("shape", "wide"), float(ask.get("seconds", 10)), " ".join(str(ask.get("text", "")).split())
        if shape not in SHAPES:
            raise ValueError(f"shape must be one of {', '.join(SHAPES)}")
        if sky not in SKIES:
            raise ValueError(f"sky must be one of {', '.join(SKIES)}")
        if not 4 <= seconds <= 60:
            raise ValueError("a film lasts 4 to 60 seconds")
        if len(text) > 120:
            raise ValueError("the text on a film is 120 letters at most")
        n = None
        if start:
            with self.lock:
                n = len(self.asked) + 1
                self.asked[n] = {"taken": False, "done": 0.0, "path": None, "error": None}
        return {"id": n, "shape": shape, "seconds": seconds, "text": text, "turn": bool(ask.get("turn", True)), "sky": sky}

    def _of(self, number) -> dict:
        found = self.asked.get(int(number))
        if found is None:
            raise ValueError(f"no film {number}")
        return found

    def take(self, number) -> bool:
        """Only one of the open pages draws it."""
        with self.lock:
            film = self._of(number)
            mine, film["taken"] = not film["taken"], True
            return mine

    def tell(self, number, done: Optional[float] = None, error: Optional[str] = None) -> None:
        with self.lock:
            film = self._of(number)
            if done is not None:
                film["done"] = max(0.0, min(1.0, float(done)))
            if error is not None:
                film["error"] = str(error)[:300] or "the page could not make the film"

    def look(self, number) -> dict:
        with self.lock:
            return dict(self._of(number))

    def keep(self, data: bytes, name: str, number=None) -> str:
        """Write a film in films/ of the shared folder, beside the earlier ones."""
        from ..workflow import shared_folder
        if data[4:8] != b"ftyp":
            raise ValueError("this is not an MP4 video")
        folder = os.path.join(os.path.abspath(shared_folder()), "films")
        clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", name).strip(" .")[:80] or "build"
        os.makedirs(folder, exist_ok=True)
        with self.lock:
            path, n = os.path.join(folder, clean + ".mp4"), 1
            while os.path.exists(path):
                n += 1
                path = os.path.join(folder, f"{clean} {n}.mp4")
            with open(path, "wb") as f:
                f.write(data)
            if number is not None:
                self._of(number)["path"] = path
        return path
