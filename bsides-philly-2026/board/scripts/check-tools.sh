#!/usr/bin/env bash
# Prints "MISSING: <tool>" per absent tool; exits 1 if any is missing.
missing=0
for tool in zip git bkcrack tshark docker; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "MISSING: $tool"
    missing=1
  fi
done
exit "$missing"
