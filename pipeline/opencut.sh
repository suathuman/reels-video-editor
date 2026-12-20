#!/usr/bin/env bash
# Start the OpenCut-classic editor (MIT, opencut-app/opencut-classic) locally for MANUAL fine-tuning.
# Everything lives on the SSD: code + node_modules in $VE_WORK/vendor/opencut-classic, bun cache in
# $VE_WORK/cache/bun. Projects are stored in the browser (IndexedDB/OPFS), nothing is uploaded.
# apps/web/.env.local holds PLACEHOLDER values only (copied from .env.example): login, Freesound sound
# search and the blog need real services; the editor itself (import, timeline, captions, export) works.
# Typical use: python3.12 pipeline/export_handoff.py --job <job>  ->  open http://localhost:3210,
# New project -> import clean.mp4 + captions.srt/.ass from $VE_WORK/outputs/<job>-handoff/.
set -euo pipefail
source "$(dirname "$0")/ssd_env.sh"
export BUN_INSTALL_CACHE_DIR="$VE_WORK/cache/bun" NEXT_TELEMETRY_DISABLED=1
APP="$VE_WORK/vendor/opencut-classic/apps/web"
[ -d "$APP/../../node_modules" ] || (cd "$APP/../.." && bun install)
[ -e "$APP/.env.local" ] || cp "$APP/.env.example" "$APP/.env.local"
echo "OpenCut -> http://localhost:${PORT:-3210}  (Ctrl+C to stop)"
cd "$APP" && exec bun run dev -- --port "${PORT:-3210}"
