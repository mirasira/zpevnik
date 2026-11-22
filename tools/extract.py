"""One-off import: songbook PDFs -> songs/*.cho (ChordPro).

Usage: python3 tools/extract.py main.pdf Zpevnik.pdf
main.pdf = Typst songbook, Zpevnik.pdf = Kytario export. Songs already
imported from an earlier PDF win over later duplicates.
"""
import itertools
import re
import sys
import unicodedata
from pathlib import Path

import pdfplumber

CHORD = re.compile(r"^\(?[A-H][#b]?(mi|m|maj|dim|aug|sus|add|[0-9+#b])*(/[A-H][#b]?)?\)?$")
REPEAT = re.compile(r"^(Ref(rén)?|R|Předrefrén|Bridge)\.?\s*\d*\.?:?$")
BLUE = (0.0979004, 0.235352, 0.720703)
WHITE = (1.0, 1.0, 1.0)


NEUTRAL = re.compile(r"^[-–|∶:/()0-9x×.]+$")  # "Dm - C ∶|", "(2×)"


def is_chord_tokens(tokens):
    return any(CHORD.match(t) for t, _ in tokens) and all(CHORD.match(t) or NEUTRAL.match(t) for t, _ in tokens)


def chord_line(chars):
    return " ".join(f"[{t}]" if CHORD.match(t) else t for t, _ in tokens_of(chars))


def clean(t):
    return re.sub(r"[\ue000-\uf8ff\u2060\u200b]", "", t)


def tokens_of(chars):
    """Split chars into (text, x0) tokens on spaces and visible gaps."""
    out, cur, x0, last = [], "", 0, None
    for c in chars:
        t = clean(c["text"])
        if not t:
            continue
        if t.isspace() or (last is not None and c["x0"] - last > 1):
            if cur:
                out.append((cur, x0))
            cur = ""
        if not t.isspace():
            if not cur:
                x0 = c["x0"]
            cur += t
        last = c["x1"]
    if cur:
        out.append((cur, x0))
    return out


GAP_IS_SPACE = False  # Kytario omits some space glyphs and leaves a gap; Typst gaps are chord padding


def text_xs(chars):
    """Row text plus the x position of every character in it."""
    s, xs = "", []
    for i, c in enumerate(chars):
        t = clean(c["text"])
        if GAP_IS_SPACE and i and s and not s.endswith(" ") and not t.isspace() and c["x0"] - chars[i - 1]["x1"] > 1.5:
            s, xs = s + " ", xs + [c["x0"] - 1]
        s, xs = s + t, xs + [c["x0"]] * len(t)
    return s.replace("[:", "|:").replace(":]", ":|"), xs  # [ ] would read as chords


def text_of(chars):
    return text_xs(chars)[0]


def rows_of(chars):
    rows = []
    for c in sorted(chars, key=lambda c: c["top"]):
        if rows and c["top"] - rows[-1]["top"] < 3:
            rows[-1]["chars"].append(c)
        else:
            rows.append({"top": c["top"], "chars": [c]})
    for r in rows:
        r["chars"].sort(key=lambda c: c["x0"])
    return rows


def merge(chords, lyric_chars):
    """Place chord tokens into lyric text at the char under each chord."""
    text, xs = text_xs(lyric_chars)
    end = len(text.rstrip())
    out = text[:end]
    for name, x in sorted(chords, key=lambda c: c[1], reverse=True):
        idx = sum(1 for v in xs[:end] if v <= x + 1.5)  # chars starting left of chord
        idx = max(idx - 1, 0)
        if x > lyric_chars[-1]["x1"] + 1:
            out += f" [{name}]" if not out.endswith("]") else f"[{name}]"
        else:
            out = out[:idx] + f"[{name}]" + out[idx:]
    return out


def columns(page, chars):
    """Kytario prints some pages in two columns; find a vertical gutter."""
    w = page.width
    for gx in range(int(w * 0.4), int(w * 0.6)):
        if not any(c["x0"] < gx + 6 and c["x1"] > gx - 6 for c in chars):
            left = [c for c in chars if c["x1"] <= gx]
            right = [c for c in chars if c["x0"] >= gx]
            if left and right:
                return [left, right]
    return [chars]


