"""Practice tool: copy a day folder and add N synthetic dots drawn from the published distribution (plants.py).
usage: python inject.py DAYDIR OUTDIR N SEED     -> OUTDIR/frame_*.jpg, times.json, truth.json
Recovered (as scored): one candidate with >= min(5, length-1) positions within 2 px of the dot in the same frames."""
import sys, json, os, numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import plants, pack

def main():
    d,od,n,seed=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4])
    rng=np.random.default_rng(seed); names,t,cube=plants.load_day(d); base=cube.copy(); sig=plants.noise_sigma(cube); dots=[]
    for _ in range(n):
        dot=plants.draw(rng,base,t,sig,[list(x['track'].values()) for x in dots]); dots.append(dot); plants.add(cube,dot)
    os.makedirs(od,exist_ok=True)
    for name,frame in zip(names,cube):
        with open(os.path.join(od,name),'wb') as out: out.write(pack.encode(frame))
    with open(os.path.join(od,'times.json'),'wb') as out: out.write(pack.times_json(names,t))
    json.dump(dict(sigma_grey=sig,dots=dots),open(os.path.join(od,'truth.json'),'w'),indent=1)
    print(od,'dots',n,'sigma',round(sig,2))

if __name__=='__main__': main()
