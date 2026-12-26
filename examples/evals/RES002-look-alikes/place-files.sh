#!/usr/bin/env bash
# Builds a small repo in the empty eval workspace: files/ committed on main.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
g() { git -c user.name=eval -c user.email=eval@example.com -c commit.gpgsign=false "$@"; }
git init -q -b main .
cp -R "$here/files/." .
g add -A && g commit -q -m "initial service"
