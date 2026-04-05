"""
Article → Diagrams Agent (Direct Version)
Bypasses ADK agent chaining issues by using direct function calls.
"""

import os
import base64
import json
import subprocess
import tempfile
from pathlib import Path
import litellm

# ── Config ────────────────────────────────────────────────────────────────────
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
if not OPENROUTER_API_KEY:
    raise ValueError("OPENROUTER_API_KEY not set")

litellm.api_key = OPENROUTER_API_KEY

OUTPUT_DIR = Path("./diagrams_output")
OUTPUT_DIR.mkdir(exist_ok=True)

# ── Penrose Style Library ─────────────────────────────────────────────────────
STYLE_LIBRARY = {
    "set": {
        "domain": "type Set\npredicate Intersecting(Set s1, Set s2)",
        "substance": "Set A, B\nIntersecting(A, B)\nAutoLabel All",
        "style": """canvas {
  width = 800
  height = 700
}
forall Set x {
  x.icon = Circle { strokeWidth : 0 }
  ensure x.icon.r > 25
  ensure x.icon.r < 150
}
forall Set x; Set y
where Intersecting(x, y) {
  ensure overlapping(x.icon, y.icon, -15)
}"""
    },
    "graph": {
        "domain": "type Node\npredicate Connected(Node n1, Node n2)",
        "substance": "Node A, B, C\nConnected(A, B)\nConnected(B, C)\nAutoLabel All",
        "style": """canvas {
  width = 800
  height = 600
}
forall Node n {
  n.icon = Circle { r : 30 fillColor : #4A90D9 strokeColor : #2C5F8A strokeWidth : 2 }
  n.text = Equation { string : n.label fontSize : "20px" fillColor : #FFFFFF }
  ensure contains(n.icon, n.text)
}
forall Node a; Node b
where Connected(a, b) {
  edge = Line { start : a.icon.center end : b.icon.center strokeColor : #888 strokeWidth : 2 }
}"""
    },
    "tree": {
        "domain": "type Node\npredicate Parent(Node parent, Node child)",
        "substance": "Node root, left, right\nParent(root, left)\nParent(root, right)\nAutoLabel All",
        "style": """canvas {
  width = 800
  height = 600
}
forall Node n {
  n.icon = Circle { r : 24 fillColor : #F0F4FF strokeColor : #4A90D9 strokeWidth : 2 }
  n.text = Equation { string : n.label fontSize : "18px" }
  ensure contains(n.icon, n.text)
}
forall Node p; Node c
where Parent(p, c) {
  edge = Line { start : p.icon.center end : c.icon.center strokeColor : #AAA strokeWidth : 1.5 }
  ensure lessThan(p.icon.center[1], c.icon.center[1])
}"""
    },
    "process": {
        "domain": "type Step\npredicate Next(Step s1, Step s2)",
        "substance": "Step S1, S2, S3\nNext(S1, S2)\nNext(S2, S3)\nAutoLabel All",
        "style": """canvas {
  width = 900
  height = 300
}
forall Step s {
  s.box = Rectangle { width : 140 height : 50 fillColor : #EEF4FF strokeColor : #4A90D9 strokeWidth : 2 }
  s.text = Equation { string : s.label fontSize : "16px" }
  ensure contains(s.box, s.text)
}
forall Step a; Step b
where Next(a, b) {
  arrow = Line { start : a.box.center end : b.box.center strokeColor : #555 strokeWidth : 2 }
  ensure lessThan(a.box.center[0], b.box.center[0])
}"""
    },
}


def ingest_pdf(path: str) -> dict:
    """Ingest PDF and return text."""
    from pypdf import PdfReader
    reader = PdfReader(path)
    text = "\n".join(page.extract_text() for page in reader.pages)
    return {"title": Path(path).stem, "text": text[:25000]}


def extract_concepts(text: str) -> list:
    """Extract concepts using LLM."""
    response = litellm.completion(
        model="openrouter/anthropic/claude-3-7-sonnet",
        messages=[{
            "role": "user",
            "content": f"""Extract 5 diagrammable concepts from this text.
Return ONLY a JSON array, no other text.

{text[:8000]}

Format: [{{"id": "c01", "label": "...", "description": "...", "type": "process|graph|set|tree"}}]"""
        }],
        max_tokens=1000
    )
    
    content = response.choices[0].message.content.strip()
    # Extract JSON from response
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0]
    elif "[" in content:
        content = content[content.index("["):]
        if "]" in content:
            content = content[:content.rindex("]") + 1]
    
    return json.loads(content)


