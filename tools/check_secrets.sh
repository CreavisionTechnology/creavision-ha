#!/bin/sh
# Look for keys, tokens and passwords in the whole history, with a fixed version of gitleaks.
# Usage: check_secrets.sh [commit ...]   The commits whose history is read. Without any, HEAD.
set -eu

VERSION=8.30.1
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) build=darwin_arm64 sum=b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5 ;;
  Darwin-x86_64) build=darwin_x64 sum=dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709 ;;
  Linux-aarch64 | Linux-arm64) build=linux_arm64 sum=e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080 ;;
  Linux-x86_64) build=linux_x64 sum=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb ;;
  *) build='' sum='' ;;
esac

if [ -z "$build" ]; then
  # no build is listed for this machine, so it has to be installed
  gitleaks=$(command -v gitleaks) || { echo "check_secrets: install gitleaks first" >&2; exit 1; }
else
  cache="${XDG_CACHE_HOME:-$HOME/.cache}/creavision-ha"
  archive="$cache/gitleaks_${VERSION}_$build.tar.gz"
  sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }
  mkdir -p "$cache"
  work=$(mktemp -d "$cache/run.XXXXXX")
  trap 'rm -rf "$work"' EXIT
  if [ ! -f "$archive" ]; then
    curl -sSfL -o "$work/download" \
      "https://github.com/gitleaks/gitleaks/releases/download/v$VERSION/gitleaks_${VERSION}_$build.tar.gz"
    mv "$work/download" "$archive"
  fi
  if [ "$(sha256 "$archive")" != "$sum" ]; then
    rm -f "$archive"
    echo "check_secrets: gitleaks is not the file it should be; nothing was run" >&2
    exit 1
  fi
  tar -xzf "$archive" -C "$work" gitleaks
  gitleaks="$work/gitleaks"
fi

[ $# -gt 0 ] || set -- HEAD
cd "$(git rev-parse --show-toplevel)"
# gitleaks can pass over a commit that is not there, so make sure first
for tip in "$@"; do git rev-parse --quiet --verify "$tip^{commit}" >/dev/null || { echo "no such commit: $tip" >&2; exit 1; }; done
"$gitleaks" git --redact --no-banner --log-opts="$*" .
