#!/bin/sh
# Turns on the hooks in .githooks/ for this clone.
cd "$(dirname "$0")/.." && git config core.hooksPath .githooks && echo "Git hooks are on."
