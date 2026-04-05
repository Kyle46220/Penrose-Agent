#!/usr/bin/env python3
"""Quick test to verify OpenRouter + Penrose setup"""

import os
import sys

# Test 1: OpenRouter API
print("1. Testing OpenRouter API...")
try:
    import litellm
    
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not set in environment")
    
    # Use OpenRouter format directly
    response = litellm.completion(
        model="openrouter/anthropic/claude-3-7-sonnet",
        api_key=api_key,
        api_base="https://openrouter.ai/api/v1",
        messages=[{"role": "user", "content": "Say 'Hello, OpenRouter works!'"}],
        max_tokens=20
    )
    print(f"   ✓ OpenRouter: {response.choices[0].message.content.strip()}")
except Exception as e:
    print(f"   ✗ OpenRouter failed: {e}")
    sys.exit(1)

# Test 2: Penrose CLI
print("\n2. Testing Penrose CLI (roger)...")
import subprocess
result = subprocess.run(["roger", "--version"], capture_output=True, text=True)
if result.returncode == 0:
    print(f"   ✓ Roger version: {result.stdout.strip()}")
else:
    print(f"   ✗ Roger failed: {result.stderr.strip()}")
    sys.exit(1)

# Test 3: Penrose render test
print("\n3. Testing Penrose render...")
import tempfile
from pathlib import Path

domain = "type Circle"
substance = "Circle A"
style = """canvas {
  width = 400
  height = 400
}
forall Circle c {
  c.icon = Circle { r : 50 }
}"""

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "test.domain").write_text(domain)
    (tmp / "test.substance").write_text(substance)
    (tmp / "test.style").write_text(style)
    
    # Roger needs cwd set to the directory with the files
    result = subprocess.run(
        ["roger", "trio", "test.domain", "test.substance", "test.style", "-o", "out.svg"],
        capture_output=True, text=True, timeout=30,
        cwd=str(tmp)
    )
    
    if result.returncode == 0 and (tmp/"out.svg").exists():
        print(f"   ✓ Penrose render: {tmp/'out.svg'} ({(tmp/'out.svg').stat().st_size} bytes)")
    else:
        print(f"   ✗ Penrose render failed: {result.stderr[:300]}")
        sys.exit(1)

# Test 4: Python dependencies
print("\n4. Testing Python dependencies...")
try:
    from google.adk.agents import LlmAgent
    from pypdf import PdfReader
    import trafilatura
    print("   ✓ google-adk, pypdf, trafilatura imported")
except Exception as e:
    print(f"   ✗ Import failed: {e}")
    sys.exit(1)

print("\n✅ All tests passed! Ready to run the agent.")
