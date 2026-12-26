Preview videos of an exported monster FBX in a headless browser. Setup: copy this folder to /tmp/three, run `npm i three@0.170` there, then `bash all.sh <Unity art folder> <Name> <distance> <look height> <emission> Clip:from-to:angle ...` (frames at 30 fps).
Env: EXPO=exposure, DUMMY=metres puts a 1.77 m person in front of the monster; camera angle 999 = that person's own view.

`hold.js` + `hold.html`: stills of the weapons in `Art/Weapons`, alone (`side`) or in the gloved hand (`hand`, `fp` = first person on a phone).

`hands.js` + `hands.html`: the first-person arms in `Art/Hands`, stills or video, with a weapon or the potion in hand.
