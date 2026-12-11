#!/bin/sh
# Starts The AI Panel's local MCP server (stdio): runs "theaipanel mcp".
# Desktop apps do not inherit the shell PATH, so the usual install folders are tried first.
for d in "$HOME/.local/bin" /opt/homebrew/bin /usr/local/bin; do
  [ -x "$d/theaipanel" ] && exec "$d/theaipanel" mcp
done
command -v theaipanel >/dev/null 2>&1 && exec theaipanel mcp
echo "theaipanel bulunamadi: pipx install theaipanel" >&2
exit 127
