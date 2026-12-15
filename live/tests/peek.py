import json,glob,sys,os
for f in sorted(glob.glob((sys.argv[1] if len(sys.argv)>1 else '/tmp/gl-data')+'/w*/state.json'),key=os.path.getmtime):
  d=json.load(open(f));print('==',f.split('/')[-2],'week',d['world']['week'],'busy',d['busy'],'spend $%.4f'%d['spend']['usd'],'calls',d['spend']['calls'])
  for g in d['goals'].values():
    print(' GOAL',g.get('title'),'|',g['stage'],g['status'],'series',[round(p['value'],3) for p in g.get('series',[])])
    if g.get('spec'): m=g['spec']['metric'];print('   metric:',m['name'],m['unit'],m['baseline'],'->',m['target'],'|',m['sql'][:160])
    for p in g['projects']: print('   P',p['name'],'|',p['status'],'|',(p.get('update') or '')[:140])
  for a in d['approvals'].values(): print(' APPROVAL',a['desc'],a['state'],a['risk'])
  for m in sorted(d['msgs'].values(),key=lambda m:m['ts']):
    if m['uid']=='u_checker': print(' CHECKER',m['text'][:300])
