import sys
from pathlib import Path

# tools/*.py are plain standalone scripts, not an installed package -- add tools/ to the
# import path so tests can `import fetch_repo_facts` / `import track_metrics` directly rather
# than turning them into a package for testing's sake alone.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
