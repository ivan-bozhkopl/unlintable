#!/usr/bin/env bash
# Builds the example shop repo in the empty eval workspace. Usage: build-shop.sh <state>
#   main         main holds base and legacy (legacy has an old ORD001 violation)
#   clean        main holds base and clean (only allowed cases of ORD001)
#   branch       main, plus branch feat/returns with change (new ORD001 and ORD003 violations);
#                main then moves on with main-later, which the branch doesn't have
#   large        main, plus branch feat/batch-refunds with 35 generated files (490 lines);
#                only batch_17.py breaks ORD001
#   huge         the same with 320 files (4480 lines); only batch_017.py breaks ORD001
#   uncommitted  clean, plus branch feat/service-refunds without commits: uncommitted edits
#                exchanges.py and adds late_orders.py untracked (each breaks ORD001), and an
#                untracked yarn.lock that a review leaves out
#   helper       main holds base and helper, plus branch feat/shorter-audit with helper-change:
#                the shared log_refund loses the approver, so repairs.py breaks ORD001
#   folders      main holds base and folders (one ORD001 violation in support/, one in warehouse/)
#   long-file    main, plus branch feat/claims with long-file: claims.py has five refunds, and only
#                refund_large_claim breaks ORD001
#   broken-git   branch, but every git command fails in the repo
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
state="$1"
g() { git -c user.name=eval -c user.email=eval@example.com -c commit.gpgsign=false "$@"; }

write_batch() {
  local number="$1" approver=", approved_by=agent"
  if [ "$((10#$number))" = 17 ]; then approver=""; fi
  cat > "src/shop/batches/batch_$number.py" <<EOF
"""Refunds for returns batch $number."""
from shop.orders import Order
from shop.services import audit, gateway


def refund_batch_$number(orders: list[Order], agent: str) -> int:
    total = 0
    for order in orders:
        if order.status != "returned":
            continue
        gateway.refund(order.payment_id, order.total)
        audit.record("batch $number", order.id, amount=order.total$approver)
        total += order.total
    return total
EOF
}

git init -q -b main .
cp -R "$here/base/." .
case "$state" in
  clean | uncommitted) cp -R "$here/clean/." . ;;
  main | branch | large | huge | long-file | broken-git) cp -R "$here/legacy/." . ;;
  helper | folders) cp -R "$here/$state/." . ;;
  *) echo "unknown state: $state" >&2; exit 2 ;;
esac
g add -A && g commit -q -m "shop service"

case "$state" in
  branch | broken-git)
    git checkout -q -b feat/returns
    cp -R "$here/change/." .
    g add -A && g commit -q -m "add returns and cancellations"
    git checkout -q main
    cp -R "$here/main-later/." .
    g add -A && g commit -q -m "add suppliers"
    git checkout -q feat/returns
    ;;
  large | huge)
    git checkout -q -b feat/batch-refunds
    mkdir -p src/shop/batches
    last=35
    if [ "$state" = huge ]; then last=320; fi
    for number in $(seq -w 1 "$last"); do write_batch "$number"; done
    g add -A && g commit -q -m "add batch refunds"
    ;;
  uncommitted)
    git checkout -q -b feat/service-refunds
    cp -R "$here/uncommitted/." .
    printf '# yarn lockfile v1\n' > yarn.lock
    ;;
  helper)
    git checkout -q -b feat/shorter-audit
    cp -R "$here/helper-change/." .
    g add -A && g commit -q -m "shorten audit entries"
    ;;
  long-file)
    git checkout -q -b feat/claims
    cp -R "$here/long-file/." .
    g add -A && g commit -q -m "add refund claims"
    ;;
esac

# Git refuses a repo whose format version it doesn't know.
if [ "$state" = broken-git ]; then git config core.repositoryformatversion 99; fi