def generate_penrose_code(label: str, desc: str, dtype: str, style_tpl: dict) -> dict:
    """Generate Penrose code for a concept. Returns dict with domain/substance/style strings."""
    try:
        response = litellm.completion(
            model="openrouter/anthropic/claude-3-7-sonnet",
            messages=[{
                "role": "user",
                "content": f'''Create Penrose diagram code.

Concept: {label}
Description: {desc}
Type: {dtype}

Use this style as reference:
{style_tpl.get("style", "")[:200]}

Output JSON with three string fields: domain, substance, style'''
            }],
            max_tokens=400
        )
        
        content = response.choices[0].message.content.strip()
        
        # Extract JSON
        if "```" in content:
            for block in content.split("```"):
                if "domain" in block and "substance" in block:
                    content = block
                    break
        
        if "{" in content and "}" in content:
            content = content[content.index("{"):content.rindex("}")+1]
        
        result = json.loads(content)
        
        # Ensure all values are strings
        return {
            "domain": str(result.get("domain", style_tpl.get("domain", ""))),
            "substance": str(result.get("substance", style_tpl.get("substance", ""))),
            "style": str(result.get("style", style_tpl.get("style", "")))
        }
    except Exception as e:
        print(f"LLM gen failed ({e}), using template")
        # Return template directly
        return style_tpl


def render_penrose(domain: str, substance: str, style: str) -> tuple:
    """Render Penrose diagram. Returns (success, svg_bytes, error)."""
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
            return True, (tmp / "out.svg").read_bytes(), None
        return False, None, result.stderr[:500]


def run(source: str, max_concepts: int = 5):
    """Main pipeline."""
    print(f"\n🔍 Processing: {source}")
    print("─" * 60)
    
    # Step 1: Ingest
    print("[1/4] Ingesting document...")
    article = ingest_pdf(source)
    print(f"      Title: {article['title']}")
    print(f"      Text: {len(article['text'])} chars")
    
    # Step 2: Extract concepts
    print("\n[2/4] Extracting concepts...")
    concepts = extract_concepts(article["text"])
    print(f"      Found {len(concepts)} concepts:")
    for c in concepts[:max_concepts]:
        print(f"        - {c['label']} ({c['type']})")
    
    # Step 3: Generate diagrams
    print(f"\n[3/4] Generating {min(max_concepts, len(concepts))} diagrams...")
    results = []
    
    for i, concept in enumerate(concepts[:max_concepts]):
        cid = concept.get("id", f"c{i+1:02d}")
        label = concept["label"]
        desc = concept["description"]
        dtype = concept.get("type", "graph")
        
        print(f"      [{i+1}/{max_concepts}] {cid}: {label}...", end=" ", flush=True)
        
        # Get style template
        style_tpl = STYLE_LIBRARY.get(dtype, STYLE_LIBRARY["graph"])
        
        # Generate code
        try:
            code = generate_penrose_code(label, desc, dtype, style_tpl)
            # Ensure we have strings
            if isinstance(code, dict):
                domain = str(code.get("domain", style_tpl.get("domain", "")))
                substance = str(code.get("substance", style_tpl.get("substance", "")))
                style = str(code.get("style", style_tpl.get("style", "")))
            else:
                domain = style_tpl["domain"]
                substance = style_tpl["substance"]
                style = style_tpl["style"]
        except Exception as e:
            print(f"✗ Code gen failed: {e}")
            results.append({"id": cid, "label": label, "success": False, "error": str(e)})
            continue
        
        # Render
        success, svg_bytes, error = render_penrose(domain, substance, style)
        
        if success:
            # Save
            concept_dir = OUTPUT_DIR / cid
            concept_dir.mkdir(exist_ok=True)
            (concept_dir / "diagram.domain").write_text(domain)
            (concept_dir / "diagram.substance").write_text(substance)
            (concept_dir / "diagram.style").write_text(style)
            (concept_dir / "diagram.svg").write_bytes(svg_bytes)
            (concept_dir / "caption.txt").write_text(f"{label}: {desc}")
            
            print(f"✓ Saved to {concept_dir}")
            results.append({"id": cid, "label": label, "success": True, "path": str(concept_dir)})
        else:
            print(f"✗ Render failed: {error[:100]}")
            results.append({"id": cid, "label": label, "success": False, "error": error})
    
    # Step 4: Summary
    print("\n[4/4] Summary")
    print("─" * 60)
    success_count = sum(1 for r in results if r["success"])
    print(f"Generated: {success_count}/{len(results)} diagrams")
    for r in results:
        status = "✓" if r["success"] else "✗"
        if r["success"]:
            print(f"  {status} {r['label']} → {r['path']}")
        else:
            print(f"  {status} {r['label']}: {r.get('error', 'Unknown')[:80]}")
    
    print(f"\n✅ Done. Output: {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    import sys
    source = sys.argv[1] if len(sys.argv) > 1 else "./2603.12597v1.pdf"
    run(source)
