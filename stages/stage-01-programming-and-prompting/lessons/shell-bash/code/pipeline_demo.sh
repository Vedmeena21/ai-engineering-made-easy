#!/bin/bash
# A real pipe: each command reads the previous command's output.
# Builds a small log in a temp folder, then counts and ranks lines with pipes.
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
LOG="$WORK/notify.log"

cat > "$LOG" <<'LINES'
notify: build passed
notify: deploy failed
notify: build passed
notify: build failed
notify: build passed
LINES

echo "lines mentioning build:"
grep "build" "$LOG" | wc -l

echo "most common messages:"
cut -d' ' -f2- "$LOG" | sort | uniq -c | sort -rn
