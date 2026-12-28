#!/bin/sh
# Sharp flat videos, 1080p at 24 a second, with sound that follows the camera: tools/flat.sh [wave] [lee_shore]
# Hours of work (about 2-3 for the wave, 4 for the lee shore on an M4). Can be stopped and started. Each ends in renders/NAME_flat_1080.mp4,
# and in renders/share/ too, if that is there.
cd "$(dirname "$0")/.."; set -e
for s in ${*:-wave lee_shore}; do
  case $s in wave) f=108:372; o="--flat"; n=great_wave; at="--span 4.5 15.5";; lee_shore) f=0:480; o=; n=lee_shore; at=;; *) echo "no such scene: $s"; exit 1;; esac
  echo "== $s"; python3 tools/render.py blender/shot_$s.py renders/flat/$s $f --batch 24 -- $o --width 1920 --samples 32
  python3 tools/encode.py renders/flat/$s renders/flat/$s.mp4 --night
  python3 tools/sound.py $s --flat $at --video renders/flat/$s.mp4 renders/${n}_flat_1080.mp4
  [ -d renders/share ] && ln -f renders/${n}_flat_1080.mp4 renders/share/; echo "DONE $s"
done
