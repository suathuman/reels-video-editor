# Source this before any heavy pipeline work:  source pipeline/ssd_env.sh
# Routes every temp file / cache / model download / render to one work area (ideally an
# external SSD) so the internal disk never fills up during renders (ENOSPC).
# Override with: export VE_WORK=/path/to/work-area  (before sourcing)
# Nothing here deletes anything.

export VE_WORK="${VE_WORK:-$HOME/reel-editor-work}"

if [ ! -d "$VE_WORK" ]; then
  echo "ssd_env: SSD work area not mounted ($VE_WORK) — create it or set VE_WORK first." >&2
  return 1 2>/dev/null || exit 1
fi

export TMPDIR="$VE_WORK/tmp/"
export TMP="$TMPDIR" TEMP="$TMPDIR"
export npm_config_cache="$VE_WORK/cache/npm"
export PIP_CACHE_DIR="$VE_WORK/cache/pip"
export HF_HOME="$VE_WORK/cache/hf"
export XDG_CACHE_HOME="$VE_WORK/cache"
# REMOTION_TMPDIR: not read by Remotion 4.0.489 (it uses os.tmpdir() = TMPDIR, which is what actually moves its temp files)
export REMOTION_TMPDIR="$VE_WORK/cache/remotion"
export VE_MODELS="$VE_WORK/models"
export VE_JOBS="$VE_WORK/jobs"
export VE_RENDERS="$VE_WORK/renders"
export VE_TESTS="$VE_WORK/tests"
export VE_LOGS="$VE_WORK/logs"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." && pwd)"
export VE_PY="${VE_PY:-$REPO_ROOT/.claude/skills/video-use/.venv/bin/python}"
