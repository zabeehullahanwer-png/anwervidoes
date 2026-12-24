#!/bin/bash
# Al-Midad ad (9:16, 24 fps). Usage:  CONTACT="0300-0000000" brand/ads/almidad/build.sh SOURCE.mp4
# Needs: SR_MODEL=path/to/realesr-general-x4v3.onnx  (huggingface.co/CoderViking/realesr-general-x4v3-onnx, BSD-3)
# vo.flac (closing line, synthetic) was made with tts.py + onnx-community/chatterbox-multilingual-ONNX (MIT).
set -e
R=$(cd "$(dirname "$0")/../../.." && pwd); D=$R/brand/ads/almidad; export PYTHONPATH=$D
SRC=$(realpath "$1"); W=$R/videos/work/ad; OUT=$R/videos/edited; mkdir -p "$W/src" "$W/sr" "$W/ov" "$OUT" "$R/videos/raw"; cd "$W"
[ "$SRC" -ef "$R/videos/raw/ad.mp4" ] || cp "$SRC" "$R/videos/raw/ad.mp4"
[ -f src/0479.png ] || ffmpeg -v error -y -i "$SRC" -start_number 0 src/%04d.png
P=(); for k in 0 1 2 3; do python3 $D/enhance.py $k & P+=($!); done; for p in "${P[@]}"; do wait $p; done     # cached in sr/
python3 $D/cfg.py; python3 $D/audio.py; rm -f ov/*.png
P=(); for k in 0 1 2 3; do node $D/render_overlay.js cfg.json ov $k 4 & P+=($!); done; for p in "${P[@]}"; do wait $p; done
N=$(python3 -c "import json;print(json.load(open('cfg.json'))['frames'])"); Q=$(((N+3)/4)); rm -f part*.mp4; P=()
for k in 0 1 2 3; do python3 $D/compose.py $((k*Q)) $(((k+1)*Q)) part$k.mp4 & P+=($!); done; for p in "${P[@]}"; do wait $p; done
printf "file part%d.mp4\n" 0 1 2 3 > parts.txt
ffmpeg -v error -y -f concat -i parts.txt -i mix.wav -map 0:v -map 1:a -c:v libx264 -crf 18 -preset medium -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 192k -movflags +faststart -shortest "$OUT/almidad-ad_reel.mp4"
ffprobe -v error -show_entries format=duration,size,bit_rate -of default=nw=1 "$OUT/almidad-ad_reel.mp4"
