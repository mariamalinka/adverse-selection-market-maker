"""Let the tests import the project from the repository root."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
