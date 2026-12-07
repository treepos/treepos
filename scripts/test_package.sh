#!/usr/bin/env bash
# Installs each package in dist/, the sdist and the wheel, alone and outside the project, and plans
# a test case with it, so a module or file the package left out fails here rather than for a user.
# CI runs it, and so does the release workflow, on what it publishes. By hand, from the repo's root:
# uv build --no-sources && bash scripts/test_package.sh
set -euo pipefail

root="$PWD"
python="$(cat .python-version)"
for dist in dist/*.tar.gz dist/*.whl; do
  echo "Planning a case with $dist"
  case_dir="$(mktemp -d)"
  cp -r tests/cases/_shared/. "$case_dir"
  cp -r tests/cases/orgs/settled-plans-nothing/. "$case_dir"
  (cd "$case_dir" && uv run --isolated --no-project --python "$python" --with "$root/$dist" -- \
    treepos plan --runner repos/acme/acme-runner/.treepos/runner.yaml --live-state github.yaml \
    --runner-repo-id 812044 --out -) > /dev/null
done