def parse(path):
    pdf = pdfplumber.open(path)
    global GAP_IS_SPACE
    kytario = GAP_IS_SPACE = "Kytario" in (pdf.metadata.get("Creator") or "")
    songs = []
    for page in pdf.pages:
        chars = [c for c in page.chars if c["text"]]
        if not chars:
            continue
        if kytario:
            chars = [c for c in chars if tuple(c["non_stroking_color"] or ()) != WHITE
                     and c["text"] not in "৲৴"]  # tall repeat brackets beside already written-out lines
            big = [c for c in chars if c["size"] > 0.85]
            if any(c["size"] > 2 for c in big) or not any(tuple(c["non_stroking_color"] or ()) == BLUE for c in chars):
                continue  # cover / table of contents
            if big:  # title spans both columns, take it out first
                raw = "".join(c["text"] for c in sorted(big, key=lambda c: c["x0"]))
                title, _, artist = raw.partition("\ue088")
                songs.append({"title": title.strip(), "artist": artist.strip(), "rows": []})
                chars = [c for c in chars if c["size"] <= 0.85]
            cols = columns(page, chars)
        else:
            text = page.extract_text() or ""
            if text.startswith("Obsah") or "Použité akordy" in text[:40]:
                continue
            chars = [c for c in chars if not (c["top"] > page.height - 70)]
            cols = [chars]
        for col in cols:
            for row in rows_of(col):
                rc = row["chars"]
                t = text_of(rc).strip()
                if not t:
                    continue
                if kytario:
                    size = max(c["size"] for c in rc)
                    labels = [c for c in rc if c["size"] < 0.58]
                    rest = [c for c in rc if c["size"] >= 0.58]
                    if labels:
                        songs[-1]["rows"].append(("label", text_of(labels).strip().replace(" ", ""), row["top"]))
                        if not rest:
                            continue
                        rc = rest
                        t = text_of(rc).strip()
                    if 0.58 <= size < 0.66:
                        songs[-1]["rows"].append(("comment", t.strip("() "), row["top"]))
                        continue
                    kind = "chords" if is_chord_tokens(tokens_of(rc)) else "lyric"
                else:
                    font = rc[0]["fontname"]
                    if "Bold" in font:
                        songs.append({"title": t, "artist": "", "rows": []})
                        continue
                    if "Italic" in font:
                        songs[-1]["rows"].append(("label", t, row["top"]))
                        continue
                    kind = "chords" if is_chord_tokens(tokens_of(rc)) else "lyric"
                songs[-1]["rows"].append((kind, rc, row["top"]))
    return [build(s, kytario) for s in songs]


def build(song, kytario):
    """rows -> list of sections {label, lines, repeat}."""
    rows = song["rows"]
    # Kytario labels sit beside the lyric row; move each before its chord row
    if kytario:
        fixed = []
        for kind, data, top in rows:
            if kind == "label" and fixed and fixed[-1][0] == "chords" and top - fixed[-1][2] < 12:
                fixed.insert(len(fixed) - 1, (kind, data, top))
            else:
                fixed.append((kind, data, top))
        rows = fixed
    sections, cur, pending = [], None, None
    comments = []

    def new(label):
        nonlocal cur
        cur = {"label": label, "lines": []}
        sections.append(cur)

    for kind, data, top in rows:
        if kind == "comment":
            comments.append(data)
            continue
        if kind == "label":
            if pending:
                cur["lines"].append(chord_line(pending[0]))
                pending = None
            label, _, rest = data.partition(":")
            if rest.strip() and is_chord_tokens([(t, 0) for t in rest.split()]):
                new(normalize_label(label))
                cur["lines"].append(" ".join(f"[{t}]" if CHORD.match(t) else t for t in rest.split()))
            else:
                new(normalize_label(data))
            continue
        if cur is None:
            new("")
        if kind == "chords":
            if pending:
                cur["lines"].append(chord_line(pending[0]))
            pending = (data, top)
            continue
        text = text_of(data).strip()
        if REPEAT.match(text):
            if pending:
                cur["lines"].append(chord_line(pending[0]))
                pending = None
            sections.append({"label": normalize_label(text), "lines": [], "repeat": True})
            cur = sections[-1]
            continue
        if pending and top - pending[1] < 16:
            # strip leading/trailing spaces but keep chord positions relative
            lc = data
            while lc and lc[0]["text"].isspace():
                lc = lc[1:]
            cur["lines"].append(merge([t for t in tokens_of(pending[0]) if CHORD.match(t[0])], lc).strip())
        else:
            if pending:
                cur["lines"].append(chord_line(pending[0]))
            cur["lines"].append(text)
        pending = None
    if pending:
        cur["lines"].append(chord_line(pending[0]))
    # main.pdf: a label with no content is a repeat of that part
    for s in sections:
        if not s["lines"] and s["label"]:
            s["repeat"] = True
    return {"title": song["title"], "artist": song["artist"], "comments": comments,
            "sections": [s for s in sections if s["lines"] or s.get("repeat")]}


