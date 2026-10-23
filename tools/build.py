"""songs/*.cho -> zpevnik.html (single file, works offline)."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent.parent
songs = [{"id": p.stem, "src": p.read_text(encoding="utf-8")} for p in sorted((root / "songs").glob("*.cho"))]
html = (root / "tools" / "template.html").read_text(encoding="utf-8")
data = json.dumps(songs, ensure_ascii=False).replace("</", "<\\/")
(root / "zpevnik.html").write_text(html.replace("/*SONGS*/[]", data), encoding="utf-8")
print(f"zpevnik.html: {len(songs)} songs")
