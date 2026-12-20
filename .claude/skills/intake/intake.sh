#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 3 ]]; then
  echo "Usage: intake.sh <job-name> <source-clip-path> <format-variant>" >&2
  exit 1
fi

job_name="$1"
source_clip="$2"
format_variant="$3"

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$script_dir/../../.." && pwd)"

format_file="$repo_root/formats/${format_variant}.json"
if [[ ! -f "$format_file" ]]; then
  echo "Unknown format variant '$format_variant'. Available:" >&2
  ls "$repo_root/formats" | sed 's/\.json$//' >&2
  exit 1
fi

if [[ ! -f "$source_clip" ]]; then
  echo "Source clip not found: $source_clip" >&2
  exit 1
fi

job_dir="$repo_root/projects/$job_name"
raw_dir="$job_dir/raw"
mkdir -p "$raw_dir"
cp "$source_clip" "$raw_dir/"

created_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
job_json="$job_dir/job.json"
cat > "$job_json" <<EOF
{
  "job": "$job_name",
  "format": "$format_variant",
  "status": "intake-complete",
  "createdAt": "$created_at"
}
EOF

echo "Intake complete: $job_json"
