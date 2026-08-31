#import "@preview/chordx:0.8.0": chart-chord, single-chord

// Guitar chord shapes: name -> (tabs, fingers). Order: low E to high e string.
// Czech notation: "B" = B-flat, "H" = B natural, "mi" suffix = minor.
#let shapes = (
  "C": (tabs: "x32o1o", fingers: "n32n1n"),
  "D": (tabs: "xxo232", fingers: "nnn132"),
  "Dmi": (tabs: "xxo231", fingers: "ooo231"),
  "E": (tabs: "o221oo", fingers: "o231oo"),
  "Emi": (tabs: "o22ooo", fingers: "o23ooo"),
  "F": (tabs: "133211", fingers: "134211"),
  "G": (tabs: "32ooo3", fingers: "21ooo3"),
  "A": (tabs: "xo222o", fingers: "no123o"),
  "Ami": (tabs: "xo221o", fingers: "oo231o"),
  "B": (tabs: "x13331", fingers: "n13331"),
  "H": (tabs: "x24442", fingers: "n13331"),
  "B7": (tabs: "x212oo", fingers: "n213oo"),
)

#let used-chords = state("used-chords", ())

// Wraps single-chord and records the chord name for the chord index page.
#let ch(body, name) = {
  let key = name.text
  used-chords.update(u => if key in u { u } else { u + (key,) })
  single-chord(body, name, [])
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
