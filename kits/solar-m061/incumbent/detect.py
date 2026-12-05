"""Compact mover detector for a day of time-stamped coronagraph images.

The searches use measured frame times, so irregular cadence is supported.
A robust spatial bandpass and two temporal median reference models remove
instrument background and the approximately horizontal stellar drift.
Sparse peak association, lower-contrast line voting, and a coarse
shift-and-stack search supply track hypotheses. Native-pixel PSF fits and
foreground shape/flux consistency reject chance alignments and stellar
residuals. Tracks that describe the same path are consolidated.
Only numpy, scipy and Pillow are required.
"""
import argparse
import json
import math
import os
import time
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

def read_day(day):
    with open(os.path.join(day, "times.json")) as f:
        ts = json.load(f)
    names = sorted(ts)
    t = np.array([ts[k] for k in names], dtype=np.float64)
    cube = np.stack([np.asarray(Image.open(os.path.join(day, k)).convert("L"), dtype=np.float32) for k in names])
    return t, cube

def preprocess(t, cube):
    n,h,w = cube.shape
    y,x = np.mgrid[:h,:w]
    r = np.hypot(x-(w-1)/2,y-(h-1)/2)
    # Avoid the occulter, outer field boundary, blanked telemetry, and support edges.
    valid = (r>54)&(r<246)&(y<h-13)
    valid &= np.std(cube,axis=0)>0.65
    valid = ndi.binary_erosion(valid, iterations=2)
    # Two spatial scales: point-source signal, and its local background.
    background = ndi.gaussian_filter(cube, (0,2.5,2.5))
    detail = cube-background
    # Clip the excess of very sharp isolated pixels; preserve a compact Gaussian.
    adjacent = np.maximum.reduce([np.roll(detail,1,axis=1),np.roll(detail,-1,axis=1),
                                  np.roll(detail,1,axis=2),np.roll(detail,-1,axis=2)])
    cap = np.maximum(7.,2.15*adjacent+3.)
    clean = background + np.minimum(detail,cap)
    smooth = ndi.gaussian_filter(clean, (0,0.85,0.85))
    high = smooth - ndi.gaussian_filter(clean, (0,2.25,2.25))
    # Estimate drift by comparing spatially filtered images separated by ~4 hours.
    q = np.clip(high,-5,15)
    q -= np.median(q,axis=0)
    ys=slice(75,425); xs=slice(65,435);m=valid[ys,xs]
    velocities=[]
    for i in range(0,n-18,5):
        j=i+18; dt=t[j]-t[i]
        if not 2.5<dt<8:continue
        p=q[i,ys,xs][m]
        shifts=np.arange(max(0,int(.7*dt)),int(2.1*dt)+2)
        co=np.array([np.dot(p,q[j,ys,slice(65+k,435+k)][m]) for k in shifts])
        k=int(np.argmax(co))
        if 0<k<len(co)-1:
            den=co[k-1]+co[k+1]-2*co[k]
            off=(co[k-1]-co[k+1])/(2*den) if den<0 else 0
            velocities.append((shifts[k]+np.clip(off,-.5,.5))/dt)
    vstar=float(np.clip(np.median(velocities),1.1,1.65)) if velocities else 1.35
    # Median in star-aligned coordinates suppresses the stellar population.
    mid = t[n//2]
    registered = np.stack([ndi.shift(high[i], (0,-vstar*(t[i]-mid)),order=3,prefilter=True) for i in range(n)])
    stellar = np.median(registered,axis=0)
    res = np.stack([high[i]-ndi.shift(stellar,(0,vstar*(t[i]-mid)),order=3,prefilter=True) for i in range(n)])
    res -= np.median(res,axis=0)
    # Spatially smooth robust scale, with a temporal floor for persistent artifacts.
    temporal = np.median(np.abs(res),axis=0)*1.4826
    temporal = ndi.gaussian_filter(temporal,1.25)
    scales = np.empty_like(res)
    for i,im in enumerate(res):
        blocks=im.reshape(h//16,16,w//16,16).transpose(0,2,1,3).reshape(h//16,w//16,256)
        bm=np.median(blocks,axis=-1,keepdims=True)
        mad=1.4826*np.median(np.abs(blocks-bm),axis=-1)
        noise=ndi.zoom(mad,16,order=1)
        floor=max(0.40,float(np.percentile(noise[valid],25))*0.65)
        scales[i]=np.maximum(np.maximum(noise,0.65*temporal),floor)
    z = res/scales
    z[:,~valid]=-10
    return z,res,scales,valid,vstar,high,stellar

def raw_foreground(t,cube,vstar):
    """A star-aligned and sensor-fixed median model for source-shape checks."""
    mid=t[len(t)//2]
    reg=np.stack([ndi.shift(cube[i],(0,-vstar*(t[i]-mid)),order=3,prefilter=True) for i in range(len(t))])
    ref=np.median(reg,axis=0)
    fg=np.stack([cube[i]-ndi.shift(ref,(0,vstar*(t[i]-mid)),order=3,prefilter=True) for i in range(len(t))])
    fg-=np.median(fg,axis=0)
    return fg

def get_peaks(z,threshold=2.65):
    peaks=[]
    for im in z:
        iy,ix=np.nonzero((im>=threshold)&(im==ndi.maximum_filter(im,size=5)))
        h,w=im.shape
        b=(iy>1)&(iy<h-2)&(ix>1)&(ix<w-2); iy,ix=iy[b],ix[b]
        a=im[iy,ix]
        dx=(im[iy,ix-1]-im[iy,ix+1])/(2*np.minimum(im[iy,ix-1]+im[iy,ix+1]-2*a,-.01))
        dy=(im[iy-1,ix]-im[iy+1,ix])/(2*np.minimum(im[iy-1,ix]+im[iy+1,ix]-2*a,-.01))
        peaks.append(np.column_stack((ix+np.clip(dx,-.5,.5),iy+np.clip(dy,-.5,.5),a)))
    return peaks

def sample(im,xy):
    # Nearest pixel, vectorised; outside frame is invalid.
    x=np.rint(xy[:,0]).astype(np.int32); y=np.rint(xy[:,1]).astype(np.int32)
    ok=(x>=0)&(x<im.shape[1])&(y>=0)&(y<im.shape[0])
    result=np.full(len(x),-10.,dtype=np.float32)
    result[ok]=im[y[ok],x[ok]]
    return result

def seeds(t,z,peaks,vstar):
    n=len(t)
    maxz=np.stack([ndi.maximum_filter(im,3) for im in z])
    trees=[cKDTree(p[:,:2]) for p in peaks]
    hypotheses=[]
    for i in range(n-3):
        for gap in (2,3,5):
            j=i+gap
            if j>=n: continue
            dt=t[j]-t[i]
            if dt>2.0: continue
            p=peaks[i]; q=peaks[j]
            # Sparse pair search; long seed baseline limits velocity error.
            pairs=trees[i].sparse_distance_matrix(trees[j],max_distance=40*dt,output_type='ndarray')
            if not len(pairs): continue
            a=p[pairs['i'],:2]; b=q[pairs['j'],:2]
            vel=(b-a)/dt
            speed=np.linalg.norm(vel,axis=1)
            ok=(np.linalg.norm(vel-[vstar,0.],axis=1)>.65)&(speed>.25)&((speed<25)|((p[pairs['i'],2]>3.6)&(q[pairs['j'],2]>3.6)))
            a=a[ok]; vel=vel[ok]
            if not len(a): continue
            hits=np.full(len(a),2,dtype=np.int16)
            power=np.minimum(p[pairs['i'][ok],2],7)+np.minimum(q[pairs['j'][ok],2],7)
            for k in range(i+1,j):
                v=sample(maxz[k],a+vel*(t[k]-t[i]))
                hits+=(v>=2.35); power+=np.clip(v,-2,7)
            ok=(hits>=gap)&(power>=2.7*(gap+1))
            a=a[ok]; vel=vel[ok]; hits=hits[ok]; power=power[ok]
            if not len(a): continue
            for k in list(range(max(0,i-3),i))+list(range(j+1,min(n,j+4))):
                v=sample(maxz[k],a+vel*(t[k]-t[i]))
                hits+=(v>=2.35); power+=np.clip(v,-2,7)
            ok=(hits>=5)&(power>=13)
            a=a[ok]; vel=vel[ok]; hits=hits[ok]; power=power[ok]
            if len(a):
                hypotheses.append(np.column_stack((a-vel*t[i],vel,hits,power,np.full(len(a),i),np.full(len(a),j))))
    if not hypotheses: return np.empty((0,8))
    return np.concatenate(hypotheses)

def weak_seeds(t,z,peaks,vstar):
    """Second search for lower-S/N sources: score the actual samples along a
    proposed line rather than demanding a strong peak in every frame."""
    n=len(t)
    trees=[cKDTree(p[:,:2]) for p in peaks]
    # Mild positional forgiveness avoids losing a faint, subpixel centroid.
    soft=0.75*z+0.25*np.stack([ndi.maximum_filter(im,3) for im in z])
    proposals=[]
    for i in range(0,n-4,2):
        for gap in (4,7,10):
            j=i+gap
            if j>=n:continue
            dt=t[j]-t[i]
            if dt>3.2:continue
            p,q=peaks[i],peaks[j]
            pairs=trees[i].sparse_distance_matrix(trees[j],max_distance=18*dt,output_type='ndarray')
            if not len(pairs):continue
            a=p[pairs['i'],:2];b=q[pairs['j'],:2];v=(b-a)/dt
            za=p[pairs['i'],2];zb=q[pairs['j'],2]
            ok=(np.linalg.norm(v-[vstar,0],axis=1)>.8)&(np.linalg.norm(v,axis=1)>.4)&(np.maximum(za,zb)>=2.15)
            a=a[ok];v=v[ok];za=za[ok];zb=zb[ok]
            if not len(a):continue
            power=np.minimum(za,4)+np.minimum(zb,4)
            hits=np.full(len(a),2,dtype=np.int16)
            # Reject early on two well-separated intermediate frames.
            mids=list(dict.fromkeys([i+gap//3,i+2*gap//3]))
            for k in mids:
                val=sample(soft[k],a+v*(t[k]-t[i]))
                power+=np.clip(val,-2,4);hits+=(val>1.2)
            ok=(hits>=3)&(power>=(6.8 if gap==4 else 5.8))
            a=a[ok];v=v[ok];power=power[ok];hits=hits[ok]
            if not len(a):continue
            for k in range(i+1,j):
                if k in mids:continue
                val=sample(soft[k],a+v*(t[k]-t[i]))
                power+=np.clip(val,-2,4);hits+=(val>1.2)
            # A distinct run of repeated moderate signal.
            ok=(hits>=math.ceil((gap+1)*.7))&(power>=(2.25 if gap==4 else 1.75 if gap==7 else 1.55)*(gap+1))
            a=a[ok];v=v[ok];power=power[ok];hits=hits[ok]
            if not len(a):continue
            proposals.append(np.column_stack((a-v*t[i],v,hits,power,np.full(len(a),i),np.full(len(a),j))))
    if not proposals:return np.empty((0,8))
    return np.concatenate(proposals)

def dense_seeds(t,z,vstar):
    """Coarse shift-and-stack, retaining the best velocity at each spatial
    location in four velocity sectors. Avoid thousands of redundant seeds.
    """
    n,h,w=z.shape
    small=np.clip(z,-2.,4.).reshape(n,h//2,2,w//2,2).mean(axis=(2,4))
    H,W=small.shape[1:]
    proposals=[]
    segments=np.split(np.arange(n),np.flatnonzero(np.diff(t)>1.5)+1)
    for seg in segments:
        if len(seg)<9:continue
        for target,step,threshold in [(12,2.0,.78),(20,1.5,.61)]:
            length=min(target,len(seg))
            if length<9:continue
            starts=sorted(set(list(range(int(seg[0]),int(seg[-1])-length+2,max(4,length//2)))+[int(seg[-1])-length+1]))
            velocities=np.arange(-16.,16.001,step)
            for i in starts:
                j=i+length-1
                ref=(t[i]+t[j])/2
                tt=t[i:j+1]-ref
                best=np.full((4,H,W),-1e6,dtype=np.float32)
                bvx=np.zeros((4,H,W),dtype=np.float32);bvy=np.zeros_like(bvx)
                for vx in velocities:
                    for vy in velocities:
                        if np.hypot(vx-vstar,vy)<.8 or np.hypot(vx,vy)<.4:continue
                        dx=np.rint(vx*tt/2).astype(int);dy=np.rint(vy*tt/2).astype(int)
                        stack=np.zeros((H,W),dtype=np.float32)
                        for k,(x,y) in enumerate(zip(dx,dy)):
                            x0=max(0,-x);x1=min(W,W-x)
                            y0=max(0,-y);y1=min(H,H-y)
                            stack[y0:y1,x0:x1]+=small[i+k,y0+y:y1+y,x0+x:x1+x]
                        sector=int(vx>=0)+2*int(vy>=0)
                        improve=(stack>best[sector])
                        np.copyto(best[sector],stack,where=improve)
                        np.copyto(bvx[sector],vx,where=improve)
                        np.copyto(bvy[sector],vy,where=improve)
                for sector in range(4):
                    stack=best[sector]
                    # Select spatial maxima after maximising over nearby velocities.
                    iy,ix=np.nonzero((stack>=threshold*length)&(stack==ndi.maximum_filter(stack,3)))
                    ok=(iy>1)&(iy<H-2)&(ix>1)&(ix<W-2)
                    iy=iy[ok];ix=ix[ok]
                    if not len(ix):continue
                    power=stack[iy,ix]
                    vx=bvx[sector,iy,ix];vy=bvy[sector,iy,ix]
                    a=np.column_stack((ix*2+.5-vx*ref,iy*2+.5-vy*ref))
                    proposals.append(np.column_stack((a,vx,vy,np.full(len(a),length),power,np.full(len(a),i),np.full(len(a),j))))
    if not proposals:return np.empty((0,8))
    return np.concatenate(proposals)

def interpolate_paths(z,frames,xy):
    # xy is (hypothesis, frame, coordinate), continuous pixel centres.
    h,w=z.shape[1:]
    ix=np.floor(xy[:,:,0]).astype(np.int32);iy=np.floor(xy[:,:,1]).astype(np.int32)
    dx=xy[:,:,0]-ix;dy=xy[:,:,1]-iy
    ok=(ix>=0)&(iy>=0)&(ix<w-1)&(iy<h-1)
    ix=np.clip(ix,0,w-2);iy=np.clip(iy,0,h-2)
    k=frames[None,:]
    vals=(1-dx)*(1-dy)*z[k,iy,ix]+dx*(1-dy)*z[k,iy,ix+1]+(1-dx)*dy*z[k,iy+1,ix]+dx*dy*z[k,iy+1,ix+1]
    return np.where(ok,vals,-10.)

def integrated_tracks(t,z,peaks,hyps,vstar):
    """Refine coarse stack paths directly by the accumulated subpixel signal.
    This does not require a separately detected high-S/N peak on every frame.
    """
    trees=[cKDTree(p[:,:2]) for p in peaks]
    results=[]
    ij=hyps[:,6:8].astype(int)
    for i,j in np.unique(ij,axis=0):
        h=hyps[(ij[:,0]==i)&(ij[:,1]==j)]
        fr=np.arange(i,j+1)
        ref=(t[i]+t[j])/2; half=(t[j]-t[i])/2
        rel=(t[fr]-ref)/half
        # Centre position and displacement over half the window.
        p=h[:,:2]+h[:,2:4]*ref;d=h[:,2:4]*half
        par=np.column_stack((p,d))
        def calc(par):
            xy=par[:,None,:2]+par[:,None,2:]*rel[None,:,None]
            return interpolate_paths(z,fr,xy)
        v=calc(par)
        good=(np.mean(np.clip(v,-2.,4.),axis=1)>.72)&(np.sum(v>.4,axis=1)>=len(fr)*.48)
        par=par[good];v=v[good]
        if not len(par):continue
        best=np.sum(np.clip(v,-2,4),axis=1)
        # Coordinate descent in position and displacement: subpixel refinement.
        for step in (.65,.35):
            for axis in range(4):
                trial=par.copy();trial[:,axis]+=step
                val=calc(trial);power=np.sum(np.clip(val,-2,4),axis=1)
                improve=power>best
                par[improve]=trial[improve];best[improve]=power[improve]
                trial[:,axis]-=2*step
                val=calc(trial);power=np.sum(np.clip(val,-2,4),axis=1)
                improve=power>best
                par[improve]=trial[improve];best[improve]=power[improve]
        val=calc(par)
        # Trim empty ends; allow a modest number of nondetections within the run.
        for k in range(len(par)):
            v1=par[k,2:]/half;a1=par[k,:2]-v1*ref
            if np.linalg.norm(v1-[vstar,0])<.9 or np.linalg.norm(v1)<.5:continue
            if np.mean(np.clip(val[k],-2,4))<.95:continue
            # Select best coherent interval using a small fixed set of endpoints.
            vv=val[k]
            choices=np.flatnonzero(vv>.65)
            if len(choices)<8:continue
            l=choices[0];r=choices[-1]+1
            f=fr[l:r];vv=vv[l:r]
            keep=vv>.65
            span=len(f);n=int(keep.sum())
            if n<8 or n/span<.7 or np.median(vv)<(1.25 if span<=13 else 1.):continue
            if np.mean(np.clip(vv,-2,4))<(1.35 if span<=13 else 1.06):continue
            ff=f[keep];pred=a1+v1*t[ff,None]
            dd=[]
            for k2,p2 in zip(ff,pred):
                ds,index=trees[k2].query(p2,distance_upper_bound=1.8)
                if np.isfinite(ds):dd.append(ds)
            if len(dd)<5:continue
            rms=float(np.sqrt(np.mean(np.array(dd)**2)))
            if rms>1.15:continue
            strength=float(np.sum(np.clip(vv,-2,5)-1.15)/np.sqrt(span))
            quality=strength+.40*n+1.5*n/span-1.0*rms
            if quality<6.5:continue
            results.append(dict(frames=ff.tolist(),xy=pred.tolist(),score=float(quality),
               med=float(np.median(vv)),n=n,rms=rms,coverage=n/span,strength=strength,vx=float(v1[0]),vy=float(v1[1]),span=span,a=a1.tolist(),val=vv.tolist(),direct=True))
    return results

def fitline(t,xy):
    tt=t-t.mean()
    vel=(tt[:,None]*xy).sum(axis=0)/max(1e-9,(tt**2).sum())
    return xy.mean(axis=0)-vel*t.mean(),vel

def batch_fit(t,xy,mask):
    m=mask.astype(np.float64)
    n=m.sum(1)
    tm=(m@t)/np.maximum(n,1)
    dt=(t[None,:]-tm[:,None])*m
    denom=np.sum(dt**2,axis=1)
    v=np.sum(dt[:,:,None]*xy,axis=1)/np.maximum(denom[:,None],1e-8)
    center=np.sum(xy*m[:,:,None],axis=1)/np.maximum(n[:,None],1)
    a=center-v*tm[:,None]
    err=np.sqrt(np.sum((xy-a[:,None,:]-v[:,None,:]*t[None,:,None])**2*m[:,:,None],axis=(1,2))/np.maximum(n,1))
    return a,v,n,err

def score_hypotheses(t,z,peaks,hyps,vstar,debug=False,weak=False):
    n=len(t)
    trees=[cKDTree(p[:,:2]) for p in peaks]
    # Fit and extend in batches rather than repeatedly querying an individual track.
    results={}
    for start in range(0,len(hyps),12000):
        h=hyps[start:start+12000]
        a=h[:,:2].copy(); v=h[:,2:4].copy(); i=h[:,6].astype(int); j=h[:,7].astype(int)
        for iteration in range(3):
            P=np.zeros((len(a),n,2),dtype=np.float32)
            S=np.zeros((len(a),n),dtype=np.float32)
            M=np.zeros((len(a),n),dtype=bool)
            for k in range(n):
                active=np.flatnonzero((i-3<=k)&(j+3>=k)&(t[k]>=t[i]-1.2)&(t[k]<=t[j]+1.2)) if iteration<2 else np.arange(len(a))
                if not len(active):continue
                d,idx=trees[k].query(a[active]+v[active]*t[k],distance_upper_bound=((2.1,1.65,1.65) if weak else (1.8,1.45,1.55))[iteration])
                good=np.isfinite(d)
                active=active[good];idx=idx[good]
                P[active,k]=peaks[k][idx,:2]
                S[active,k]=peaks[k][idx,2]
                M[active,k]=True
            if iteration<2:
                a,v,count,rms=batch_fit(t,P,M)
                good=(count>=(4 if iteration==0 else 5))&(rms<.9)&(np.linalg.norm(v-[vstar,0],axis=1)>.65)&(np.linalg.norm(v,axis=1)>.3)
                a=a[good];v=v[good];i=i[good];j=j[good]
                if len(a)==0:break
        if not len(a):continue
        for idx in range(len(a)):
            fs=np.flatnonzero(M[idx])
            if len(fs)<5:continue
            groups=np.split(fs,np.flatnonzero((np.diff(fs)>3)|(np.diff(t[fs])>1.5))+1)
            for f in groups:
                if len(f)<5 or f[-1]<i[idx] or f[0]>j[idx]:continue
                p=P[idx,f].astype(float); s=S[idx,f]
                a1,v1=fitline(t[f],p)
                err=np.linalg.norm(p-a1-v1*t[f,None],axis=1)
                good=err<1.4
                if good.sum()<5:continue
                f=f[good];p=p[good];s=s[good]
                a1,v1=fitline(t[f],p)
                speed=np.linalg.norm(v1)
                sd=np.linalg.norm(v1-[vstar,0])
                if sd<.75 or speed<.4:continue
                rms=float(np.sqrt(np.mean(np.sum((p-a1-v1*t[f,None])**2,axis=1))))
                count=len(f);span=int(f[-1]-f[0]+1);coverage=count/span
                if coverage<.6 or rms>.78:continue
                # Bucket paths by time, position and velocity to remove near-identical fits.
                m=int((f[0]+f[-1])//2)
                pm=a1+v1*t[m]
                key=(m//3,round(pm[0]),round(pm[1]),round(v1[0]*2),round(v1[1]*2),f[0]//3)
                fr=np.arange(f[0],f[-1]+1)
                pred=a1+v1*t[fr,None]
                px=np.rint(pred[:,0]).astype(int);py=np.rint(pred[:,1]).astype(int)
                if (px<0).any() or (py<0).any() or (px>=z.shape[2]).any() or (py>=z.shape[1]).any():continue
                val=z[fr,py,px]
                med=float(np.median(val))
                strength=float(np.sum(np.clip(val,-2,9)-1.8)/np.sqrt(span))
                quality=strength+0.38*count-2.5*rms+1.5*coverage
                if med<(1.25 if weak else 1.9) or quality<3.2:continue
                if key in results and results[key]['score']>=quality:continue
                results[key]=dict(frames=f.tolist(),xy=p.tolist(),score=float(quality),
                    med=med,n=count,rms=rms,coverage=float(coverage),strength=strength,
                    vx=float(v1[0]),vy=float(v1[1]),span=span,a=a1.tolist(),val=val.tolist())
    return list(results.values())

def dedup(results,t):
    # Index tracks by frame and spatial cell to compare only overlapping paths.
    index={}
    kept=[]
    for r in sorted(results,key=lambda k:-k['score']):
        a=np.asarray(r['a']);v=np.array([r['vx'],r['vy']]);fr=np.arange(r['frames'][0],r['frames'][-1]+1)
        pred=a+v*t[fr,None]
        cells=np.floor(pred/3).astype(int)
        matches={}
        for k,(x,y) in zip(fr,cells):
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    for q in index.get((int(k),x+dx,y+dy),()):
                        matches[q]=matches.get(q,0)+1
        same=False
        for qidx,num in matches.items():
            if num<4:continue
            q=kept[qidx]; b=np.array(q['a']);w=np.array([q['vx'],q['vy']])
            f=max(r['frames'][0],q['frames'][0]);l=min(r['frames'][-1],q['frames'][-1])
            if l-f>=3 and np.linalg.norm(a-b+(v-w)*t[f])<1.6 and np.linalg.norm(a-b+(v-w)*t[l])<1.6:
                same=True;break
        if same:continue
        qidx=len(kept);kept.append(r)
        for k,(x,y) in zip(fr,cells):
            index.setdefault((int(k),x,y),[]).append(qidx)
    return kept


# All shape tests use the original grayscale samples, not the clipped image.
YY,XX=np.mgrid[-4:5,-4:5]
RR=(XX**2+YY**2).ravel()
BG=np.column_stack((np.ones(81),XX.ravel(),YY.ravel(),XX.ravel()**2,YY.ravel()**2,(XX*YY).ravel()))
PROJ=np.eye(81)-BG@np.linalg.pinv(BG)
SIGMAS=np.array([.65,.8,1.,1.2,1.45,1.75,2.1])
GS=np.exp(-RR[None,:]/(2*SIGMAS[:,None]**2))@PROJ
GS/=np.linalg.norm(GS,axis=1)[:,None]
DS=[]
for sig in [.5,.7,.9,1.1,1.3,1.6,1.9]:
    s1=sig**2+.85**2;s2=sig**2+2.25**2
    g=np.exp(-RR/(2*s1))/s1-np.exp(-RR/(2*s2))/s2
    g-=g.mean();DS.append(g/np.linalg.norm(g))
DS=np.array(DS)
NATIVE_SIG=np.array([.40,.55,.70,.85,1.0,1.15,1.35,1.6,1.9])

def shape_features(t,cube,res,track,foreground=None):
    f=np.array(track['frames'])
    a=np.array(track['a']);v=np.array([track['vx'],track['vy']])
    xy=a+v*t[f,None]
    # Stack in trajectory coordinates and assess radial PSF symmetry.
    coords=np.broadcast_to(np.stack((YY,XX)),(len(f),2,9,9)).copy().astype(float)
    coords[:,1]+=xy[:,0,None,None];coords[:,0]+=xy[:,1,None,None]
    raw=np.array([ndi.map_coordinates(cube[k],p,order=1,prefilter=False) for k,p in zip(f,coords)],dtype=float)
    patch=np.array([ndi.map_coordinates(res[k],p,order=1,prefilter=False) for k,p in zip(f,coords)],dtype=float)
    data=raw.reshape(-1,81)@PROJ
    med=np.median(data,axis=0)
    cs=GS@med/(np.linalg.norm(med)+1e-6)
    idx=int(np.argmax(cs));g=GS[idx]
    amps=data@g
    corrs=amps/(np.linalg.norm(data,axis=1)+1e-6)
    amp_med=np.median(amps); amp_iqr=np.percentile(amps,75)-np.percentile(amps,25)
    sigamp=amp_med/(np.median(np.linalg.norm(data-amps[:,None]*g,axis=1))/np.sqrt(75)+1e-6)
    rm=np.median(patch,axis=0).ravel();rm-=rm.mean()
    dogcorr=np.max(DS@rm/(np.linalg.norm(rm)+1e-6))
    # Native grid: compare source width without bilinear-interpolation broadening.
    ix=np.rint(xy[:,0]).astype(int);iy=np.rint(xy[:,1]).astype(int)
    native=cube[f[:,None,None],iy[:,None,None]+YY,ix[:,None,None]+XX].reshape(-1,81).astype(float)
    native=native@PROJ
    d2=(XX.ravel()[None,:]+ix[:,None]-xy[:,0,None])**2+(YY.ravel()[None,:]+iy[:,None]-xy[:,1,None])**2
    g0=np.exp(-d2[None,:,:]/(2*NATIVE_SIG[:,None,None]**2))
    g0=g0@PROJ
    norm=np.linalg.norm(g0,axis=2)
    matched=np.sum(g0*native[None,:,:],axis=2)/np.maximum(norm,1e-9)
    # Per-frame normalised correlations, then robust aggregate.
    native_corr=matched/(np.linalg.norm(native,axis=1)[None,:]+1e-6)
    best=int(np.argmax(np.median(native_corr,axis=1)))
    native_amp=matched[best]/np.maximum(norm[best],1e-9)
    native_median=float(np.median(native_amp))
    residual=native-native_amp[:,None]*g0[best]
    noise=np.maximum(.85,1.4826*np.median(np.abs(residual-np.median(residual,axis=1)[:,None]),axis=1))
    native_snr=matched[best]/noise
    native_tstat=float(np.sum(np.clip(native_snr,-2,8))/np.sqrt(len(f)))
    native_positive=float(np.mean(native_snr>0.))
    native_disp=float((np.percentile(native_amp,75)-np.percentile(native_amp,25))/max(native_median,1.))
    # Shape evidence of the whole track; positive compact signal vs surrounding pixels.
    features=dict(corr=float(cs[idx]),sigma=float(SIGMAS[idx]),medcorr=float(np.median(corrs)),amp=float(amp_med),
                amp_disp=float(amp_iqr/(1e-6+max(1,amp_med))),snamp=float(sigamp),dogcorr=float(dogcorr),
                native_sigma=float(NATIVE_SIG[best]),native_corr=float(np.median(native_corr[best])),
                native_amp=native_median,native_disp=native_disp,native_tstat=native_tstat,native_positive=native_positive)
    if foreground is not None:
        fp=np.array([ndi.map_coordinates(foreground[k],p,order=1,prefilter=False) for k,p in zip(f,coords)],dtype=float)
        fd=fp.reshape(-1,81)@PROJ
        fm=np.median(fd,axis=0)
        fc=GS@fm/(np.linalg.norm(fm)+1e-6)
        bi=int(np.argmax(fc));fg=GS[bi]
        fa=fd@fg
        fmc=fa/(np.linalg.norm(fd,axis=1)+1e-6)
        fn=foreground[f[:,None,None],iy[:,None,None]+YY,ix[:,None,None]+XX].reshape(-1,81).astype(float)@PROJ
        ft=np.sum(g0*fn[None,:,:],axis=2)/np.maximum(norm,1e-9)
        fco=ft/(np.linalg.norm(fn,axis=1)[None,:]+1e-6)
        fb=int(np.argmax(np.median(fco,axis=1)))
        famp=ft[fb]/np.maximum(norm[fb],1e-9)
        fr=fn-famp[:,None]*g0[fb]
        fnoise=np.maximum(.85,1.4826*np.median(np.abs(fr-np.median(fr,axis=1)[:,None]),axis=1))
        fsnr=ft[fb]/fnoise
        features.update(fg_corr=float(fc[bi]),fg_sigma=float(SIGMAS[bi]),fg_medcorr=float(np.median(fmc)),
                        fg_native_sigma=float(NATIVE_SIG[fb]),fg_native_corr=float(np.median(fco[fb])),
                        fg_amp=float(np.median(famp)),fg_disp=float((np.percentile(famp,75)-np.percentile(famp,25))/max(np.median(famp),1.)),
                        fg_tstat=float(np.sum(np.clip(fsnr,-2,8))/np.sqrt(len(f))),fg_positive=float(np.mean(fsnr>0)))
    return features

def characterize(t,cube,res,tracks,foreground=None):
    evaluated=[]
    for x in tracks:
        if x['score']<4.8 or x['coverage']<.65 or x['rms']>(1.15 if x.get('direct') else .72 if x['n']>=9 else .48):continue
        if x['n']<7 and x['score']<6.5:continue
        f=np.array(x['frames'])
        pp=np.array(x['a'])+np.array([x['vx'],x['vy']])*t[f,None]
        if (pp<5).any() or (pp[:,0]>cube.shape[2]-6).any() or (pp[:,1]>cube.shape[1]-6).any():continue
        x.update(shape_features(t,cube,res,x,foreground))
        evaluated.append(x)
    return evaluated

def strong_gate(x):
    # A track must be spatially compact across repeated frames, not just have
    # peaks that happen to line up. Longer tracks tolerate lower individual S/N.
    n=x['n']
    if x.get('direct'):
        return n>=10 and x['score']>=7.7 and x['rms']<=1.1 and x['coverage']>=.73 and x['dogcorr']>=.90 and x['corr']>=.75 and .7<=x['native_sigma']<=1.6 and x['sigma']>=.8 and x['native_corr']>=.20 and x['native_disp']<=.9 and x['amp_disp']<=.95 and x['medcorr']>=.27 and x['native_tstat']>=6.5 and x['native_positive']>=.85
    if x['native_sigma']<.7 or x['sigma']<.8 or x['native_sigma']>1.6:return False
    if x['dogcorr']<.85 or x['corr']<.75 or x['native_corr']<.30:return False
    if x['amp_disp']>.85 or x['native_disp']>.90:return False
    if n>=10:
        return x['score']>=8 and x['medcorr']>=.35 and x['rms']<=.68 and x['coverage']>=.68 and (x['dogcorr']>=.9 or (n>=15 and x['corr']>=.8))
    if n>=7:
        return x['score']>=7.0 and x['corr']>=.81 and x['dogcorr']>=.90 and x['medcorr']>=.40 and x['rms']<=.54 and x['coverage']>=.75 and x['native_disp']<=.65
    return x['score']>=8.0 and x['corr']>=.80 and x['dogcorr']>=.91 and x['medcorr']>=.42 and x['rms']<=.36 and x['coverage']>=.80 and x['native_disp']<=.65

def quality_gate(x):
    # The foreground test helps distinguish a moving source from a displaced
    # residual of a bright star. A stationary/star-shaped background should
    # not dominate the putative moving object's flux.
    # Fast, short tracks incur more chance associations; require unusually
    # tight positional and shape evidence for them.
    speed=math.hypot(x['vx'],x['vy'])
    if x['n']<8 and speed>18 and not (x['rms']<=.30 and x['dogcorr']>=.91
            and max(x['corr'],x['fg_corr'])>=.86 and x['coverage']>=.85):
        return False
    if x.get('direct') and x['corr']<.50:return False
    ratio=x['fg_amp']/max(x['native_amp'],1.)
    if ratio<.35 or x['fg_positive']<.8:return False
    if strong_gate(x):return True
    n=x['n']
    common=(x['dogcorr']>=.83 and x['fg_corr']>=.60 and .7<=x['fg_native_sigma']<=1.6
            and x['fg_native_corr']>=.18 and x['fg_positive']>=.90 and x['fg_tstat']>=6 and ratio>=.4)
    if common:
        if x.get('direct'):
            if (n>=12 and x['score']>=7 and x['rms']<=1.05 and x['coverage']>=.75
                and x['fg_disp']<=.65 and x['fg_positive']>=.95 and x['native_disp']<=.9 and x['dogcorr']>=.85):
                return True
        elif (n>=5 and x['score']>=5.2 and x['rms']<=(.42 if n<=6 else .5 if n<=9 else .72)
              and x['coverage']>=.75 and x['fg_disp']<=.52 and x['native_disp']<=.65 and x['fg_native_corr']>=.24):
            return True
    # A weaker but persistent PSF may be recoverable over a longer interval.
    common=(.7<=x['fg_native_sigma']<=1.6 and x['fg_native_corr']>=.18 and x['fg_positive']>=.9
            and x['fg_tstat']>=7.5 and ratio>=.4)
    if not common:return False
    if x.get('direct'):
        return (n>=10 and x['score']>=8 and x['rms']<=1 and x['coverage']>=.8
                and x['dogcorr']>=.88 and x['fg_corr']>=.68 and x['fg_disp']<=1 and x['native_disp']<=1.5)
    return (n>=12 and x['score']>=6 and x['rms']<=.7 and x['coverage']>=.65
            and x['dogcorr']>=.85 and x['fg_corr']>=.73 and x['fg_disp']<=.65 and x['native_disp']<=.8)

def verify_bright_track(t,high,star_max,vstar,track):
    """A bright point should have a consistent centroid in the original
    spatially filtered images, not merely in a difference image.
    """
    if track['native_amp']<25:return True
    fr=np.array(track['frames'])
    v=np.array([track['vx'],track['vy']])
    pred=np.array(track['a'])+v*t[fr,None]
    aligned=pred.copy()
    aligned[:,0]-=vstar*(t[fr]-t[len(t)//2])
    star=sample(star_max,aligned)
    pos=[];power=[]
    for k,(px,py) in zip(fr,pred):
        ix=int(round(px));iy=int(round(py))
        q=high[k,iy-2:iy+3,ix-2:ix+3]
        if q.shape!=(5,5):return False
        yy,xx=np.mgrid[iy-2:iy+3,ix-2:ix+3]
        q2=np.where((xx-px)**2+(yy-py)**2<=2.4**2,q,-1e6)
        row,col=np.unravel_index(np.argmax(q2),q2.shape)
        xx=int(ix-2+col);yy=int(iy-2+row)
        im=high[k];a=im[yy,xx]
        dx=(im[yy,xx-1]-im[yy,xx+1])/(2*min(im[yy,xx-1]+im[yy,xx+1]-2*a,-.01))
        dy=(im[yy-1,xx]-im[yy+1,xx])/(2*min(im[yy-1,xx]+im[yy+1,xx]-2*a,-.01))
        pos.append([xx+np.clip(dx,-.5,.5),yy+np.clip(dy,-.5,.5)])
        power.append(a)
    pos=np.array(pos);power=np.array(power)
    delta=np.linalg.norm(pos-pred,axis=1)
    if np.median(delta)>1.30 or np.mean(delta<1.2)<.5:return False
    good=delta<1.7
    if good.sum()<5:return False
    _,rawv=fitline(t[fr[good]],pos[good])
    if np.linalg.norm(rawv-[vstar,0])<.50:return False
    if np.linalg.norm(rawv-v)>1.6:return False
    if np.mean(star>np.maximum(1.5,.6*power))>.7 and np.median(star/np.maximum(power,.2))>.75:
        return False
    return True

def confidence(x):
    return float(x['score']+4*(x['dogcorr']-.8)+3*(max(x['corr'],x['fg_corr'])-.65)
                 +1.5*min(x['fg_tstat'],20)/20-.55*x['rms']-.4*min(x['fg_disp'],2))

def final_dedup(tracks,t):
    """Consolidate different search passes for the same physical path."""
    out=[]
    for r in sorted(tracks,key=confidence,reverse=True):
        a=np.array(r['a']);v=np.array([r['vx'],r['vy']])
        same=False
        for q in out:
            b=np.array(q['a']);w=np.array([q['vx'],q['vy']])
            f=max(r['frames'][0],q['frames'][0]);l=min(r['frames'][-1],q['frames'][-1])
            if l>=f:
                fs=np.arange(f,l+1)
                distances=np.linalg.norm(a-b+(v-w)*t[fs,None],axis=1)
                near=(distances<2.6).sum()
                if near>=5 and (near>=.50*min(r['span'],q['span']) or near>=.75*len(fs)) and np.linalg.norm(v-w)<3.5:
                    same=True;break
                if near>=4 and np.linalg.norm(v-w)<1.1 and np.median(distances)<2.2:
                    same=True;break
            elif f-l<=5 and t[f]-t[l]<1.5:
                tt=(t[f]+t[l])/2
                if np.linalg.norm(a-b+(v-w)*tt)<2.2 and np.linalg.norm(v-w)<.9:
                    same=True;break
        if not same:out.append(r)
    return out

def main():
    pa=argparse.ArgumentParser()
    pa.add_argument('day'); pa.add_argument('out')
    args=pa.parse_args()
    start=time.time()
    t,c=read_day(args.day)
    z,res,scales,valid,vstar,high,stellar=preprocess(t,c)
    foreground=raw_foreground(t,c,vstar)
    peaks=get_peaks(z)
    h=seeds(t,z,peaks,vstar)
    print(args.day,'drift',vstar,'peaks',sum(map(len,peaks)), 'seeds',len(h),'prep',round(time.time()-start,1),flush=True)
    r=dedup(score_hypotheses(t,z,peaks,h,vstar),t)
    print(args.day,'raw fits',len(r),'elapsed',round(time.time()-start,1),flush=True)
    r=characterize(t,c,res,r,foreground)
    weakpeaks=get_peaks(z,1.8)
    weak=weak_seeds(t,z,weakpeaks,vstar)
    print(args.day,'weak seeds',len(weak),'elapsed',round(time.time()-start,1),flush=True)
    wr=dedup(score_hypotheses(t,z,weakpeaks,weak,vstar),t)
    wr=characterize(t,c,res,wr,foreground)
    for x in r:x['pass']='normal'
    for x in wr:x['pass']='weak'
    r=r+wr
    dense=dense_seeds(t,z,vstar)
    print(args.day,'dense seeds',len(dense),'elapsed',round(time.time()-start,1),flush=True)
    dp=get_peaks(z,1.35)
    dr=dedup(score_hypotheses(t,z,dp,dense,vstar,weak=True),t)
    dr=characterize(t,c,res,dr,foreground)
    for x in dr:x['pass']='dense'
    r+=dr
    ir=dedup(integrated_tracks(t,z,dp,dense,vstar),t)
    print(args.day,'direct fits',len(ir),'elapsed',round(time.time()-start,1),flush=True)
    ir=characterize(t,c,res,ir,foreground)
    for x in ir:x['pass']='integrated'
    r+=ir
    r.sort(key=lambda x:-x['score'])
    candidates=[]
    star_max=ndi.maximum_filter(stellar,5)
    vetted=[x for x in r if quality_gate(x) and verify_bright_track(t,high,star_max,vstar,x)]
    for x in final_dedup(vetted,t):
        # Use subpixel trajectory estimates; direct stacks may include frames
        # in which the source is too faint to yield a separate high-S/N peak.
        f=np.array(x['frames'])
        pred=np.array(x['a'])+np.array([x['vx'],x['vy']])*t[f,None]
        measured=np.array(x['xy'])
        pos=pred if x.get('direct') else .7*pred+.3*measured
        candidates.append(dict(frames=x['frames'],xy=np.round(pos,3).tolist(),score=round(confidence(x),3)))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)),exist_ok=True)
    with open(args.out,'w') as f:json.dump(dict(day=os.path.basename(os.path.normpath(args.day)),candidates=candidates),f,indent=1)
    print(args.day,'candidates',len(candidates),'all',len(r),'runtime',round(time.time()-start,1),flush=True)
if __name__=='__main__':main()
