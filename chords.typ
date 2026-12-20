#import "@preview/chordx:0.8.0": chart-chord, single-chord

// Guitar chord shapes: name -> (tabs, fingers). Order: low E to high e string.
// Czech notation: "B" = B-flat, "H" = B natural, "mi" suffix = minor.
#let shapes = (
  "C": (tabs: "x32o1o", fingers: "n32n1n"),
  "Cmaj7": (tabs: "x32ooo", fingers: "n32ooo"),
  "Cmaj": (tabs: "x32ooo", fingers: "n32ooo"),
  "D": (tabs: "xxo232", fingers: "nnn132"),
  "D7": (tabs: "xxo212", fingers: "nno213"),
  "Dmi": (tabs: "xxo231", fingers: "ooo231"),
  "Dm": (tabs: "xxo231", fingers: "ooo231"),
  "Dmi7": (tabs: "xxo211", fingers: "nno211"),
  "E": (tabs: "o221oo", fingers: "o231oo"),
  "E7": (tabs: "o2o1oo", fingers: "o2o1oo"),
  "Emi": (tabs: "o22ooo", fingers: "o23ooo"),
  "Em": (tabs: "o22ooo", fingers: "o23ooo"),
  "F": (tabs: "133211", fingers: "134211"),
  "F#": (tabs: "244322", fingers: "134211"),
  "F#7": (tabs: "242322", fingers: "131211"),
  "Fmaj7": (tabs: "xx3210", fingers: "nn321o"),
  "G": (tabs: "32ooo3", fingers: "21ooo3"),
  "G7": (tabs: "32ooo1", fingers: "32ooo1"),
  "G#": (tabs: "466544", fingers: "134211"),
  "Gmi": (tabs: "355333", fingers: "134111"),
  "Gm": (tabs: "355333", fingers: "134111"),
  "A": (tabs: "xo222o", fingers: "no123o"),
  "A2": (tabs: "xo22oo", fingers: "no23oo"),
  "A7":(tabs: "xo2o2o", fingers: "no2o3o"),
  "Ami": (tabs: "xo221o", fingers: "oo231o"),
  "Am": (tabs: "xo221o", fingers: "oo231o"),
  "B": (tabs: "x13331", fingers: "n13331"),
  "Bb": (tabs: "x13331", fingers: "n13331"),
  "H": (tabs: "x24442", fingers: "n13331"),
  "Hmi": (tabs: "x24432", fingers: "n13421"),
  "Hm": (tabs: "x24432", fingers: "n13421"),
  "B7": (tabs: "x212oo", fingers: "n213oo"),
  "H7": (tabs: "x212oo", fingers: "n213oo"),
  "C7": (tabs: "x3231o", fingers: "n3241o"),
  "Csus4": (tabs: "x33o11", fingers: "n34o11"),
  "C/H": (tabs: "x2o01o", fingers: "n2oo1o"),
  "C#": (tabs: "x13331", fingers: "n13331", fret: 4),
  "C#m": (tabs: "x13321", fingers: "n13421", fret: 4),
  "C#mi": (tabs: "x13321", fingers: "n13421", fret: 4),
  "Em7": (tabs: "o2oooo", fingers: "o2oooo"),
  "Emi7": (tabs: "o2oooo", fingers: "o2oooo"),
  "F#m": (tabs: "244222", fingers: "134111"),
  "F#mi": (tabs: "244222", fingers: "134111"),
  "Am7": (tabs: "xo2o1o", fingers: "no2o1o"),
  "Ami7": (tabs: "xo2o1o", fingers: "no2o1o"),
  "Asus2": (tabs: "xo22oo", fingers: "no23oo"),
)

#let used-chords = state("used-chords", ())

// Wraps single-chord and records the chord name for the chord index page.
// `pos` places the chord over the n-th character of the body (e.g. `pos: [6]`);
// an empty body (`#ch[][A]`) gives a chord after the last word of a line.
#let plain-text(c) = {
  if c.has("text") { c.text } else if c.has("children") { c.children.map(plain-text).join() } else { "" }
}

#let ch(body, name, pos: []) = {
  // Flatten so escaped names like `[F\#]` (a sequence, not plain text) still work.
  let label = plain-text(name)
  name = [#label]
  // Index under the bare chord, e.g. "H7(-)" -> "H7".
  let key = label.replace(regex("\(.*\)$"), "")
  used-chords.update(u => if key in u { u } else { u + (key,) })
  if body == [] { body = hide[I] }
  single-chord(body, name, pos)
}

// Renders a grid of chord diagrams for every chord used via `ch` so far.
#let chord-index(design: "round", size: 1.2em) = context {
  let names = used-chords.get()
  if names.len() == 0 { return }
  heading(numbering: none)[Použité akordy]
  grid(
    columns: 4,
    row-gutter: 1.5em,
    column-gutter: 1em,
    ..names.map(n => {
      let shape = shapes.at(n, default: none)
      if shape == none {
        [#n \ (neznámý tvar)]
      } else {
        chart-chord(design: design, size: size, tabs: shape.tabs, fingers: shape.fingers, fret: shape.at("fret", default: none))[#n]
      }
    })
  )
}

// Performer shown under the song title: `#artist[Karel Kryl]`
#let artist-line(name) = block(above: -0.4em, below: 1em, text(style: "italic", fill: luma(90))[#name])
#let artist = artist-line

// One verse / chorus: label in italics, never split across columns or pages.
#let part(label, body) = block(breakable: false, below: 1.1em, {
  if label != [] { text(style: "italic", fill: luma(70), label); linebreak() }
  body
})

// A whole song: title and artist across the page, the parts in two columns.
// The font shrinks (11 pt down to 6 pt) until the parts, packed column by column,
// fit on one page: `#song(title: [..], artist: [..])[part][part]...`
#let song(title: [], artist: [], ..parts) = {
  let parts = parts.pos()
  let header = { heading(outlined: false, title); if artist != [] { artist-line(artist) } }
  heading(title)
  if artist != [] { artist-line(artist) }
  layout(size => {
    let gutter = 1.6em
    let colw = (size.width - gutter).to-absolute() / 2
    let avail = (size.height - measure(block(width: size.width, header)).height - 1.2em).to-absolute()
    // Columns needed at font size fs (parts are never split).
    let cols(fs) = {
      let (col, used) = (1, 0pt)
      for p in parts {
        let h = measure(block(width: colw, text(size: fs, p))).height
        if used > 0pt and used + h > avail { col += 1; used = 0pt }
        used += h + 1.1 * fs
      }
      col
    }
    // One page if readable (>= 7pt), otherwise two pages at a larger size.
    let sizes = (11, 10.5, 10, 9.5, 9, 8.5, 8, 7.5, 7, 6.5, 6, 5.5)
    let fs = none
    for s in sizes.filter(s => s >= 7) {
      if cols(s * 1pt) <= 2 { fs = s * 1pt; break }
    }
    if fs == none {
      fs = 5.5pt
      for s in sizes { if cols(s * 1pt) <= 4 { fs = s * 1pt; break } }
    }
    columns(2, gutter: gutter, text(size: fs, parts.join()))
  })
}
