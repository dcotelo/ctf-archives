#!/usr/bin/env bash
# Prints "true" if a pull request changes the given folder or the CI files.
#   .github/scripts/touches.sh <base> <head> <folder>
set -euo pipefail
files="$(git diff --name-only "$1...$2")"
if grep -qE "^($3|\.github/workflows|\.github/scripts)/" <<<"$files"; then echo true; else echo false; fi
