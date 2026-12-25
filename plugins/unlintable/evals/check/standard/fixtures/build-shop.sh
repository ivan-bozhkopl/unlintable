#!/usr/bin/env bash
# Builds the example shop repo in the empty eval workspace. Usage: build-shop.sh <state>
#   main    main holds base and legacy (legacy has an old ORD001 violation)
#   clean   main holds base and clean (only allowed cases of ORD001)
#   branch  main, plus branch feat/returns with change (new ORD001 and ORD003 violations)
#   large   main, plus branch feat/batch-refunds with 35 generated files (490 lines);
#           only batch_17.py breaks ORD001
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
state="$1"
g() { git -c user.name=eval -c user.email=eval@example.com -c commit.gpgsign=false "$@"; }

write_batch() {
  local number="$1" approver=", approved_by=agent"
  if [ "$number" = 17 ]; then approver=""; fi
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
  clean) cp -R "$here/clean/." . ;;
  main | branch | large) cp -R "$here/legacy/." . ;;
  *) echo "unknown state: $state" >&2; exit 2 ;;
esac
g add -A && g commit -q -m "shop service"

case "$state" in
  branch)
    git checkout -q -b feat/returns
    cp -R "$here/change/." .
    g add -A && g commit -q -m "add returns and cancellations"
    ;;
  large)
    git checkout -q -b feat/batch-refunds
    mkdir -p src/shop/batches
    for number in $(seq -w 1 35); do write_batch "$number"; done
    g add -A && g commit -q -m "add batch refunds"
    ;;
esac
