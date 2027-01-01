"""Builds ../data.json and ../audio/*.mp3. Usage: python3 build.py <voices_dir> [text|<voice-id>]"""
import sys,json,re,subprocess,warnings
warnings.filterwarnings('ignore')
import numpy as np
V=sys.argv[1]; job=sys.argv[2]
from piper_tts import PiperVoice, SynthesisConfig
L=[]
for l in open('lessons.txt',encoding='utf8'):
    l=l.strip()
    if not l: continue
    if l[0]=='#': a,b=l[2:].split('|'); L.append(dict(t=[a,b],w=[],p=[]))
    else:
        r=l.lstrip('> ').split('|'); assert len(r)==4,l
        L[-1]['p' if l[0]=='>' else 'w'].append(r)
assert len(L)==20 and all(len(x['w'])==12 and len(x['p'])==5 for x in L),[(x['t'],len(x['w']),len(x['p'])) for x in L]
P={'kk':[],'en':[],'es':[]}
for l in open('pairs.txt',encoding='utf8'):
    f=l.strip().split('|'); P[f[0]].append(f[1:])
C={'en':0,'es':1,'kk':2}
VO={'en-f':('en_US-ljspeech-medium',None),'en-m':('en_US-john-medium',None),'kk-f':('kk_KZ-issai-high',4),'kk-m':('kk_KZ-issai-high',0),'es-f':('es_ES-sharvard-medium',1),'es-m':('es_ES-davefx-medium',None)}
if job=='text':
    ipa={}
    for lg,v in (('en','en-m'),('es','es-m')):
        m=PiperVoice.load(f'{V}/{VO[v][0]}.onnx'); ipa[lg]={}
        if lg=='en': m.config.espeak_voice='en-us'
        for x in L:
            for r in x['w']+x['p']:
                s=r[C[lg]]; ipa[lg][s]=' '.join(''.join(q) for q in m.phonemize(s)).strip(' .?!')
        for p in P[lg]:
            for s in p[:2]: ipa[lg][s]=''.join(m.phonemize(s)[0]).strip(' .')
    json.dump(dict(lessons=L,pairs=P,grammar=json.load(open('grammar.json',encoding='utf8')),ipa=ipa),open('../data.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
    sys.exit()
name,sp=VO[job]; lg=job[:2]
import onnxruntime as ort
m=PiperVoice.load(f'{V}/{name}.onnx'); sr=m.config.sample_rate
packs=[[r[C[lg]] for r in x['w']+x['p']] for x in L]+[[s for p in P[lg] for s in p[:2]]]
idx=[]
for i,pk in enumerate(packs):
    buf=[np.zeros(int(sr*.15))]; n=len(buf[0]); ix=[]
    for s in pk:
        t=s if s[-1] in '.?!' else s+'.'
        a=np.concatenate([c.audio_float_array for c in m.synthesize(t,SynthesisConfig(speaker_id=sp,length_scale=1.1))])
        nz=np.where(abs(a)>.01)[0]; a=a[max(0,nz[0]-int(.04*sr)):nz[-1]+int(.08*sr)]
        a=a/abs(a).max()*.85
        ix.append([round(n/sr,3),round((n+len(a))/sr,3)]); buf+=[a,np.zeros(int(sr*.25))]; n+=len(a)+int(sr*.25)
    idx.append(ix); pcm=(np.concatenate(buf)*32767).astype('<i2').tobytes()
    subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar',str(sr),'-ac','1','-i','-','-b:a','40k',f'../audio/{job}-{i}.mp3'],input=pcm,check=True)
json.dump(idx,open(f'../audio/{job}.json','w'))
