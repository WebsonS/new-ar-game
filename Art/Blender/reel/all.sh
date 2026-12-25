# all.sh <dir> <Name> <dist> <h> <emission> spec...  : one ffmpeg part per spec, three at a time, then joined
D=$1 N=$2 X=$3 H=$4 E=$5; shift 5; i=0; rm -f /tmp/three/p_$N*; for s in "$@"; do i=$((i+1)); printf '%s\0' "$s" "/tmp/three/p_${N}_$(printf %02d $i).mp4"; done | xargs -0 -n2 -P3 sh -c 'node /tmp/three/reel.js "'$D'" '$N' "$1" "$0" '$X' '$H' '$E' | grep -v clips'
ls /tmp/three/p_${N}_*.mp4 | sed "s/^/file /" > /tmp/three/l_$N; ffmpeg -y -loglevel error -f concat -safe 0 -i /tmp/three/l_$N -c copy /mnt/project-files/renders/monsters/${N}_moves.mp4
