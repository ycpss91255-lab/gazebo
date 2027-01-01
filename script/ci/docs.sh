#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
python3 -m pytest -q test/ci/test_readme_headings.py test/ci/test_parity_docs.py
