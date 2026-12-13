"""Cue a short line of Chinese at a phrase boundary near the corresponding acoustic pause."""
import re
import numpy as np

def subtitles(text,audio,rate):
    if len(text)<=40:return [(0.,text)]
    units=re.findall(r'[^，。？！；：、]+[，。？！；：、]+[”’》）]*|[^，。？！；：、]+$',text)
    rows=[];line=''
    for u in units:
        if line and (len(line)+len(u)>39 or (len(line)>17 and line.rstrip('”’》）')[-1] in '。？！')):
            rows.append(line);line=''
        line+=u
    if line:rows.append(line)
    if len(rows)==1:return [(0.,text)]
    block=rate//100
    n=len(audio)//block
    if n<50:return [(0.,text)]
    peak=np.sqrt(np.mean(audio[:n*block].reshape(n,block)**2,axis=1))
    smooth=np.convolve(peak,np.ones(7)/7,mode='same')
    def weight(s):
        return sum(1 if ch not in '，。？！；：、' else 2.5 if ch in '。？！' else 1.5 for ch in s)
    weights=[weight(s) for s in rows];bounds=[0.]
    for i in range(1,len(rows)):
        target=n*sum(weights[:i])/sum(weights)
        lo=max(round(bounds[-1]*100)+40,int(target-85));hi=min(n-25,int(target+85))
        if hi<=lo:bounds.append(target/100);continue
        ix=np.arange(lo,hi)
        score=smooth[ix]/(np.percentile(smooth,70)+1e-5)+.13*((ix-target)/85)**2
        bounds.append(float(ix[np.argmin(score)])/100)
    return list(zip(bounds,rows,strict=True))
