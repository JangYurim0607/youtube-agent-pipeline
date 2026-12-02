#!/usr/bin/env bash
# real_clips/shot1.mp4·shot2.mp4 (실제 로블록스 플레이 녹화) + intro_frames/shot3~6.png
# (모션 그래픽)를 받아서 intro_video.mp4 를 만든다.
# 실행: bash build_intro_video.sh
# shot3~6의 캡션을 고치려면 먼저 build_intro_frames.py 의 SHOTS 를 고치고 실행.
set -euo pipefail
cd "$(dirname "$0")"

python3 build_intro_frames.py

mkdir -p intro_clips
cp real_clips/shot1.mp4 intro_clips/shot1.mp4
cp real_clips/shot2.mp4 intro_clips/shot2.mp4

NAMES=(shot3 shot4 shot5 shot6)
DURS=(7 5 5 4)

for i in "${!NAMES[@]}"; do
  n=${NAMES[$i]}
  d=${DURS[$i]}
  ffmpeg -y -loop 1 -i "intro_frames/$n.png" -t "$d" \
    -vf "fade=t=in:st=0:d=0.4,fade=t=out:st=$((d-1)):d=0.6,format=yuv420p" \
    -r 30 -c:v libx264 -crf 20 -pix_fmt yuv420p "intro_clips/$n.mp4" -loglevel error
done

{
  for n in shot1 shot2 shot3 shot4 shot5 shot6; do
    echo "file 'intro_clips/$n.mp4'"
  done
} > intro_concat.txt

ffmpeg -y -f concat -safe 0 -i intro_concat.txt -c copy intro_video.mp4 -loglevel error
rm -rf intro_clips intro_concat.txt
echo "done: intro_video.mp4"
