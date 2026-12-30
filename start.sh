#!/bin/sh
# Mac and Linux: ./start.sh          try it with made-up shops: ./start.sh --demo
cd "$(dirname "$0")" || exit 1
for PY in python3 python; do
  "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null && exec "$PY" -m radar "$@"
done
echo "Python 3.9 ya naya chahiye: https://www.python.org/downloads/"
exit 1
