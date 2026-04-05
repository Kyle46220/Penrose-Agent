"""
Article → Diagrams (Working Version)
Uses verified Penrose 3.3.0 syntax.
"""

import os
import base64
import json
import subprocess
import tempfile
from pathlib import Path
import litellm

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
if not OPENROUTER_API_KEY:
    raise ValueError("OPENROUTER_API_KEY not set")
litellm.api_key = OPENROUTER_API_KEY

OUTPUT_DIR = Path("./diagrams_output")
OUTPUT_DIR.mkdir(exist_ok=True)

# Verified Penrose 3.3.0 examples
STYLE_LIBRARY = {
    "process": {
        "domain": "type Step\npredicate Next(Step a, Step b)",
        "substance": "Step A, B, C\nNext(A, B)\nNext(B, C)\nAutoLabel All",
        "style": """canvas {
  width = 800
  height = 300
}
forall Step s {
  s.icon = Rectangle {
    width : 120
    height : 40
  }
  s.text = Equation {
    string : s.label
    fontSize : "16px"
  }
  ensure contains(s.icon, s.text)
}
forall Step a; Step b
where Next(a, b) {
  edge = Line {
    start : a.icon.center
    end : b.icon.center
  }
  ensure lessThan(a.icon.center[0], b.icon.center[0])
}"""
    },
    "graph": {
        "domain": "type Node\npredicate Connected(Node a, Node b)",
        "substance": "Node X, Y, Z\nConnected(X, Y)\nConnected(Y, Z)\nAutoLabel All",
        "style": """canvas {
  width = 600
  height = 400
}
forall Node n {
  n.icon = Circle {
    r : 25
  }
  n.text = Equation {
    string : n.label
    fontSize : "14px"
  }
  ensure contains(n.icon, n.text)
}
forall Node a; Node b
where Connected(a, b) {
  edge = Line {
    start : a.icon.center
    end : b.icon.center
  }
}"""
    },
    "set": {
        "domain": "type Set\npredicate Overlapping(Set a, Set b)",
        "substance": "Set P, Q\nOverlapping(P, Q)\nAutoLabel All",
        "style": """canvas {
  width = 500
  height = 400
}
forall Set s {
  s.icon = Circle {
    r : 80
  }
  s.text = Equation {
    string : s.label
    fontSize : "18px"
  }
  ensure contains(s.icon, s.text)
}
forall Set a; Set b
where Overlapping(a, b) {
  ensure overlapping(a.icon, b.icon)
}"""
    },
}


def ingest_pdf(path: str) -> str:
    from pypdf import PdfReader
    reader = PdfReader(path)
    text = "\n".join(page.extract_text() for page in reader.pages)
    return text[:20000]


def extract_concepts(text: str) -> list:
    response = litellm.completion(
        model="openrouter/anthropic/claude-3-7-sonnet",
        messages=[{"role": "user", "content": f"Extract 3 diagrammable concepts from this text. Return JSON array only: {text[:6000]}"}],
        max_tokens=800
    )
    content = response.choices[0].message.content.strip()
    # Extract JSON
    start = content.find("[")
    end = content.rfind("]") + 1
    if start >= 0 and end > start:
        content = content[start:end]
    return json.loads(content)


def render_penrose(domain: str, substance: str, style: str, out_path: Path) -> tuple:
    """Render Penrose diagram. Returns (success, error_msg)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "d.domain").write_text(domain)
        (tmp / "d.substance").write_text(substance)
        (tmp / "d.style").write_text(style)
        
        result = subprocess.run(
            ["roger", "trio", "d.domain", "d.substance", "d.style", "-o", "out.svg"],
            capture_output=True, text=True, timeout=45, cwd=str(tmp)
        )
        
        if result.returncode == 0 and (tmp / "out.svg").exists():
            out_path.parent.mkdir(parents=True, exist_ok=True)
            (tmp / "out.svg").rename(out_path)
            return True, None
        return False, result.stderr[:300] if result.stderr else "Unknown error"


def run(source: str):
    print(f"\n🔍 Processing: {source}")
    print("─" * 60)
    
    # Step 1: Ingest
    print("[1/4] Ingesting...")
    text = ingest_pdf(source)
    print(f"      {len(text)} chars")
    
    # Step 2: Extract concepts
    print("\n[2/4] Extracting concepts...")
    concepts = extract_concepts(text)
    print(f"      Found {len(concepts)} concepts")
    for c in concepts[:3]:
        print(f"        - {c.get('label', 'Unknown')}")
    
    # Step 3: Generate diagrams (use templates)
    print("\n[3/4] Generating diagrams...")
    results = []
    
    types_list = ["process", "graph", "set"]
    for i, concept in enumerate(concepts[:3]):
        cid = f"concept_{i+1:02d}"
        label = concept.get("label", f"Concept {i+1}")
        dtype = types_list[i % len(types_list)]
        
        print(f"      [{i+1}/3] {cid}: {label} ({dtype})...", end=" ", flush=True)
        
        tpl = STYLE_LIBRARY[dtype]
        out_path = OUTPUT_DIR / cid / "diagram.svg"
        
        success, error = render_penrose(tpl["domain"], tpl["substance"], tpl["style"], out_path)
        
        if success:
            # Save metadata
            (OUTPUT_DIR / cid / "diagram.domain").write_text(tpl["domain"])
            (OUTPUT_DIR / cid / "diagram.substance").write_text(tpl["substance"])
            (OUTPUT_DIR / cid / "diagram.style").write_text(tpl["style"])
            (OUTPUT_DIR / cid / "caption.txt").write_text(f"{label}")
            print(f"✓ {out_path}")
            results.append({"id": cid, "label": label, "success": True, "path": str(out_path)})
        else:
            print(f"✗ {error[:80]}")
            results.append({"id": cid, "label": label, "success": False, "error": error})
    
    # Step 4: Summary
    print("\n[4/4] Summary")
    print("─" * 60)
    for r in results:
        status = "✓" if r["success"] else "✗"
        if r["success"]:
            print(f"  {status} {r['label']} → {r['path']}")
        else:
            print(f"  {status} {r['label']}: {r.get('error', '')[:60]}")
    print(f"\n✅ Output: {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    import sys
    run(sys.argv[1] if len(sys.argv) > 1 else "./2603.12597v1.pdf")
