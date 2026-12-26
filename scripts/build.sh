#!/usr/bin/env bash
# Build on a native Linux filesystem (including WSL2). No USB access needed.
set -euo pipefail

scripts=$(cd "$(dirname "$0")" && pwd)
if (( $# < 2 || $# > 3 )); then
    echo "Usage: $0 LENA.zip BUILD_DIRECTORY [--aw882xx]" >&2
    exit 2
fi
if [[ $# == 3 && $3 != --aw882xx ]]; then
    echo "Unknown amplifier option: $3" >&2
    exit 2
fi
for tool in git python3 simg2img debugfs e2fsck img2simg openssl kpartx; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
archive=$(realpath -e "$1")
build=$(realpath -m "$2")
if [[ "$build" == /mnt/[a-z]/* || "$build" == *" "* ]]; then
    echo "Choose a Linux build directory without spaces, e.g. ~/pdx213-build" >&2
    exit 2
fi

if [[ ! -e "$build" ]]; then
    mkdir -p "$build"
    git clone --depth 1 --branch 3.13.1 https://gitlab.nura.eco/nura/pmbootstrap.git "$build/pmb"
    git clone --depth 1 --branch v26.12 https://gitlab.nura.eco/nura/pmaports.git "$build/ports"
    # pmbootstrap reads channels.cfg from origin/main even on a release branch.
    git -C "$build/ports" fetch --depth 1 origin main:refs/remotes/origin/main
    python3 "$scripts/prepare.py" "$archive" "$build/ports" "${@:3}"

    jobs=$(nproc)
    if (( jobs > 14 )); then jobs=14; fi
    cat > "$build/pmbootstrap.cfg" <<EOF
[pmbootstrap]
aports = $build/ports
work = $build/pmbootstrap
device = sony-pdx213
ui = phosh
service_manager = systemd
jobs = $jobs
extra_space = 512
ssh_keys = False
user = user

[mirrors]
alpine = https://dl-cdn.alpinelinux.org/alpine/
pmaports = https://mirror.nura.eco/postmarketos/
systemd = https://mirror.nura.eco/postmarketos/extra-repos/systemd/
EOF
    # Match the empty work directory made by pmbootstrap 3.13.1 init.
    mkdir "$build/pmbootstrap"
    echo 9 > "$build/pmbootstrap/version"
    printf '%s\n' "${3:-standard}" > "$build/variant"
else
    if [[ ! -f "$build/variant" || $(cat "$build/variant") != "${3:-standard}" ]]; then
        echo "Use a new directory for the first build or a different board variant." >&2
        exit 1
    fi
    echo "Resuming the staged checkout in $build. Use a fresh path for changed sources."
fi

pmb() {
    local options=()
    if (( EUID == 0 )); then options+=(--as-root); fi
    "$build/pmb/pmbootstrap.py" "${options[@]}" -c "$build/pmbootstrap.cfg" \
        -p "$build/ports" -w "$build/pmbootstrap" "$@"
}

if [[ ${PDX213_PREPARE_ONLY:-0} == 1 ]]; then
    echo "Sources staged in $build/ports/device/testing"
    exit 0
fi

pmb kconfig check --categories community linux-sony-pdx213
pmb build --lax firmware-sony-pdx213 linux-sony-pdx213 device-sony-pdx213
ssh_options=(--no-sshd)
if [[ ${PDX213_SSH:-0} == 1 ]]; then ssh_options=(); fi
pmb install --single-partition --filesystem ext4 --no-sparse "${ssh_options[@]}"
pmb export --no-install "$build/export"
python3 "$scripts/check_images.py" "$build/export/boot.img" "$build/export/sony-pdx213.img"
echo "Verified images in $build/export. Flashing is a separate step."
