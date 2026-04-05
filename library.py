"""
styles/library.py  —  Verified examples from official Penrose tutorials

Sources:
  - https://github.com/penrose/penrose/blob/main/packages/examples/src/tutorials/solutions/tutorial2.md
  - https://github.com/penrose/penrose/blob/main/packages/examples/src/set-theory-domain/functions.domain
  - https://github.com/penrose/penrose/wiki/Example-diagrams

Penrose 3.3.0 syntax:
  - canvas { width = 400 height = 400 }  (newlines between properties, no semicolons)
  - shape assignment: x.icon = ShapeType { }
  - shape properties: propName : value  (colon, not equals)
  - fontSize : "32px"  (quoted string)
  - Constraints: ensure contains(a, b), ensure disjoint(a, b), ensure overlapping(a, b, padding)
  - Objectives: encourage norm(a.center - b.center) == 0
"""

PENROSE_LIBRARY: dict[str, dict[str, str]] = {

    # ── SET / VENN (from official tutorial) ───────────────────────────────────
    "set": {
        "domain": """\
type Set
predicate Disjoint(Set s1, Set s2)
predicate Intersecting(Set s1, Set s2)
predicate Subset(Set s1, Set s2)
""",
        "substance": """\
Set A, B
Intersecting(A, B)
AutoLabel All
""",
        "style": """\
canvas {
  width = 800
  height = 700
}

forall Set x {
  x.icon = Circle {
    strokeWidth : 0
  }
  ensure x.icon.r > 25
  ensure x.icon.r < 150
}

forall Set x; Set y
where Intersecting(x, y) {
  ensure overlapping(x.icon, y.icon, -15)
}
""",
    },

    # ── DISJOINT SETS (from official tutorial) ────────────────────────────────
    "disjoint": {
        "domain": """\
type Set
predicate Disjoint(Set s1, Set s2)
""",
        "substance": """\
Set A, B, C
Disjoint(A, B)
Disjoint(B, C)
Disjoint(A, C)
AutoLabel All
""",
        "style": """\
canvas {
  width = 800
  height = 700
}

forall Set x {
  x.icon = Circle {
    strokeWidth : 0
  }
  ensure x.icon.r > 25
  ensure x.icon.r < 200
}

forall Set x; Set y
where Disjoint(x, y) {
  ensure disjoint(x.icon, y.icon, 15)
}
""",
    },

    # ── GRAPH / NETWORK (from penrose wiki examples) ──────────────────────────
    "graph": {
        "domain": """\
type Node
type Edge
predicate Connected(Node n1, Node n2)
""",
        "substance": """\
Node A, B, C, D
Connected(A, B)
Connected(B, C)
Connected(C, D)
Connected(A, D)
AutoLabel All
""",
        "style": """\
canvas {
  width = 800
  height = 600
}

forall Node n {
  n.icon = Circle {
    r : 30
    fillColor : #4A90D9
    strokeColor : #2C5F8A
    strokeWidth : 2
  }
  n.text = Equation {
    string : n.label
    fontSize : "20px"
    fillColor : #FFFFFF
  }
  ensure contains(n.icon, n.text)
}

forall Node a; Node b
where Connected(a, b) {
  edge = Line {
    start : a.icon.center
    end : b.icon.center
    strokeColor : #888888
    strokeWidth : 2
  }
}
""",
    },

    # ── TREE / HIERARCHY (adapted from set-theory tree example) ───────────────
    "tree": {
        "domain": """\
type Node
predicate Parent(Node parent, Node child)
""",
        "substance": """\
Node root, left, right, ll, lr
Parent(root, left)
Parent(root, right)
Parent(left, ll)
Parent(left, lr)
AutoLabel All
""",
        "style": """\
canvas {
  width = 800
  height = 600
}

forall Node n {
  n.icon = Circle {
    r : 24
    fillColor : #F0F4FF
    strokeColor : #4A90D9
    strokeWidth : 2
  }
  n.text = Equation {
    string : n.label
    fontSize : "18px"
    fillColor : #1A1A2E
  }
  ensure contains(n.icon, n.text)
}

forall Node p; Node c
where Parent(p, c) {
  edge = Line {
    start : p.icon.center
    end : c.icon.center
    strokeColor : #AAAAAA
    strokeWidth : 1.5
  }
  ensure lessThan(p.icon.center[1], c.icon.center[1])
}
""",
    },

    # ── PROCESS / SEQUENCE (linear layout) ────────────────────────────────────
    "process": {
        "domain": """\
type Step
predicate Next(Step s1, Step s2)
""",
        "substance": """\
Step S1, S2, S3, S4
Next(S1, S2)
Next(S2, S3)
Next(S3, S4)
AutoLabel All
""",
        "style": """\
canvas {
  width = 900
  height = 300
}

forall Step s {
  s.box = Rectangle {
    width : 140
    height : 50
    fillColor : #EEF4FF
    strokeColor : #4A90D9
    strokeWidth : 2
  }
  s.text = Equation {
    string : s.label
    fontSize : "16px"
    fillColor : #1A1A2E
  }
  ensure contains(s.box, s.text)
}

forall Step a; Step b
where Next(a, b) {
  arrow = Line {
    start : a.box.center
    end : b.box.center
    strokeColor : #555555
    strokeWidth : 2
  }
  ensure lessThan(a.box.center[0], b.box.center[0])
  ensure disjoint(a.box, b.box, 20)
}
""",
    },

    # ── CONTAINMENT / ARCHITECTURE ────────────────────────────────────────────
    "containment": {
        "domain": """\
type Component
predicate Contains(Component outer, Component inner)
""",
        "substance": """\
Component System, ModuleA, ModuleB
Contains(System, ModuleA)
Contains(System, ModuleB)
AutoLabel All
""",
        "style": """\
canvas {
  width = 800
  height = 700
}

forall Component c {
  c.box = Rectangle {
    width : 200
    height : 100
    fillColor : #F8F9FA
    strokeColor : #6C757D
    strokeWidth : 2
  }
  c.text = Equation {
    string : c.label
    fontSize : "18px"
    fillColor : #212529
  }
  ensure contains(c.box, c.text)
}

forall Component outer; Component inner
where Contains(outer, inner) {
  ensure contains(outer.box, inner.box)
}
""",
    },

    # ── SUBSET (from set theory tutorial) ─────────────────────────────────────
    "subset": {
        "domain": """\
type Set
predicate Subset(Set s1, Set s2)
""",
        "substance": """\
Set A, B, C
Subset(B, A)
Subset(C, B)
AutoLabel All
""",
        "style": """\
canvas {
  width = 800
  height = 700
}

forall Set x {
  x.icon = Circle {
    strokeWidth : 2
    strokeColor : #4A90D9
    fillColor : rgba(74, 144, 217, 0.1)
  }
  x.text = Equation {
    string : x.label
    fontSize : "24px"
  }
  ensure contains(x.icon, x.text)
}

forall Set x; Set y
where Subset(x, y) {
  ensure contains(y.icon, x.icon, 10)
  layer x.icon above y.icon
}
""",
    },
}


def get_style(diagram_type: str) -> dict[str, str]:
    """Return domain/substance/style for a given diagram type."""
    return PENROSE_LIBRARY.get(diagram_type, PENROSE_LIBRARY["graph"])


def list_types() -> list[str]:
    return list(PENROSE_LIBRARY.keys())


if __name__ == "__main__":
    print("Available diagram types:", list_types())
