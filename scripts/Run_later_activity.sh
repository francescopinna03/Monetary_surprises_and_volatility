#!/usr/bin/env bash
set -euo pipefail
repo_dir="$(cd "$(dirname "$0")/.." && pwd)"
run_root="$(cd "${1:?Pass the facility directory}" && pwd)"
historical="${2:?Pass the frozen 2000-2012 build directory}"
generation="${GENERATION_BUILD:?Set GENERATION_BUILD to the frozen 2013-2025 build}"
python_bin="${PYTHON_BIN:-$run_root/python_env/bin/python}"
raw="$run_root/Econometrics_data/Raw"
calendar="$repo_dir/Raw/Certification/fomc_calendar_verified.csv"
releases="$repo_dir/Raw/Certification/fomc_minutes_beige_calendar.csv"
plan="$repo_dir/docs/records/Piano_analisi_attivita_successiva_20261224.md"
[[ -x "$python_bin" ]] || { echo "Python environment missing: $python_bin" >&2; exit 1; }
for f in "$historical/status.json" "$generation/status.json" "$calendar" "$releases" "$plan"; do
    [[ -f "$f" ]] || { echo "File missing: $f" >&2; exit 1; }
done
for d in Barchart_futures_1min Barchart_futures Barchart_futures_confirmation Barchart_futures_fed Barchart_futures_fed_1min; do
    [[ -d "$raw/$d" ]] || { echo "Data missing: $raw/$d" >&2; exit 1; }
done
historical="$(cd "$historical" && pwd)"; generation="$(cd "$generation" && pwd)"
stamp="$(date +%Y%m%d_%H%M%S)_$$"
out="$run_root/Econometrics_data/Output/later_activity_$stamp"
private="$run_root/Econometrics_data/Output/later_activity_private_$stamp"
archive="${run_root}_later_activity_${stamp}.zip"
mkdir -p "$out"
exec > >(tee "$out/console.log") 2>&1
finish() {
    result=$?; trap - EXIT; set +e
    printf '%s\n' "$result" > "$out/exit_code.txt"
    CONFIRMATION_OUT="$out" CONFIRMATION_ZIP="$archive" "$python_bin" - <<'PY'
import os
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
root = Path(os.environ['CONFIRMATION_OUT'])
with ZipFile(os.environ['CONFIRMATION_ZIP'], 'w', ZIP_DEFLATED) as z:
    for p in sorted(root.rglob('*')):
        if p.is_file():
            z.write(p, str(p.relative_to(root)))
print('ZIP da caricare:', os.environ['CONFIRMATION_ZIP'])
PY
    packaged=$?; [[ "$packaged" -eq 0 ]] || result=1; exit "$result"
}
trap finish EXIT
cd "$repo_dir"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}" OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}" PYTHONUNBUFFERED=1
git rev-parse HEAD > "$out/git_commit.txt"; git status --short > "$out/git_status.txt"
smoke=(); [[ "${SMOKE:-0}" == 1 ]] && smoke=(--smoke)
"$python_bin" -m confirmation_analysis.later_activity --historical-build "$historical" --generation-build "$generation" \
    --ecb-minute-dir "$raw/Barchart_futures_1min" --ecb-five-dir "$raw/Barchart_futures_confirmation" --ecb-five-dir "$raw/Barchart_futures" \
    --fed-dir "$raw/Barchart_futures_fed" --fed-minute-dir "$raw/Barchart_futures_fed_1min" --fed-calendar "$calendar" --releases "$releases" \
    --plan "$plan" --output "$out/results" --private-dir "$private" ${smoke[@]+"${smoke[@]}"}
"$python_bin" -m confirmation_analysis.later_activity_subsets --panel "$private/later_activity_panel.csv" --main-run "$out/results" --output "$out/subsets"