def normalize_label(label):
    label = label.strip().rstrip(":")
    if m := re.fullmatch(r"(\d+)\.?", label):
        return f"Sloka {m[1]}"
    if m := re.fullmatch(r"(?:Ref(?:rén)?|R)\.?\s*(\d*)\.?", label):
        return f"Refrén {m[1]}".strip()
    return label


# --- filling chords into later verses ---------------------------------------

VOWELS = "aeiouyáéěíóúůýAEIOUYÁÉĚÍÓÚŮÝ"
LINE_RE = re.compile(r"\[([^\]\[\s]+)\]")
TRAIL = " ,.;:!?"


def kind_of(label):
    return re.sub(r"\s*\d+$", "", re.sub(r"\s*\(.*?\)", "", label))  # "Refrén 2 (2×)" -> "Refrén"


def split_line(line):
    """'[Am]Hello [C]world' -> ('Hello world', [(0,'Am'), (6,'C')])"""
    text, chords = "", []
    pos = 0
    for m in LINE_RE.finditer(line):
        text += line[pos:m.start()]
        chords.append((len(text), m[1]))
        pos = m.end()
    return text + line[pos:], chords


def syllables(text):
    """Start index of each syllable (onset before each vowel group)."""
    starts, i = [], 0
    while i < len(text):
        if text[i] in VOWELS:
            # onset: whole consonant cluster at word start, else one consonant ("ch" counts as one)
            k = i
            while k > 0 and text[k - 1].isalpha() and text[k - 1] not in VOWELS:
                k -= 1
            if k > 0 and text[k - 1].isalpha() and k < i:
                k = i - 2 if text[i - 2:i].lower() == "ch" else i - 1
            starts.append(k)
            while i < len(text) and text[i] in VOWELS:
                i += 1
        else:
            i += 1
    return starts


def fill_line(template, target):
    t_text, t_chords = split_line(template)
    if not t_chords:
        return target
    src = syllables(t_text)
    dst = syllables(target)
    if not src or not dst:
        return target
    inserts = []
    for pos, name in t_chords:
        if pos >= len(t_text.rstrip(TRAIL)):  # chord after the text -> end of line
            inserts.append((len(target.rstrip(TRAIL)), name))
            continue
        k = min(range(len(src)), key=lambda n: (abs(src[n] - pos), -src[n]))  # nearest syllable, ties go right
        k = round(k * (len(dst) - 1) / max(len(src) - 1, 1)) if len(src) != len(dst) else k
        inserts.append((dst[min(k, len(dst) - 1)], name))
    out = target.rstrip()
    # insert right to left; equal spots keep template order
    for _, (idx, name) in sorted(enumerate(inserts), key=lambda p: (p[1][0], p[0]), reverse=True):
        out = out[:idx] + f"[{name}]" + out[idx:]
    return out


