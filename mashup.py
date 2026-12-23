"""Local mashup analysis. References are mono 11025 Hz, vocals stereo 44100 Hz."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import numpy as np

RATE = 11025
HOP = 110

def grid(y):
    # Blend full-band and low-frequency attacks. Refine candidates over many beats.
    y=y[:RATE*240]
    frames=y[:len(y)//HOP*HOP].reshape(-1,HOP)
    bass=frames.reshape(-1,5,22).mean(axis=2)
    energy=np.sqrt(np.mean(frames**2,axis=1)+2*np.mean(bass**2,axis=1))
    onset=np.maximum(0,np.diff(energy,prepend=0))
    onset=np.minimum(onset, np.percentile(onset,99.8)+1e-7)
    onset=np.convolve(onset,[.25,.5,.25],mode='same')
    n=1<<(2*len(onset)).bit_length()
    ac=np.fft.irfft(abs(np.fft.rfft(onset,n))**2,n)
    bpms=np.arange(76,165,.05)
    period=60*RATE/HOP/bpms
    score=np.zeros_like(bpms)
    for lag in [1,2,3,4,8,16,32,64]:
        i=period*lag
        score+=np.interp(i,np.arange(n),ac,right=0)/lag**.28
    score*=1-.08*((bpms-118)/50)**2
    idx=score.argmax()
    if ac[0]<1e-7 or score[idx]<ac[0]*.3:
        return 0.,0.
    bpm=round(float(bpms[idx]),2)
    phases=(np.arange(len(onset))/period[idx])%1
    bins=np.bincount(np.floor(phases*100).astype(int),weights=onset,minlength=100)
    peak=sum(np.roll(bins,k) for k in range(-3,4)).argmax()
    phase=((peak+50)%100-50)*.01*60/bpm
    return bpm,phase

def key(y):
    size=8192
    freq=np.fft.rfftfreq(size,1/RATE)
    use=(freq>55)&(freq<1700)
    notes=np.round(69+12*np.log2(freq[use]/440)).astype(int)%12
    win=np.hanning(size)
    chroma=np.zeros(12)
    for i in range(0,len(y)-size+1,max(size//2,len(y)//450)):
        amp=abs(np.fft.rfft(y[i:i+size]*win))[use]
        hist=np.bincount(notes,weights=amp**1.4,minlength=12)
        chroma+=hist/(hist.sum()+1e-5)
    # Major / minor profiles, encoded as 0..11 and 12..23.
    profiles=[[6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88],
              [6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17]]
    scores=[np.dot(chroma-chroma.mean(),np.roll(p,k))/np.std(p) for p in profiles for k in range(12)]
    return int(np.argmax(scores)) if max(scores)>.12*chroma.sum() else -1

def mash(data):
    na,nb,manual=struct.unpack_from('<iii',data)
    if min(na,nb)<44100 or not -12<=manual<=12:
        raise ValueError('Invalid length or pitch')
    i,j=na//4,nb//4
    if len(data)!=12+4*(i+j+2*na):
        raise ValueError('Invalid buffer')
    raw=np.frombuffer(data,dtype='<f4',offset=12)
    a,b=raw[:i],raw[i:i+j]
    vocal=raw[i+j:].reshape(2,na)
    ba,pa=grid(a)
    bb,pb=grid(b)
    ka,kb=key(a),key(b)
    ratio=bb/ba if ba and bb else 1.
    if ratio>2**.5: ratio/=2
    if ratio<.5**.5: ratio*=2
    offset=pb-pa/ratio if ba and bb else 0.
    if bb:
        beat=60/bb
        offset=(offset+beat/2)%beat-beat/2
    def major(k): return (k%12+(3 if k>=12 else 0))%12
    shift=((major(kb)-major(ka)+6)%12-6 if min(ka,kb)>=0 else 0)+manual
    exe=shutil.which('ffmpeg')
    if not exe:
        exe=str(next((Path(os.environ['LOCALAPPDATA'])/'Microsoft/WinGet/Packages').glob('Gyan.FFmpeg_*/ffmpeg*/bin/ffmpeg.exe')))
    fx=f'rubberband=tempo={ratio:.9f}:pitch={2**(shift/12):.9f}:formant=preserved:pitchq=quality'
    fmt=['-f','f32le','-ar','44100','-ac','2']
    result=subprocess.run([exe,'-v','error',*fmt,'-i','pipe:0','-af',fx,*fmt,'pipe:1'],
        input=vocal.T.tobytes(),capture_output=True,check=True,timeout=450,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if not result.stdout: raise ValueError('Empty render')
    return struct.pack('<7f',ba,bb,ka,kb,shift,offset,ratio)+result.stdout
