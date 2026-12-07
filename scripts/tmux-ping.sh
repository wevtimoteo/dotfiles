#!/usr/bin/env bash
# Cached ping for tmux status bar (refreshes every 30s)
CACHE_FILE="${TMPDIR:-/tmp}/tmux-ping-cache"
MAX_AGE=30

if modified_at=$(stat -f %m "$CACHE_FILE" 2>/dev/null) && [ -s "$CACHE_FILE" ]; then
  file_age=$(( $(date +%s) - modified_at ))
  if [ "$file_age" -lt "$MAX_AGE" ] && cat "$CACHE_FILE"; then
    exit 0
  fi
fi

export LC_ALL=C
result=$(ping -n -c 1 -t 1 8.8.8.8 2>/dev/null | awk -F'/' '
  /^round-trip min\/avg\/max\/stddev = / && $5 ~ /^[0-9]+(\.[0-9]+)?$/ {
    printf "%.0fms", $5
  }
')
result=${result:-—}

if cache_temp=$(mktemp "${CACHE_FILE}.XXXXXX"); then
  if ! { printf '%s' "$result" > "$cache_temp" && mv -f "$cache_temp" "$CACHE_FILE"; }; then
    rm -f "$cache_temp"
  fi
fi
printf '%s' "$result"
