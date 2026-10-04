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
        chart-chord(design: design, size: size, tabs: shape.tabs, fingers: shape.fingers)[#n]
      }
    })
  )
}
