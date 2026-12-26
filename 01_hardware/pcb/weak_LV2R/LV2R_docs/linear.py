# AC small-signal solver from the reopened JLCEDA netlist. Ideal op amps, ideal floating AC sources.
from pathlib import Path
import json, csv, numpy as np
d=Path(__file__).resolve().parent
c={v['props']['Designator']:v for v in json.loads((d/'schNet.json').read_text())['components'].values()}
def pin(k,i):return c[k]['pinInfoMap'][str(i)]['net']
def rc(k):
 p=c[k]['props']['Value']
 return 1e3*float(p.replace('k','.')) if k.startswith('R') else (1e-6 if p=='1u' else 1e-9*float(p.replace('n','.')))
# Treat the bias, supply and external I/O domains explicitly
amps=[(k,*[pin(k,i)for i in ids])for k in ['U1','U2','U3']for ids in [(1,3,2),(7,5,6)]]+[('U4',pin('U4',1),pin('U4',3),pin('U4',4))]
sources=[(pin('J5p',1+2*i),pin('J5p',2+2*i)) for i in range(4)]
ground=['GND','3V3','5V','VIN']
devices=[k for k in c if k[0] in 'RC' and k not in ['C6','C7','R3','R4','R5','R6']]
nets=sorted({pin(k,i)for k in devices for i in (1,2)}-set(ground))
pick=[pin('U0',i)for i in [12,11,10,9,14,13]]
assert pick==['ADC_V1','ADC_I1','ADC_V2','ADC_I2','ADC_VH','ADC_IH']
rows=[]
for hz in [0,45,50,55,100,150,200,250,300,350,400,450,500,600,32000,63500]:
 n=len(nets)+len(amps)+len(sources);A=np.zeros((n,n),complex);B=np.zeros((n,4),complex)
 def add(x,y,v):
  if x not in ground and y not in ground:A[nets.index(x) if isinstance(x,str)else x,nets.index(y)if isinstance(y,str)else y]+=v
 for k in devices:
  p,q=pin(k,1),pin(k,2);g=1/rc(k)if k[0]=='R' else 2j*np.pi*hz*rc(k)
  add(p,p,g);add(q,q,g);add(q,p,-g);add(p,q,-g)
 for i,(k,o,p,q)in enumerate(amps,len(nets)):
  add(o,i,1);add(i,p,1);add(i,q,-1)
 for i,(p,q) in enumerate(sources):
  j=len(nets)+len(amps)+i
  add(p,j,1);add(q,j,-1);add(j,p,1);add(j,q,-1);B[j,i]=1
 X=np.linalg.solve(A,B)
 for k,p in enumerate(pick):
  i=k if k<4 else k-2
  x=X[nets.index(p)];v=x[i]
  model=(2 if k<4 else 22)/((1+2j*np.pi*hz*44e-6)*(1+2j*np.pi*hz*33e-6))
  er=abs(v-model);off=max(abs(np.delete(x,i)))
  assert er<1e-9 and off<1e-9
  rows.append([hz,sources[i][0][:-1],p,abs(v),np.angle(v,deg=True),er,off])
with (d/'Ideal_AC.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow('Hz Input ADC VperV Phase_deg AbsModelDiff IdealOtherInputVperV'.split());w.writerows(rows)
print('AC rows',len(rows),'max model delta',max(r[-2] for r in rows),'max ideal coupling',max(r[-1]for r in rows))
