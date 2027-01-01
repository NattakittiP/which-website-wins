"""Second count of Results/by_prompt_category.csv with plain Python, from the packed records. Shares no code with 55_by_prompt_category.py.
Run from the project folder: python -X utf8 Code/56_category_recount.py"""
import csv,gzip,json,collections
res={(r['sample'],r['name']):r for r in csv.DictReader(open('Results/by_prompt_category.csv',encoding='utf8')) if r['group']!='model'}
ok=n=0
for s,f,lab in(('main','sample.csv','main'),('holdout','holdout_sample.csv','new websites')):
    N={};low={};q={};ax={}
    for l in gzip.open(f'Results/raw/full_{s}_records.jsonl.gz','rt',encoding='utf8'):
        r=json.loads(l)
        if r.get('err') or any('rows' not in r[k][e] for k in('load','scroll','rgb') for e in('axe','ibm','hcs')) or r['census']['text']==0: continue
        t=r['site'];N[t]=[len({(x[0],x[2]) for x in r['load'][e]['rows'] if x[1]=='F'}) for e in('axe','ibm','hcs')]
        b={i['uid'] for i in r['items'] if i.get('ratio') is not None and i['ratio']<i['thr'] and not i.get('disabled')}
        low[t]=len(b);q[t]=len(b&{x[2] for x in r['qw'].get('rows',[]) if x[0]=='QW-ACT-R37' and x[1]=='F'});ax[t]=len(b&{x[2] for x in r['scroll']['axe']['rows'] if x[0]=='color-contrast' and x[1]=='F'})
    C=collections.defaultdict(lambda:[0]*6)
    for d in csv.DictReader(open('Results/'+f,encoding='utf8')):
        a,b=d['id']+'_a',d['id']+'_b'
        if a not in N or b not in N: continue
        D=[(N[b][i]>N[a][i])-(N[b][i]<N[a][i]) for i in range(3)]
        for c in('all',d['category']):
            for i,v in enumerate((1,D[0]*D[1]==-1,D[0]*D[2]==-1,low[a]+low[b],q[a]+q[b],ax[a]+ax[b])): C[c][i]+=v
    for c,v in C.items():
        r=res[lab,c]
        for m,t in((v[0],r['battles']),(v[1],r['reversed_ibm']),(v[2],r['reversed_hcs']),(v[3],r['low_contrast']),(v[4]/v[3],r['found_QualWeb']),(v[5]/v[3],r['found_axe-core'])): n+=1;g=abs(m-float(t))<1e-9;ok+=g;g or print('DIFF',lab,c,m,t)
print(ok,'of',n,'values match')
