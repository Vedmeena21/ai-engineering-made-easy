#!/bin/bash
# Chaining notify.sh with &&, || and redirection.
# Runs in a temp folder so the notify.log it writes is removed afterwards.
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK" || exit 1

echo "--- && runs the second step only if the first succeeded"
NOTIFY_API_KEY=abc123 "$HERE/notify.sh" "step one" && echo "second step ran"

echo "--- && skips the second step after a failure"
env -u NOTIFY_API_KEY "$HERE/notify.sh" "step one" 2>/dev/null && echo "second step ran"
echo "exit code was $?"

echo "--- || runs only when the first command fails"
env -u NOTIFY_API_KEY "$HERE/notify.sh" "step one" 2>/dev/null || echo "fallback ran"

echo "--- 2>&1 sends error output down the same pipe as normal output"
env -u NOTIFY_API_KEY "$HERE/notify.sh" "step one" 2>&1 | sed 's/^/captured: /'

echo "--- > /dev/null discards output, 2>&1 discards the errors too"
env -u NOTIFY_API_KEY "$HERE/notify.sh" "step one" > /dev/null 2>&1
echo "exit code was $? and nothing was printed"
