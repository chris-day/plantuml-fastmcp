#!/usr/bin/env ksh
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
source_jar=${1:-"$root/local/plantuml-mit-1.2026.10.jar"}
target_jar=${2:-"$root/local/plantuml.jar"}
expected=30a66b81a16127fd3ec560992f31964fe9ae3f1233c614ef4558a4558a21489e
if [[ ! -f "$source_jar" && $# -eq 0 ]]; then
  source_jar=$(mktemp)
  trap 'rm -f "$source_jar"' EXIT
  curl --fail --location --silent --show-error \
    https://github.com/plantuml/plantuml/releases/download/v1.2026.10/plantuml-mit-1.2026.10.jar \
    --output "$source_jar"
fi
sum=$(sha256sum "$source_jar")
actual=${sum%% *}
if [[ "$actual" != "$expected" ]]; then
  print -u2 "PlantUML JAR SHA-256 mismatch"
  exit 1
fi
cp "$source_jar" "$target_jar"
print "verified PlantUML 1.2026.10 MIT JAR: $target_jar"
