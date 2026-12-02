#!/usr/bin/env bash
# intro_frames/*.png 를 받아서 intro_video.mp4 를 만든다.
# 실행: bash build_intro_video.sh  (먼저 python3 build_intro_frames.py 로 프레임을 만들어야 함)
set -euo pipefail
cd "$(dirname "$0")"

python3 build_intro_frames.py

mkdir -p intro_clips
NAMES=(shot1 shot2 shot3 shot4 shot5 shot6)
DURS=(4 5 7 5 5 4)

for i in "${!NAMES[@]}"; do
  n=${NAMES[$i]}
  d=${DURS[$i]}
  ffmpeg -y -loop 1 -i "intro_frames/$n.png" -t "$d" \
    -vf "fade=t=in:st=0:d=0.4,fade=t=out:st=$((d-1)):d=0.6,format=yuv420p" \
    -r 30 -c:v libx264 -crf 20 -pix_fmt yuv420p "intro_clips/$n.mp4" -loglevel error
done

{
  for n in "${NAMES[@]}"; do
    echo "file 'intro_clips/$n.mp4'"
  done
} > intro_concat.txt

ffmpeg -y -f concat -safe 0 -i intro_concat.txt -c copy intro_video.mp4 -loglevel error
rm -rf intro_clips intro_concat.txt
echo "done: intro_video.mp4"
