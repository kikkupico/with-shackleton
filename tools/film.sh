#!/bin/sh
# The moving pictures for the rough cut (tools/rough.py): flat, small, 12 a second. Can be stopped and started.
# The great wave and the lee shore are cut from the spheres already rendered.
cd "$(dirname "$0")/.."
for j in beach:132:672:2 farewell:0:1080:2 night:0:1080:2 canvas:0:600:2 landfall:0:288:2 landing:0:216:2; do
  s=${j%%:*}; o=$s; [ $s = farewell ] && o=boarding;      # renders/film/farewell holds the older, shorter take
  echo "== $s"; python3 tools/render.py blender/shot_$s.py renders/film/$o ${j#*:} --batch 48 -- --width 640 --samples 12 || echo "FAILED $s"
done
