"""blender -b --python blender/collisions_crowd.py   The men on the beach at the farewell: does
anyone pass through his neighbour, and do their soles meet the ground (taken as level here)?"""
import sys, re, os,itertools; B=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,B)
import bpy,numpy as np; from mathutils.bvhtree import BVHTree; from actors import Actor
bpy.ops.wm.read_factory_settings(use_empty=True)
src=open(B+'/shot_farewell.py').read(); i=src.index('men = [Actor'); j=src.index('\n\n',i); shore=lambda x:-4+2.5*np.sin(x*.07+1); lie=lambda x,y:0*x
exec(src[i:j]); names=re.findall(r'"(\w+)"',src[i:j]); worst={}; low=[]
for t in np.arange(0,12.01,.5):
    T=[]
    for m in men:
        m.set(t); V=[];F=[]; n=0
        for o,_ in m.parts:
            q=np.empty(len(o.data.vertices)*3,'f'); o.data.vertices.foreach_get('co',q); q=q.reshape(-1,3); V.append(q); F+=[tuple(n+k for k in p.vertices) for p in o.data.polygons]; n+=len(q)
        V=np.concatenate(V); low.append(V[:,2].min()); T.append((V,BVHTree.FromPolygons(V.tolist(),F)))
    for a,b in itertools.combinations(range(len(men)),2):
        (Va,Ta),(Vb,Tb)=T[a],T[b]
        if (Va.min(0)>Vb.max(0)).any() or (Vb.min(0)>Va.max(0)).any(): continue
        h=Ta.overlap(Tb)
        if h: worst.setdefault((a,names[a],b,names[b]),[]).append((round(float(t),1),len(h)))
print('PAIRS TOUCHING',len(worst)); [print(k,v[:8]) for k,v in worst.items()]; print('LOWEST SOLE',min(low),max(low))
