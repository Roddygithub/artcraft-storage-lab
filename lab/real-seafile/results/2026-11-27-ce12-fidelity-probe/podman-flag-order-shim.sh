#!/bin/bash
args=()
remote=()
for arg in "$@"; do
  if [[ "$arg" == "--remote=false" ]]; then remote=(--remote=false); else args+=("$arg"); fi
done
exec /usr/bin/podman "${remote[@]}" "${args[@]}"
