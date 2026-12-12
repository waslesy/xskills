"""TokenizerHub core. A validated snapshot may carry isolated pip packages."""
from pathlib import Path
import sys
_runtime = Path(__file__).resolve().parents[1] / ".runtime"
if _runtime.is_dir():
    sys.path.insert(0, str(_runtime))
