# distinct HLS streams of the two committed plans, player avplayer, same specs, 3 runs each
import json, sys
root=sys.argv[1]; out=[]
for kind in ('ordinary','changes'):
    seen={}
    for j in json.load(open(f'{root}/data/runs/brk1-{kind}.plan.json')):
        if j['proto']=='hls': seen.setdefault(j['spec'], j['id'].split('-hls-')[0])
    for rep in (1,2,3):
        for sp,name in seen.items():
            mech=sp.split('mech=')[1]; out.append({'kind':kind,'id':f'{name}-hls-{mech}-avplayer-r{rep}','player':'avplayer','proto':'hls','spec':sp,'secs':100,'predicted_lost':None})
json.dump(out,open(sys.argv[2],'w'),indent=0); print(len(out))
