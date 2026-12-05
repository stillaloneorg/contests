"""Synthetic moving dots for LASCO C3 512-px day folders (frame_NN.jpg + times.json).
The same code and distribution are used by the project to build its scoring set (published rules):
  brightness: peak 2 to 4 times the frame-to-frame noise for two thirds of dots, 4 to 6 for one third
  track length: 5 to 15 frames; speed 1 to 60 px/h (log-uniform), any direction, >=0.75 px/h from the stellar drift
  40% curved (sagitta 2 to 8 px over the track); +-25% brightness flicker per frame; Gaussian sigma 0.9 px
  60 to 235 px from the image centre, away from saturated pixels and >=15 px from other dots
Overlay avoid tracks are refused within 15 px at any planned position in the same frame.
"""
import json, os, numpy as np
from PIL import Image
VSTAR=np.array([1.35,0.0]); C=255.5
yy,xx=np.mgrid[:512,:512]; R=np.hypot(xx-C,yy-C)
def load_day(d):
    times=json.load(open(os.path.join(d,'times.json'))); names=sorted(times)
    cube=np.stack([np.asarray(Image.open(os.path.join(d,n)).convert('L'),dtype=np.float32) for n in names])
    return names,np.array([times[n] for n in names]),cube
def noise_sigma(cube):
    ann=(R>100)&(R<200); s=[]
    for i in range(3,len(cube)-3,6):
        nb=[k for k in range(i-3,i+4) if k!=i]; v=(cube[i]-np.median(cube[nb],axis=0))[ann]
        s.append(1.4826*np.median(np.abs(v-np.median(v))))
    return float(np.median(s))
def draw(rng,cube,t,sigma,others,avoid=()):
    n=len(cube)
    for _ in range(5000):
        amp=rng.uniform(2,4) if rng.random()<2/3 else rng.uniform(4,6)
        L=int(rng.integers(5,16)); s0=int(rng.integers(0,n-L+1))
        speed=float(np.exp(rng.uniform(np.log(1.0),np.log(60.0)))); ang=rng.uniform(0,2*np.pi)
        v=speed*np.array([np.cos(ang),np.sin(ang)])
        if np.hypot(*(v-VSTAR))<0.75: continue
        r0=rng.uniform(60,235); th=rng.uniform(0,2*np.pi); x0=C+r0*np.cos(th); y0=C+r0*np.sin(th)
        tt=t[s0:s0+L]-t[s0]; T=max(tt[-1],1e-3); acc=np.zeros(2); curved=bool(rng.random()<0.4)
        if curved:
            sag=rng.uniform(2,8)*rng.choice([-1,1]); acc=8*sag/T**2*np.array([-np.sin(ang),np.cos(ang)])
        P=np.array([[x0,y0]])+tt[:,None]*v+0.5*tt[:,None]**2*acc
        rr=np.hypot(P[:,0]-C,P[:,1]-C)
        if rr.min()<60 or rr.max()>235: continue
        if any(np.hypot(*(P[0]-np.array(o[0]))) <15 for o in others): continue
        if any(str(s0+k) in track and np.hypot(*(pos-np.array(track[str(s0+k)]))) <15.0 for track in avoid for k,pos in enumerate(P)): continue
        if not all(cube[s0+k,int(round(py))-2:int(round(py))+3,int(round(px))-2:int(round(px))+3].max()<235 for k,(px,py) in enumerate(P)): continue
        return dict(amp_sigma=round(float(amp),2),amp_grey=round(float(amp*sigma),2),length=L,first_frame=s0,speed_px_h=round(speed,3),
                    curved=curved,vel=v.round(3).tolist(),acc=acc.round(3).tolist(),flicker=rng.uniform(0.75,1.25,L).round(3).tolist(),
                    track={str(s0+k):[round(float(px),2),round(float(py),2)] for k,(px,py) in enumerate(P)})
    raise RuntimeError('no site')
def add(cube,dot):
    for k,(f,(px,py)) in enumerate(dot['track'].items()):
        cube[int(f)]+=dot['amp_grey']*dot['flicker'][k]*np.exp(-((xx-px)**2+(yy-py)**2)/(2*0.9**2))
def save_day(cube,names,t,od):
    os.makedirs(od,exist_ok=True)
    for i,n in enumerate(names):
        Image.fromarray(np.uint8(np.clip(np.rint(cube[i]),0,255)),'L').save(os.path.join(od,n),quality=95)
    json.dump({n:round(float(x),4) for n,x in zip(names,t)},open(os.path.join(od,'times.json'),'w'),indent=1)
