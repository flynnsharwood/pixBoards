import os

# Single source of truth for the version (read by pyproject.toml).
__version__ = "2.4.0"

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
