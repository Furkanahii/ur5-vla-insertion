"""Validation action L1 of predictors that never see the hole, in the same normalized units as the training log.

constant: one median action. per_step_median: the median action of each time step. Both are fitted on the 200
training episodes and scored on every 8-action chunk of the 25 validation episodes. Runs on VALAR (raw expert runs).
"""
import json,glob,os,numpy as np
B='/scratch/hpc-mkaraman/vla-hpc/'
D=B+'haptic-dec21/v2-pipeline/builds/2317182/'
ep=json.load(open(D+'source_episodes.json')); st=json.load(open(D+'train_statistics.json'))
src=B+'week5-work/week5/rigid-insertion/'
rep=json.load(open(src+'v2-night-production/final-summary.json'))['cases']
print(rep[0].keys())
runs={}
for c in rep:
    for k in ('scenario_id','id','case_id','case'):
        if k in c: runs[c[k]]=src+c['run']; break
def load(e):
    f=runs[e['scenario_id']]+'/transitions.jsonl'
    r=[json.loads(l) for l in open(f)]
    return np.array([x['action'] for x in r]),np.array([x['observation']['proprio'] for x in r])
A={s:[load(e) for e in ep if e['split']==s] for s in('train','validation')}
print({k:len(v) for k,v in A.items()},A['train'][0][0].shape)
q1,q9=np.array(st['action']['q01']),np.array(st['action']['q99'])
def norm(a):
    n=np.clip(2*(a-q1)/(q9-q1+1e-8)-1,-1,1); return n
T=np.stack([norm(a) for a,_ in A['train']]); V=np.stack([norm(a) for a,_ in A['validation']])
T[...,6]=V[...,6]=0
idx=np.array([[s+k for k in range(8)] for s in range(143)])
def score(pred,sel=slice(None)):  # pred broadcastable to V
    e=np.abs(np.broadcast_to(pred,V.shape)-V)[:,idx]; e=e[:,sel]
    return round(float(e.mean()),4),e.mean((0,1,2)).round(3).tolist()
const=np.median(T,(0,1)); per=np.median(T,0)
for n,p in(('constant',const),('per_step_median_no_hole_info',per)):
    print(n,'all',score(p),'| align starts',score(p,slice(0,30)))
x=np.stack([a for a,_ in A['train']]); P=np.stack([p for _,p in A['train']])
print('expert xy path mm: |sum| over first 30',np.median(np.linalg.norm(x[:,:30,:2].sum(1),axis=1)*1000).round(2),'steps 30-150',np.median(np.linalg.norm(x[:,30:,:2].sum(1),axis=1)*1000).round(2))
print('expert per-step |xy| mm by step',(np.linalg.norm(x[...,:2],axis=-1).mean(0)*1000)[[0,5,10,15,20,25,29,35,50]].round(3))
