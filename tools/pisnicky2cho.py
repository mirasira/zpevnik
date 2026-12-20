"""pisnicky-akordy.cz PDF ("?format=pdf") -> songs/<slug>.cho

Usage: python tools/pisnicky2cho.py pdfs/Some-Song.pdf [...]
The PDFs are monospaced with chord rows above lyric rows, so a chord's column
is the character it belongs to. Verses without chords get them from the first
chorded verse (tools/extract.py: complete), bare "R:" repeats are written out.
Existing songs/*.cho files are not overwritten.
"""
import re
import sys
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).parent))
import extract  # noqa: E402

MARK = re.compile(r"^(\s*)(\d+\.|R\d*:|Ref\.?\s*\d*:?|ref\.?:?|\*:)(\s|$)", re.I)
FOOTER = ("Tištěno z", "Powered by")


def rows_of(path):
    """[(top, text, size)] for every printed row, pages concatenated."""
    out, offset = [], 0
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            rows = {}
            for c in page.chars:
                rows.setdefault(round(c["top"]), []).append(c)
            for top in sorted(rows):
                cs = sorted(rows[top], key=lambda c: c["x0"])
                text = "".join(c["text"] for c in cs).rstrip()
                if not any(text.startswith(f) for f in FOOTER):
                    out.append((offset + top, text, cs[0]["size"], cs[0]["x0"]))
            offset += page.height
    return out


def is_chords(text):
    toks = text.replace(",", " ").split()
    return bool(toks) and all(extract.CHORD.match(t) or extract.NEUTRAL.match(t) for t in toks)


def merge(chords, lyric):
    out = lyric
    for m in reversed(list(re.finditer(r"\S+", chords))):
        name = m.group().strip("()")
        if not extract.CHORD.match(m.group()):
            continue
        x = m.start()
        if x >= len(out.rstrip()):
            out = out.rstrip() + (" " if not out.rstrip().endswith("]") else "") + f"[{name}]"
        else:
            out = out[:x] + f"[{name}]" + out[x:]
    return out


def chord_only(row):
    return " ".join(f"[{t}]" for t in row.replace(",", " ").split() if extract.CHORD.match(t))


def label_of(mark):
    m = mark.strip().rstrip(":").rstrip(".").lower()
    if m.isdigit():
        return f"Sloka {m}"
    if m == "*":
        return "Předrefrén"
    return "Refrén"


def convert(path):
    rows = rows_of(path)
    title, artist = rows[0][1].strip(), rows[1][1].strip()
    body = [r for r in rows[2:] if r[1].strip()]
    gap = min((b[0] - a[0] for a, b in zip(body, body[1:]) if b[0] > a[0]), default=12) * 1.5
    sections, cur, prev_top, pend = [], None, None, None
    comments, verse_no = [], 0

    def new(label):
        nonlocal cur
        cur = {"label": label, "lines": [], "repeat": False}
        sections.append(cur)

    for top, text, size, x0 in body:
        if prev_top is not None and top - prev_top > gap and pend is None:
            cur = None  # blank line: next row starts a new part
        prev_top = top
        if is_chords(text):
            if pend is not None:  # two chord rows in a row: the first is a chords-only line
                if cur is None:
                    new("Předehra" if not sections else "Mezihra")
                cur["lines"].append(chord_only(pend))
            pend = text
            continue
        m = MARK.match(text)
        if m:
            text = text[:m.start(2)] + " " * len(m.group(2)) + text[m.end(2):]  # keep chord columns aligned
            new(label_of(m.group(2)))
            if m.group(2)[0].isdigit():
                verse_no = int(m.group(2)[:-1])
        elif cur is None:
            if pend is not None and not text.strip():
                pass
            verse_no += 1
            new(f"Sloka {verse_no}")
        line = merge(pend, text) if pend is not None else text
        pend = None
        # strip the common indent (markers were blanked) but keep chords where they are
        if line.strip():
            cur["lines"].append(line)
    if pend is not None:  # chord row with nothing under it (outro)
        if cur is None:
            new("Dohra")
        cur["lines"].append(chord_only(pend))
    for s in sections:
        ind = min((len(l) - len(l.lstrip()) for l in s["lines"] if l.strip()), default=0)
        s["lines"] = [l[ind:].rstrip() for l in s["lines"]]
        # a chorus written as just "R:" (maybe with "...") is a repeat
        if s["label"].startswith("Refrén") and (not s["lines"] or all(re.fullmatch(r"[\w\s]*\.{2,}|…", l) or not l for l in s["lines"])):
            s["lines"], s["repeat"] = [], True
        elif not s["lines"]:
            s["repeat"] = True
    song = {"title": title, "artist": artist, "comments": comments, "sections": sections}
    return extract.complete(song)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "songs"
    for path in sys.argv[1:]:
        song = convert(path)
        dest = out / f"{extract.slug(song['title'])}.cho"
        if dest.exists():
            print("exists, skipped:", dest.name)
            continue
        dest.write_text(extract.to_chordpro(song), encoding="utf-8")
        print("wrote", dest.name)