def snap(line):
    """Move a chord sitting inside a syllable onset ("b[C]řehům") to the syllable start."""
    text, chords = split_line(line)
    starts = syllables(text)
    moved = []
    for pos, name in chords:
        if pos >= len(text.rstrip(TRAIL)):  # "prohýří[Hmi]," -> "prohýří,[Hmi]"
            pos = len(text)
        for st in starts:
            v = next((i for i in range(st, len(text)) if text[i] in VOWELS), st)
            if st < pos <= v:
                pos = st
        moved.append((pos, name))
    out = text
    for _, (pos, name) in sorted(enumerate(moved), key=lambda p: (p[1][0], p[0]), reverse=True):
        out = out[:pos] + f"[{name}]" + out[pos:]
    return out


def has_chords(line):
    return "[" in line


def complete(song):
    secs = song["sections"]
    for s in secs:
        s["lines"] = [snap(ln) for ln in s["lines"]]
    # 1. expand repeats ("Refrén" with no text) from the last part with that label
    for i, s in enumerate(secs):
        if s.get("repeat"):
            src = next((p for p in reversed(secs[:i]) if p["label"] == s["label"] and p["lines"] and not p.get("repeat")), None) \
                or next((p for p in reversed(secs[:i]) if kind_of(p["label"]) == kind_of(s["label"]) and p["lines"] and not p.get("repeat")), None) \
                or next((p for p in secs[i + 1:] if kind_of(p["label"]) == kind_of(s["label"]) and p["lines"] and not p.get("repeat")), None)
            s["lines"] = list(src["lines"]) if src else []
            s["repeat"] = False
            s["label"] = s["label"] or (src and src["label"]) or ""
    # 2. lines without chords get them from the first chorded part of the same kind
    #    (its leading chorded lines, cycled - also fills a lone part chorded only at the top)
    for s in secs:
        tpl = next((p for p in secs if kind_of(p["label"]) == kind_of(s["label"]) and p["lines"] and has_chords(p["lines"][0])
                    and syllables(split_line(p["lines"][0])[0])), None)
        if not tpl:
            continue
        lead = list(itertools.takewhile(has_chords, tpl["lines"]))
        s["lines"] = [ln if has_chords(ln) or not ln.strip() else fill_line(lead[n % len(lead)], ln)
                      for n, ln in enumerate(s["lines"])]
    return song


def to_chordpro(song):
    out = [f"{{title: {song['title']}}}"]
    if song["artist"]:
        out.append(f"{{artist: {song['artist']}}}")
    for c in song["comments"]:
        out.append(f"{{comment: {c}}}")
    for s in song["sections"]:
        out.append("")
        if s["label"]:
            out.append(f"{{label: {s['label']}}}")
        out.extend(s["lines"])
    return "\n".join(out) + "\n"


def slug(title):
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def demo():
    assert fill_line("[Dmi]Každé jaro [Ami]z velké dáli", "Pod střechou se uhnízdily") \
        == "[Dmi]Pod střechou se [Ami]uhnízdily"
    assert snap("Jen tři k[F]říže z b") == "Jen tři [F]kříže z b"
    assert snap("pro[Am]kla") == "pro[Am]kla" and snap("a m[D]arky") == "a [D]marky"
    assert split_line("[A]ab [C]c") == ("ab c", [(0, "A"), (3, "C")])
    assert normalize_label("2.") == "Sloka 2" and normalize_label("Ref1") == "Refrén 1"


if __name__ == "__main__":
    demo()
    out = Path(__file__).resolve().parent.parent / "songs"
    chords = lambda song: sum(ln.count("[") for s in song["sections"] for ln in s["lines"])
    best = {}
    for pdf in sys.argv[1:]:
        for song in parse(pdf):
            key = slug(song["title"])
            old = best.get(key)
            if song["sections"] and (not old or chords(song) > chords(old)):  # duplicate: keep the one with more chords
                song["artist"] = song["artist"] or (old and old["artist"]) or ""
                best[key] = song
            elif old:
                old["artist"] = old["artist"] or song["artist"]
    for key, song in best.items():
        (out / f"{key}.cho").write_text(to_chordpro(complete(song)), encoding="utf-8")
    print(len(best), "songs")
