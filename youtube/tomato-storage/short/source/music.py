import sys,wave,array,math,random
R=44100;D=40.6/1.3;N=int(R*D);b=[0.0]*N;random.seed(3)
def tone(t,f,a,d,h=(1,.35,.12)):
    s=int(t*R)
    for i in range(min(int(d*R),N-s)):
        x=i/R; b[s+i]+=a*min(1,x/.004)*math.exp(-x*4.5/d)*sum(k*math.sin(2*math.pi*f*m*x) for k,m in zip(h,(1,2,4)))
n=lambda m:440*2**((m-69)/12)
beat=60/104; ch=[(60,[72,76,79,84]),(57,[69,72,76,81]),(65,[72,77,81,84]),(55,[71,74,79,83])]
pat=[0,2,1,3,2,None,1,2]; i=0;t=0
while t<D-1.2:
    root,ns=ch[(i//8)%4]; k=pat[i%8]
    if k is not None: tone(t,n(ns[k]),.16,.5)
    if i%4==0: tone(t,n(root-12),.26,.8,(1,.2,.05))
    t+=beat/2;i+=1
for c in (3.6,11.6,15.2,17.6,22.4,28.2,31.6,38): c/=1.3;tone(c,880,.2,.18);tone(c+.07,1318.5,.2,.25)
f=int(R*.8)
for j in range(f): b[N-1-j]*=j/f
m=max(map(abs,b)); w=wave.open(sys.argv[1],"wb");w.setnchannels(1);w.setsampwidth(2);w.setframerate(R)
w.writeframes(array.array("h",(int(x/m*.6*32767) for x in b)).tobytes());w.close()
