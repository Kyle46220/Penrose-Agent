# Article → Diagrams  (Feynman-style, Google ADK)

Feed any article (URL / PDF / text file) into this pipeline and get back
Penrose-rendered diagrams for every diagrammable concept — down to the
smallest detail.

---

## Architecture

```
ArticleIngestionAgent          ← parses URL / PDF / text
      ↓
ConceptExtractionAgent         ← finds every diagrammable idea (10-30 per article)
      ↓
OrchestratorAgent
  └─ run_diagram_pipelines()   ← FunctionTool fan-out
        └─ ParallelAgent
             ├── DiagramPipeline_001  (SequentialAgent)
             │     PlanAgent → CodeGenAgent → LoopAgent(Judge+Refine) → CaptionAgent
             ├── DiagramPipeline_002
             │     ...
             └── DiagramPipeline_N
```

Each concept gets its own sequential pipeline:
1. **PlanAgent** — decides what entities/relationships to draw, picks style template
2. **CodeGenAgent** — writes Penrose domain/substance/style, calls `render_penrose`
3. **LoopAgent** — visual judge reviews PNG, refine agent patches code, repeat ≤3×
4. **CaptionAgent** — writes a grounded caption, saves all files

---

## Setup

### 1. Python dependencies
```bash
pip install google-adk pypdf trafilatura
```

### 2. Penrose CLI (Node.js)
```bash
npm install -g @penrose/roger
```

### 3. Gemini API key
```bash
export GOOGLE_API_KEY="your-key-here"
# or for Vertex AI:
export GOOGLE_CLOUD_PROJECT="your-project"
export GOOGLE_CLOUD_LOCATION="us-central1"
```

### 4. (Optional) Use Claude via LiteLLM instead of Gemini
```bash
pip install litellm
export ANTHROPIC_API_KEY="your-key"
```
Change `MODEL` in `agent.py`:
```python
MODEL = "litellm/claude-sonnet-4-6"
```

---

## Usage

```bash
# From a URL
python agent.py "https://arxiv.org/html/2603.12597"

# From a PDF
python agent.py "./my_paper.pdf"

# From a text file
python agent.py "./notes.txt"
```

Or import in your own code:
```python
from agent import run
run("https://example.com/article")
```

---

## Output

All diagrams are saved to `./diagrams_output/`:
```
diagrams_output/
  concept_001/
    diagram.domain       ← Penrose domain file
    diagram.substance    ← Penrose substance file
    diagram.style        ← Penrose style file
    diagram.png          ← rendered image
    caption.txt          ← grounded caption
  concept_002/
    ...
```

---

## Tuning

| Parameter | Location | Default | Effect |
|---|---|---|---|
| `MAX_REFINE_ITERATIONS` | `agent.py` | 3 | Visual judge retry budget |
| `MODEL` | `agent.py` | `gemini-2.5-pro` | LLM for all agents |
| Concept count | `ConceptExtractionAgent` prompt | 10–30 | Granularity |
| Style templates | `styles/library.py` | 5 types | What Penrose styles are available |

### Adding new Penrose style templates
Edit `styles/library.py` and add a new key to `PENROSE_LIBRARY`. The PlanAgent
will automatically have access to it via the `STYLE_LIBRARY_TEXT` injection.

---

## Cost estimate (Gemini 2.5 Pro)
- ~20 concepts × 4 agents × ~2k tokens avg = ~160k tokens/article
- At $7/1M input tokens ≈ **$1.10 per article**
- Use `gemini-2.5-flash` or `gpt-4o-mini` to cut cost ~10×

---

## Extending

- **Add a diagram type**: add entry to `styles/library.py`
- **Swap renderer**: replace `render_penrose` FunctionTool with a Matplotlib or
  Graphviz renderer — the rest of the pipeline is unchanged
- **Deploy to Vertex AI**: wrap `root_pipeline` in `AdkApp` and deploy with
  `vertexai.agent_engines`
- **Add a UI**: use ADK's built-in web dev UI (`adk web`) for local debugging
