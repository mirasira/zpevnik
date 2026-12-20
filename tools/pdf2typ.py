"""Convert a chord-sheet PDF (or column-aligned .txt) into a draft song file.

Usage:
    pip install pymupdf
    python tools/pdf2typ.py pdfs/some-song.pdf            # writes songs/some-song.typ
    python tools/pdf2typ.py pdfs/some-song.pdf -o out.typ

Chords are placed over the letter they sit above in the source, using the
PDF's word coordinates. The result is a draft: check section labels, repeated
refrains and crowded chord runs by hand, then add the song to main.typ.
"""
import argparse
import os
import re
import sys

CHORD = re.compile(
    r'^\(?[A-H][#b]?(mi7|m7|mi|m|maj7?|7|2|6|9|sus4|sus2|dim|add9)?'
    r'(\([A-H-]\)|\(-\))?\)?,?$'
)
FOOTER = re.compile(r'^(Tisk ze stránek|Tištěno z|Powered by|Page \d+/\d+)')
BS = chr(92)


def is_chord_line(line):
    tokens = line.split()
    return bool(tokens) and all(CHORD.match(t) for t in tokens)


def esc(text):
    """Escape characters that have a meaning in Typst markup."""
    return ''.join(BS + c if c in '#*_$@<>[]`' + BS else c for c in text)


def chord_name(name):
    return name.rstrip(',').replace('#', BS + '#')


def merge(chord_line, lyric):
    """Attach each chord in `chord_line` to the lyric word below it."""
    words = [(m.start(), m.end()) for m in re.finditer(r'\S+', lyric)]
    attached = {}
    tail = []
    for m in re.finditer(r'\S+', chord_line):
        col, name = m.start(), m.group()
        idx = next((k for k, (s, e) in enumerate(words) if s <= col < e), None)
        if idx is None:
            # In a gap: belongs to the next word, or trails after the line.
            later = [k for k, (s, e) in enumerate(words) if s > col]
            if not later:
                tail.append(name)
                continue
            idx, off = later[0], 0
        else:
            off = col - words[idx][0]
            if off <= 1:
                off = 0
        attached.setdefault(idx, []).append((off, name))

    out = []
    for k, (s, e) in enumerate(words):
        word = lyric[s:e]
        chords = sorted(attached.get(k, []))
        if not chords:
            out.append(esc(word))
        elif len(chords) == 1:
            off, name = chords[0]
            pos = f'(pos: [{off + 1}])' if off else ''
            out.append(f'#ch{pos}[{esc(word)}][{chord_name(name)}]')
        else:
            seg = esc(word[:chords[0][0]])
            for i, (off, name) in enumerate(chords):
                end = chords[i + 1][0] if i + 1 < len(chords) else len(word)
                seg += f'#ch[{esc(word[off:end])}][{chord_name(name)}]'
            out.append(seg)
    line = ' '.join(out)
    for name in tail:
        line += f' #ch[][{chord_name(name)}]'
    return line


def pdf_rows(path):
    """Rebuild monospace text rows from the PDF's word coordinates."""
    import pymupdf

    rows = []
    for page in pymupdf.open(path):
        words = page.get_text('words')
        if not words:
            continue
        widths = sorted((w[2] - w[0]) / len(w[4]) for w in words if len(w[4]) > 2)
        cw = widths[len(widths) // 2]
        ox = min(w[0] for w in words)
        lines = []
        for w in sorted(words, key=lambda w: (round(w[1]), w[0])):
            if lines and abs(lines[-1][0] - w[1]) < 2:
                lines[-1][1].append(w)
            else:
                lines.append([w[1], [w]])
        for _, ws in lines:
            row = ''
            for w in sorted(ws, key=lambda w: w[0]):
                col = round((w[0] - ox) / cw)
                row += ' ' * (col - len(row)) if len(row) < col else (' ' if row else '')
                row += w[4]
            rows.append(row)
    return rows


def label(line):
    """Turn source markers like "1.", "R:", "*:" into section labels."""
    m = re.match(r'^(\d+)\.\s*(.*)$', line)
    if m:
        return f'_Sloka {m[1]}_', m[2]
    m = re.match(r'^(R|Ref|Refrén)\.?:?\s*(.*)$', line)
    if m and (line.startswith(('R:', 'R.', 'Ref'))):
        return '_Refrén_', m[2]
    if line.startswith('*:'):
        return '_Předrefrén_', line[2:].strip()
    return None, line


def convert(rows):
    title = None
    artist = ''
    body = []
    i = 0
    while i < len(rows):
        raw = rows[i]
        if not raw.strip() or FOOTER.match(raw.strip()):
            i += 1
            continue
        if title is None:
            title, _, artist = ' '.join(raw.split()).partition(' - ')
            artist = artist.strip(' -')
            i += 1
            continue
        if is_chord_line(raw):
            j = i + 1
            while j < len(rows) and not rows[j].strip():
                j += 1
            if j < len(rows) and not is_chord_line(rows[j]) and not FOOTER.match(rows[j].strip()):
                lyric = rows[j]
                head, rest = label(lyric.strip())
                if head:
                    # Blank out the marker so chord columns still line up.
                    cut = len(lyric) - len(lyric.lstrip()) + len(lyric.strip()) - len(rest)
                    lyric = ' ' * cut + lyric[cut:]
                    body.append((head, None))
                body.append((None, merge(raw, lyric)))
                i = j + 1
                continue
            body.append((None, '_Akordy:_ ' + esc(' '.join(raw.split()))))
            i += 1
            continue
        head, rest = label(raw.strip())
        if head:
            body.append((head, None))
        if rest:
            body.append((None, esc(rest)))
        i += 1

    out = ['#import "../chords.typ": ch, artist', '', f'= {esc(title or "Bez názvu")}']
    out += [f'#artist[{esc(artist)}]', ''] if artist else ['']
    block = []
    for head, line in body:
        if head:
            if block:
                out += [' \\\n'.join(block), '']
                block = []
            out += [head, '']
        else:
            block.append(line)
    if block:
        out.append(' \\\n'.join(block))
    return '\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source', help='PDF or column-aligned .txt chord sheet')
    ap.add_argument('-o', '--output', help='output .typ path (default: songs/<name>.typ)')
    args = ap.parse_args()

    if args.source.lower().endswith('.pdf'):
        rows = pdf_rows(args.source)
    else:
        rows = [l.rstrip('\n') for l in open(args.source, encoding='utf8')]

    name = os.path.splitext(os.path.basename(args.source))[0].lower().replace('_', '-')
    out = args.output or os.path.join(os.path.dirname(__file__), '..', 'songs', name + '.typ')
    if os.path.exists(out) and not args.output:
        sys.exit(f'{out} already exists; pass -o to choose another path')
    with open(out, 'w', encoding='utf8', newline='\n') as f:
        f.write(convert(rows))
    print(f'wrote {os.path.normpath(out)}')


if __name__ == '__main__':
    main()
