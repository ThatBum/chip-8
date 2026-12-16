# usage: bash trace.sh <game> <mode>   (paths: see README.md)
H=$(cd "$(dirname "$0")" && pwd)
cd /tmp/work/cfg
ONE=$1 node "$H/octo_ref.js" /tmp/work/octo-src/Octo/js/emulator.js /tmp/work/chip8Archive /tmp/work/cfg
/tmp/work/micropython/ports/unix/build-standard/micropython -X heapsize=8m "$H/trace.py" "$H/../../src" /tmp/work/chip8Archive /tmp/work/cfg $1 $2
python3 - <<'PY'
a=open('trace_octo.txt').read().split('\n'); b=open('trace_ours.txt').read().split('\n')
for i,(x,y) in enumerate(zip(a,b)):
    X,Y=x.split(),y.split()
    if X[5]!=Y[5] or X[4]!=Y[4]:
        print(' first state/screen difference at line',i); print(' frame pc i dt V crc wait')
        for j in range(max(0,i-2),i+2): print(' octo',a[j]); print(' ours',b[j])
        break
else: print(' identical')
PY
