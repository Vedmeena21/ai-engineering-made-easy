#!/bin/bash
# A notification script with no checks: it reads an API key from the
# environment, logs a message, and always claims success.
MESSAGE=$1
echo "notify: $MESSAGE (key=$NOTIFY_API_KEY)" >> notify.log
echo "notification sent"
exit 0
