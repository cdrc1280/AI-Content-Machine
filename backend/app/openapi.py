"""Writes the API schema to stdout. The frontend generates its types from it."""

import json
import sys

from app.main import app

sys.stdout.write(json.dumps(app.openapi(), indent=2) + "\n")
