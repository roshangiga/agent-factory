#!/bin/bash
# Take the next number of a shared series, such as a migration. Two workers never get the same one.
#   claim.sh <series> <KEY>            prints the number
#   claim.sh <series> --last <n>       once, for a series that already has numbers
set -euo pipefail
. "$(dirname "$0")/lib.sh"
s=${1:-}; [[ "$s" =~ ^[a-z][a-z0-9-]*$ ]] && [ $# -ge 2 ] || { sed -n 3,4p "$0" >&2; exit 2; }
F="$FACTORY/numbers.tsv"; lock claim; touch "$F"
last=$(awk -F'\t' -v s="$s" '$1==s && $2+0>m {m=$2+0} END {print m+0}' "$F")
if [ "$2" = --last ]; then
  [[ "${3:-}" =~ ^[0-9]+$ ]] && [ "$((10#$3))" -ge "$last" ] || die "need a number of $last or more"
  printf '%s\t%s\t-\n' "$s" "$((10#$3))" >> "$F"; exit
fi
is_key "$2" || die "need a ticket key such as $KEY-12"
printf '%s\t%s\t%s\n' "$s" "$((last+1))" "$2" >> "$F"; echo "$((last+1))"
