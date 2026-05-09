#!/usr/bin/env bash
set -euo pipefail

REPO="Yamato-Security/hayabusa"
DEST="./hayabusa"

os="$(uname -s)"
arch="$(uname -m)"

case "$os" in
  Darwin)
    platform_os="mac"
    case "$arch" in
      arm64|aarch64) platform_arch="aarch64" ;;
      x86_64)        platform_arch="x64" ;;
      *) echo "Unsupported macOS architecture: $arch" >&2; exit 1 ;;
    esac
    ;;
  Linux)
    platform_os="lin"
    case "$arch" in
      aarch64|arm64) platform_arch="aarch64-gnu" ;;
      x86_64)        platform_arch="x64-gnu" ;;
      *) echo "Unsupported Linux architecture: $arch" >&2; exit 1 ;;
    esac
    ;;
  *)
    echo "Unsupported OS: $os" >&2
    exit 1
    ;;
esac

asset_suffix="${platform_os}-${platform_arch}.zip"

if [ -e "$DEST" ]; then
  echo "$DEST already exists. Remove it first if you want to reinstall." >&2
  exit 1
fi

echo "Looking up latest Hayabusa release for ${platform_os}-${platform_arch}..."
release_json="$(curl -fsSL "https://api.github.com/repos/${REPO}/releases/latest")"

asset_url="$(printf '%s' "$release_json" | python3 -c '
import json, sys
data = json.load(sys.stdin)
suffix = sys.argv[1]
for asset in data["assets"]:
    name = asset["name"]
    # match the per-platform binary zip, not the all-platforms bundle
    if name.endswith(suffix) and "all-platforms" not in name and "live-response" not in name:
        print(asset["browser_download_url"])
        break
' "$asset_suffix")"

if [ -z "$asset_url" ]; then
  echo "No matching asset found for suffix: $asset_suffix" >&2
  exit 1
fi

tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

zip_path="${tmp_dir}/hayabusa.zip"
echo "Downloading $asset_url"
curl -fsSL -o "$zip_path" "$asset_url"

echo "Extracting..."
mkdir -p "${tmp_dir}/extract"
unzip -q "$zip_path" -d "${tmp_dir}/extract"

# Most release zips contain a single top-level directory; move it to $DEST.
# Fall back to moving the whole extract dir if files are at the zip root.
inner="$(find "${tmp_dir}/extract" -mindepth 1 -maxdepth 1 -type d | head -n1)"
if [ -n "$inner" ] && [ "$(find "${tmp_dir}/extract" -mindepth 1 -maxdepth 1 | wc -l | tr -d ' ')" = "1" ]; then
  mv "$inner" "$DEST"
else
  mv "${tmp_dir}/extract" "$DEST"
fi

# Locate the versioned binary, ensure it's executable, and symlink to a stable name.
binary="$(find "$DEST" -maxdepth 1 -type f -name 'hayabusa-*' ! -name '*.zip' | head -n1)"
if [ -z "$binary" ]; then
  echo "Could not locate Hayabusa binary inside $DEST" >&2
  exit 1
fi
chmod +x "$binary"
ln -sf "$(basename "$binary")" "$DEST/hayabusa"

echo "Installed Hayabusa to $DEST (binary: $(basename "$binary") -> hayabusa)"
ls "$DEST"
