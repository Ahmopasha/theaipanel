#!/bin/sh
# Starts TheAIWorkers' local MCP server (stdio): runs "theaiworkers mcp".
# Desktop apps do not inherit the shell PATH, so the usual install folders are tried first.
for d in "$HOME/.local/bin" /opt/homebrew/bin /usr/local/bin; do
  [ -x "$d/theaiworkers" ] && exec "$d/theaiworkers" mcp
done
command -v theaiworkers >/dev/null 2>&1 && exec theaiworkers mcp
echo "theaiworkers bulunamadi: pipx install theaiworkers" >&2
exit 127
