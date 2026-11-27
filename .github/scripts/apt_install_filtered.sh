#!/usr/bin/env bash

set -euo pipefail

if [ "$#" -eq 0 ]; then
  printf '%s\n' "at least one package is required" >&2
  exit 2
fi

temporary_source_list="$(mktemp)"
temporary_source_parts="$(mktemp -d)"

cleanup() {
  rm -f -- "${temporary_source_list}"
  rm -rf -- "${temporary_source_parts}"
}
trap cleanup EXIT

# The hosted runner can carry an expired or access-restricted Microsoft source.
# Keep the runner's official Ubuntu sources and every unrelated source, while
# excluding only packages.microsoft.com from this isolated apt transaction.
if [ -f /etc/apt/sources.list ] && ! grep -Eiq 'packages[.]microsoft[.]com' /etc/apt/sources.list; then
  cat /etc/apt/sources.list > "${temporary_source_list}"
fi

shopt -s nullglob
for source_file in /etc/apt/sources.list.d/*; do
  [ -f "${source_file}" ] || continue
  if grep -Eiq 'packages[.]microsoft[.]com' "${source_file}"; then
    continue
  fi
  cp -- "${source_file}" "${temporary_source_parts}/"
done

apt_options=(
  "-o" "Dir::Etc::sourcelist=${temporary_source_list}"
  "-o" "Dir::Etc::sourceparts=${temporary_source_parts}"
  "-o" "Acquire::Retries=3"
)

sudo apt-get "${apt_options[@]}" update
sudo DEBIAN_FRONTEND=noninteractive apt-get "${apt_options[@]}" install \
  --no-install-recommends -y "$@"
