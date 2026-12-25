#!/bin/bash
# Shows what set -e, set -u and set -o pipefail change.
# Usage: safety_flags_demo.sh loose|errexit|nounset|nounset-off|pipefail|pipefail-off
MODE="$1"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK" || exit 1

case "$MODE" in
  loose)    ;;                       # no flags: a failure is ignored
  errexit)  set -e ;;                # stop at the first failing command
  nounset)  set -u ;;                # an unset variable is an error
  nounset-off) ;;                    # same script, no flag
  pipefail) set -o pipefail ;;       # a pipe fails if any stage fails
  pipefail-off) ;;
esac

case "$MODE" in
  loose|errexit)
    cp missing_input.txt backup.txt   # fails: the file does not exist
    echo "backup complete"            # loose mode wrongly reports success
    ;;
  nounset|nounset-off)
    TARGET="$WORK/out"
    echo "would delete: ${TARGE}/old"  # typo: TARGE is never set
    ;;
  pipefail|pipefail-off)
    cat missing_input.txt | sort > sorted.txt
    echo "pipe exit status: $?"
    ;;
esac
