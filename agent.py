"""
Article → Diagrams Agent Pipeline (Simplified)
Built with Google ADK (google-adk) + LiteLLM for OpenRouter

Architecture:
  ArticleIngestionAgent → ConceptExtractionAgent → DiagramGeneratorAgent

Install:
  pip install google-adk pypdf trafilatura
  npm install -g @penrose/roger   # Penrose CLI renderer
"""

import os
import base64
import json
import subprocess
import tempfile
import textwrap
from pathlib import Path
from typing import Optional, List, Dict, Any

# ── ADK imports ──────────────────────────────────────────────────────────────
from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.tools import FunctionTool
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# ── LiteLLM for OpenRouter ───────────────────────────────────────────────────
from google.adk.models import LiteLlm

# ── Config ────────────────────────────────────────────────────────────────────
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
if not OPENROUTER_API_KEY:
    raise ValueError("OPENROUTER_API_KEY not set")

MODEL = LiteLlm(model='openrouter/anthropic/claude-3-7-sonnet')
MAX_REFINE_ITERATIONS = 3
OUTPUT_DIR = Path("./diagrams_output")
OUTPUT_DIR.mkdir(exist_ok=True)


def text_summary(text: str, max_chars: int = 4000) -> str:
    """Truncate and summarize text for LLM context."""
    if len(text) <= max_chars:
        return text
    # Return first and last parts
    chunk = max_chars // 2
    return text[:chunk] + "\n...[truncated]...\n" + text[-chunk:]

# ─────────────────────────────────────────────────────────────────────────────
# TOOLS
# ─────────────────────────────────────────────────────────────────────────────

def ingest_article(source: str) -> str:
    """Parse an article from URL, PDF, or text file. Returns JSON string."""
    import trafilatura

    if source.startswith("http://") or source.startswith("https://"):
        downloaded = trafilatura.fetch_url(source)
        text = trafilatura.extract(downloaded, include_tables=True) or ""
        title = trafilatura.extract(downloaded, output_format="json")
        title = json.loads(title).get("title", "Untitled") if title else "Untitled"
    elif source.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(source)
        text = "\n".join(page.extract_text() for page in reader.pages)
        title = Path(source).stem
    else:
        text = Path(source).read_text()
        title = Path(source).stem

    # Escape for JSON
    return json.dumps({"title": title, "text": text[:30000], "source": source})


def extract_concepts(article_json: str) -> str:
    """Extract diagrammable concepts from article. Returns JSON array string."""
    article = json.loads(article_json)
    
    import litellm
    litellm.api_key = OPENROUTER_API_KEY
    
    response = litellm.completion(
        model="openrouter/anthropic/claude-3-7-sonnet",
        messages=[{
            "role": "user",
            "content": f"""Extract 5-10 visually representable concepts from this article.
Return ONLY a JSON array, no other text.

Article: {article['title']}
{text_summary(article['text'][:8000])}

Each concept: {{"id": "concept_001", "label": "...", "description": "...", "diagram_type": "process|graph|set|tree"}}"""
        }],
        max_tokens=1500
    )
    
    return response.choices[0].message.content.strip()


