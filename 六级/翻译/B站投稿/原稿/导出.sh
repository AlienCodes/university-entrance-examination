#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
for format in 16x9 4x3; do
  case "$format" in
    16x9) px=1920x1080 ;;
    4x3) px=1440x1080 ;;
  esac
  magick "原稿/CET6-$format.png" -colorspace sRGB -filter Lanczos -resize "$px!" -strip -sampling-factor 4:4:4 -quality 96 -interlace Plane "CET6-$format.jpg"
done
