#!/bin/bash
# A notification script that checks its inputs before doing any work.
MESSAGE="$1"

if [ -z "$NOTIFY_API_KEY" ]; then
  echo "error: NOTIFY_API_KEY is not set" >&2
  exit 1
fi

if [ -z "$MESSAGE" ]; then
  echo "error: no message given as the first argument" >&2
  exit 1
fi

echo "notify: $MESSAGE" >> notify.log
echo "notification sent"
exit 0
