#!/usr/bin/env bash
# Run from the repository root in the locked dev environment.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

export_profile() {
    local profile="$1" dir="$2"
    local -a extras
    case "$profile" in
        core) extras=(--all-extras --no-extra qlib --no-extra quantzone) ;;
        minute) extras=(--extra minute-fusion --extra tushare) ;;
        qlib|quantzone) extras=(--extra "$profile") ;;
        all) extras=(--all-extras) ;;
        *) echo "Unknown dependency profile: $profile" >&2; return 2 ;;
    esac
    (cd "$dir" && uv export --locked "${extras[@]}" --format requirements-txt \
        --no-annotate --no-header --no-hashes --no-emit-project --no-emit-local \
        --no-emit-package research-code-quality)
}

audit_profile() {
    local profile="$1" requirements="$scratch/$1.txt"
    echo "Auditing $profile"
    export_profile "$profile" . > "$requirements"
    [[ -s "$requirements" ]] || { echo "Empty $profile export" >&2; return 1; }
    python -m pip_audit --strict --no-deps --disable-pip -r "$requirements"
}

check_changes() {
    local base="$1" profile file
    [[ "$base" =~ ^[a-f0-9]{40}$ ]] || { echo "Invalid audit base" >&2; return 2; }
    git diff --no-renames --name-only "$base" -- > "$scratch/changes"
    if grep -Eq '^(pyproject.toml|uv.lock)$' "$scratch/changes"; then
        mkdir "$scratch/base"
        for file in pyproject.toml uv.lock; do
            git show "$base:$file" > "$scratch/base/$file"
        done
    fi
    for profile in qlib quantzone; do
        if grep -Ei "^(src|scripts|tests)/.*$profile" "$scratch/changes" >/dev/null; then
            audit_profile "$profile"
        elif [[ -d "$scratch/base" ]]; then
            export_profile "$profile" "$scratch/base" > "$scratch/old"
            export_profile "$profile" . > "$scratch/new"
            if ! cmp -s "$scratch/old" "$scratch/new"; then
                audit_profile "$profile"
            fi
        fi
    done
}

scratch="$(mktemp -d "${TMPDIR:-/tmp}/dependency-audit.XXXXXXXX")"
trap 'rm -rf -- "$scratch"' EXIT
case "${1:-}" in
    quality)
        audit_profile core
        audit_profile minute
        if [[ -n "${AUDIT_BASE_SHA:-}" ]]; then check_changes "$AUDIT_BASE_SHA"; fi
        ;;
    *) audit_profile "${1:-}" ;;
esac
