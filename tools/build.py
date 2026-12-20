"""songs/*.cho + oblibene.txt -> zpevnik.html (single file, works offline) and main.pdf.

oblibene.txt lists every song, one per line; a "+" at the start of a line marks
a favourite. Each build adds new songs to it, drops deleted ones and keeps the marks.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cho2typ  # noqa: E402

root = Path(__file__).resolve().parent.parent
FAV = root / "oblibene.txt"
HEADER = """\
# Oblíbené písně: napiš + na začátek řádku (a odmaž ho, když už oblíbená není).
# Pak spusť: python tools/build.py
# Kód v hranatých závorkách na konci řádku nech beze změny - podle něj se píseň pozná.
"""


def meta(src, key):
    m = re.search(rf"^\{{{key}:\s*(.*)\}}$", src, re.M)
    return m.group(1).strip() if m else ""


songs = [{"id": p.stem, "src": p.read_text(encoding="utf-8")} for p in sorted((root / "songs").glob("*.cho"))]

favs = set()
if FAV.exists():
    for line in FAV.read_text(encoding="utf-8-sig").splitlines():
        m = re.search(r"\[([^\]]+)\]\s*$", line)
        if m and line.lstrip().startswith("+"):
            favs.add(m.group(1))

lines = []
for s in sorted(songs, key=lambda s: cho2typ.czech_key(meta(s["src"], "title"))):
    s["fav"] = s["id"] in favs
    title, artist = meta(s["src"], "title"), meta(s["src"], "artist")
    lines.append(f"{'+' if s['fav'] else ' '} {title}{' – ' + artist if artist else ''} [{s['id']}]")
FAV.write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")

html = (root / "tools" / "template.html").read_text(encoding="utf-8")
data = json.dumps(songs, ensure_ascii=False).replace("</", "<\\/")
(root / "zpevnik.html").write_text(html.replace("/*SONGS*/[]", data), encoding="utf-8")
print(f"zpevnik.html: {len(songs)} songs, {len(favs & {s['id'] for s in songs})} favourites")
print(cho2typ.build(root, songs))
