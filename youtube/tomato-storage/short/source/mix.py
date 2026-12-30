import os,json,numpy as np,wave,subprocess,re
from supertonic import TTS
S=os.environ['SUPERTONIC_DIR'];R=44100;D=40.6/1.3;N=int(R*D)
t=TTS(model='supertonic-2',model_dir=S,auto_download=False);st=t.get_voice_style('F2')
L=[(.25,'토마토, 냉장고에 넣어도 될까요?'),(3.0,'삼 일까지는 향이 크게 안 줄어요.'),(6.0,'그런데 칠 일이면 뚝 떨어집니다.'),(9.15,'꺼내 둬도, 다 돌아오진 않아요.'),(11.85,'질문은 딱 두 개!'),(13.75,'다 익었나요? 아직이면, 실온에 두세요.'),(17.45,'이삼일 안에 먹으면 실온, 아니면 냉장고에 며칠만.'),(21.9,'자른 건 바로 냉장고예요.'),(24.6,'헷갈리면, 이 화면을 캡처해 두세요.'),(29.45,'여러분 집 토마토는요?')]
v=np.zeros(N);end=0
for s,x in L:
    w,_=t.synthesize(x,voice_style=st,lang='ko',speed=1.15,total_steps=12);a=np.asarray(w).squeeze();i=np.where(abs(a)>.01)[0];a=a[max(0,i[0]-800):i[-1]+2000]
    a=a/abs(a).max()*.85;assert s>=end-.01,(x,end);k=int(s*R);assert k+len(a)<=N,x;v[k:k+len(a)]+=a;end=s+len(a)/R;print(f'{s:.2f}-{end:.2f} {x}')
subprocess.check_call(['python3','-I','music.py','music.wav'])
b=np.frombuffer(wave.open('music.wav').readframes(10**9),'<i2')/32768;b=np.pad(b,(0,max(0,N-len(b))))[:N]
f=R//30;n=round(D*30);e=np.array([np.sqrt((v[i*f:(i+1)*f]**2).mean()) if i*f<N else 0 for i in range(n)])
sm=np.convolve(e,[.2,.6,.2],'same');sm=np.clip(sm/np.percentile(sm[sm>.02],85),0,1);sm[sm<.12]=0
open('env.js','w').write('const ENV='+json.dumps([round(float(x),2) for x in sm]))
duck=np.interp(np.arange(N),np.arange(n)*f,np.convolve(e>.02,np.ones(9)/9,'same'));o=v+b*(.42-.24*duck);o*=.89/abs(o).max()
for name,x in(('mix.wav',o),('voice.wav',v)):
    w=wave.open(name,'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(R);w.writeframes((x*32767).astype('<i2').tobytes());w.close()
