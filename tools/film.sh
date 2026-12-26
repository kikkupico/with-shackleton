#!/bin/sh
# The moving pictures for the rough cut (tools/rough.py): flat, small, 12 a second. Can be stopped and started.
# The great wave and the lee shore are cut from the spheres already rendered.
cd "$(dirname "$0")/.."
for j in stromness:0:1800:2 canvas:0:600:2 farewell:0:276:2 landfall:0:288:2 landing:0:576:2 slide:0:264:2; do
  s=${j%%:*}; echo "== $s"; python3 tools/render.py blender/shot_$s.py renders/film/$s ${j#*:} --batch 48 -- --width 640 --samples 12 || echo "FAILED $s"
done