def render_penrose(substance: str, style: str, domain: str) -> dict:
    """Compile Penrose trio to SVG. Returns {"success": bool, "image_b64": str, "error": str}."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "diagram.domain").write_text(domain)
        (tmp / "diagram.substance").write_text(substance)
        (tmp / "diagram.style").write_text(style)
        out_svg = tmp / "out.svg"

        result = subprocess.run(
            ["roger", "trio", "diagram.domain", "diagram.substance", "diagram.style", "-o", "out.svg"],
            capture_output=True, text=True, timeout=60, cwd=str(tmp)
        )

        if result.returncode != 0 or not out_svg.exists():
            return {"success": False, "image_b64": None, "error": result.stderr[:1000]}

        image_b64 = base64.b64encode(out_svg.read_bytes()).decode()
        return {"success": True, "image_b64": image_b64, "error": None}


def save_diagram(concept_id: str, substance: str, style: str, domain: str,
                 image_b64: str, caption: str) -> str:
    """Persist diagram files. Returns path as JSON string."""
    concept_dir = OUTPUT_DIR / concept_id
    concept_dir.mkdir(exist_ok=True)

    (concept_dir / "diagram.domain").write_text(domain)
    (concept_dir / "diagram.substance").write_text(substance)
    (concept_dir / "diagram.style").write_text(style)
    (concept_dir / "caption.txt").write_text(caption)

    if image_b64:
        img_bytes = base64.b64decode(image_b64)
        (concept_dir / "diagram.svg").write_bytes(img_bytes)

    return json.dumps({"saved_to": str(concept_dir)})


# ─────────────────────────────────────────────────────────────────────────────
# PENROSE STYLE LIBRARY
# ─────────────────────────────────────────────────────────────────────────────

STYLE_LIBRARY = {
    "set": {
        "domain": "type Set\npredicate Disjoint(Set s1, Set s2)\npredicate Intersecting(Set s1, Set s2)\npredicate Subset(Set s1, Set s2)",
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
    "containment": {
        "domain": "type Component\npredicate Contains(Component outer, Component inner)",
        "substance": "Component System, Module\nContains(System, Module)\nAutoLabel All",
        "style": """canvas {
  width = 800
  height = 700
}
forall Component c {
  c.box = Rectangle { width : 200 height : 100 fillColor : #F8F9FA strokeColor : #6C757D strokeWidth : 2 }
  c.text = Equation { string : c.label fontSize : "18px" }
  ensure contains(c.box, c.text)
}
forall Component outer; Component inner
where Contains(outer, inner) {
  ensure contains(outer.box, inner.box)
}"""
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# MAIN GENERATION FUNCTION (called by agent)
# ─────────────────────────────────────────────────────────────────────────────

def generate_all_diagrams(article_json: str, concepts_json: str) -> str:
    """Generate all diagrams from concepts. Returns summary as JSON string."""
    import litellm
    litellm.api_key = OPENROUTER_API_KEY
    
    article = json.loads(article_json)
    concepts = json.loads(concepts_json)
    
    results = []
    
    for concept in concepts[:5]:  # Limit to 5 for testing
        cid = concept["id"]
        label = concept["label"]
        desc = concept["description"]
        dtype = concept.get("diagram_type", "graph")
        
        print(f"  Generating {cid}: {label}...")
        
        # Get style template
        style_tpl = STYLE_LIBRARY.get(dtype, STYLE_LIBRARY["graph"])
        
        # Ask LLM to generate Penrose code for this concept
        response = litellm.completion(
            model="openrouter/anthropic/claude-3-7-sonnet",
            messages=[{
                "role": "user",
                "content": f"""Create Penrose diagram code for: {label}
Description: {desc}
Type: {dtype}

Reference style:
{style_tpl['style'][:500]}

Return ONLY JSON: {{"domain": "...", "substance": "...", "style": "..."}}"""
            }],
            max_tokens=800
        )
        
        try:
            code = json.loads(response.choices[0].message.content.strip())
            domain = code.get("domain", style_tpl["domain"])
            substance = code.get("substance", style_tpl["substance"])
            style = code.get("style", style_tpl["style"])
        except:
            # Fallback to template
            domain = style_tpl["domain"]
            substance = style_tpl["substance"]
            style = style_tpl["style"]
        
        # Render
        render_result = render_penrose(substance, style, domain)
        
        if render_result["success"]:
            # Generate caption
            caption_resp = litellm.completion(
                model="openrouter/anthropic/claude-3-7-sonnet",
                messages=[{
                    "role": "user",
                    "content": f"Write a 1-sentence caption for: {desc}"
                }],
                max_tokens=50
            )
            caption = caption_resp.choices[0].message.content.strip()[:200]
            
            # Save
            save_result = json.loads(save_diagram(cid, substance, style, domain, 
                                                  render_result["image_b64"], caption))
            
            results.append({
                "id": cid,
                "label": label,
                "success": True,
                "path": save_result["saved_to"]
            })
        else:
            results.append({
                "id": cid,
                "label": label,
                "success": False,
                "error": render_result["error"][:200]
            })
    
    return json.dumps({"diagrams": results, "total": len(results)}, indent=2)


# Wrap tools
ingest_tool = FunctionTool(func=ingest_article)
extract_tool = FunctionTool(func=extract_concepts)
generate_tool = FunctionTool(func=generate_all_diagrams)


# ─────────────────────────────────────────────────────────────────────────────
# AGENTS
# ─────────────────────────────────────────────────────────────────────────────

article_agent = LlmAgent(
    name="ArticleIngestionAgent",
    model=MODEL,
    tools=[ingest_tool],
    instruction="""You ingest articles. The user provides a source (URL, PDF path, or text file).
Call ingest_article(source=<source>) to get the article as JSON.
Output ONLY the raw JSON string (no markdown, no explanation).""",
    output_key="article_json",
)

concept_agent = LlmAgent(
    name="ConceptExtractionAgent", 
    model=MODEL,
    tools=[extract_tool],
    instruction="""You extract concepts from an article.
You will receive article_json from the previous step.
Call extract_concepts(article_json=<article_json>) to get concepts as a JSON array.
Output ONLY the raw JSON array string (no markdown, no explanation).""",
    output_key="concepts_json",
)

generator_agent = LlmAgent(
    name="DiagramGeneratorAgent",
    model=MODEL,
    tools=[generate_tool],
    instruction="""You generate diagrams from concepts.
You will receive article_json and concepts_json from previous steps.
Call generate_all_diagrams(article_json=<article_json>, concepts_json=<concepts_json>).

Report results to the user:
- How many diagrams were generated
- Which succeeded/failed
- Where files were saved
- List each diagram with label and path""",
)


# ─────────────────────────────────────────────────────────────────────────────
# PIPELINE
# ─────────────────────────────────────────────────────────────────────────────

root_pipeline = SequentialAgent(
    name="ArticleToDiagramsPipeline",
    sub_agents=[article_agent, concept_agent, generator_agent],
)


# ─────────────────────────────────────────────────────────────────────────────
# RUNNER
# ─────────────────────────────────────────────────────────────────────────────

async def run_async(source: str):
    """Run the full pipeline asynchronously."""
    session_service = InMemorySessionService()
    runner = Runner(
        agent=root_pipeline,
        app_name="article_to_diagrams",
        session_service=session_service,
    )

    session = await session_service.create_session(
        app_name="article_to_diagrams",
        user_id="user",
        state={"source": source},
    )

    print(f"\n🔍  Processing: {source}")
    print("─" * 60)

    async for event in runner.run_async(
        user_id="user",
        session_id=session.id,
        new_message=types.Content(
            role="user",
            parts=[types.Part(text=f"Process this article: {source}")],
        ),
    ):
        if event.author and event.content:
            for part in event.content.parts:
                if hasattr(part, "text") and part.text:
                    print(f"[{event.author}] {part.text[:300]}")

    print("\n✅  Done. Diagrams saved to:", OUTPUT_DIR.resolve())


def run(source: str):
    """Run the full pipeline."""
    import asyncio
    asyncio.run(run_async(source))


if __name__ == "__main__":
    import sys
    source = sys.argv[1] if len(sys.argv) > 1 else "./2603.12597v1.pdf"
    run(source)
