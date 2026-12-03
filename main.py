import gc, json, os
from functools import lru_cache
from urllib.request import Request, urlopen

gc.disable()
sq,pst,loc = {},{},{}
dirs = (4,5,-4,-5)
for r in range(8):
  for c in range(4):
    f = 2*c+r%2
    b = 1 << (4*r+(r+1)//2+c)
    sq[b] = chr(97+f)+str(1+r)
    loc[b] = f+r*1j
    center = min(f,7-f)+min(r,7-r)
    pst[0,b] = 158+3*center
    for s in (1,-1):
      y,x = (r,f) if s>0 else (7-r,7-f)
      pst[s,b] = 100+(0,0,2,4,7,12,20,0)[y]+center+8*(y==0 and x in (2,6))
board = sum(sq)
crown = {1:15<<32,-1:15}
tt, killer = {}, {}
used = 0

@lru_cache(32768)
def worth(bits,s):
  if not bits: return 0
  b = bits & -bits
  return pst[s,b]+worth(bits^b,s)

def shift(x,d):
  return x<<d if d>0 else x>>-d

@lru_cache(16384)
def moves(u,v,k,s,quiet=True):
  free = board^(u|v)
  up,dn = (u,u&k) if s>0 else (u&k,u)
  a,b,c,e = (up<<4&v)<<4,(up<<5&v)<<5,(dn>>4&v)>>4,(dn>>5&v)>>5
  capture = (a|b|c|e)&free
  if not capture:
    a,b,c,e = up<<4,up<<5,dn>>4,dn>>5
    if not quiet and (a|b|c|e)&free:
      p = value(u,v,k,s,free)-value(v,u,k,-s,free)
      return p+int(6*p/(u|v).bit_count())
  out = []
  def jump(path,t):
    x,y = path[0],path[-1]
    n = len(out)
    for d in dirs if x&k else (4*s,5*s):
      z = shift(y,d)
      w = shift(z,d)
      if z&(v^t) and w&(free|x):
        jump(path+(w,),t|z)
    if len(out)==n: out.append((path,t))
  for d,land in zip(dirs,(a,b,c,e)):
    land &= free
    while land:
      y = land & -land
      land ^= y
      x = shift(y,-d)
      if capture: jump((shift(x,-d),y),x)
      else: out.append(((x,y),0))
  del jump
  return out

def value(u,v,k,s,free):
  a,b = (u,u&k) if s>0 else (u&k,u)
  room = ((a<<4|a<<5|b>>4|b>>5)&free).bit_count()
  if v in sq:
    room -= int(sum(abs(loc[b]-loc[v]) for b in sq if b&u&k))
  return worth(u&~k,s)+worth(u&k,0)+3*room

def search(pos,depth,lo,hi,top=0):
  global nodes
  if nodes==limit: raise StopIteration
  nodes += 1
  u,v,k,s,h,left = pos
  if h==40: return 0
  dep,val,flag,best = tt.get(pos,(-1,0,0,0))
  if dep>=depth and (not flag or flag>0 and val>=hi or flag<0 and val<=lo):
    return val
  if dep<0 and depth>4: depth -= 1
  ms = moves(u,v,k,s,depth>0 or not left)
  if type(ms)==int: return ms*min(40,52-h)//40
  if not ms: return -9000-left
  if not left: return 0
  if len(ms)>1:
    ms = sorted(ms,key=lambda m,kill=killer.get(left):(m==best,m[1].bit_count()+(m[1]&k).bit_count(),
      m==kill,bool(m[0][-1]&crown[s])),reverse=True)
  best,low = ms[0],lo
  for i,m in enumerate(ms):
    path,t = m
    a,b = path[0],path[-1]
    kings = k&~(a|t) | (b if a&k else b&crown[s])
    args = v^t,u^a|b,kings,-s,0 if t else h+1,left-1
    d = depth-(not t and len(ms)>1)
    if i and d>=2 and -search(args,d-(i>=3 and not t),-lo-1,-lo)<=lo: continue
    val = -search(args,d,-hi,-lo)
    if val>lo:
      lo,best = val,m
      if top: tt[pos] = depth,lo,1,m
    if lo>=hi:
      if not t: killer[left] = m
      break
  tt[pos] = depth,lo,(lo>=hi)-(lo<=low),best
  return lo

def choose(g):
  global nodes,limit,used
  legal = g['legal_moves']
  if len(legal)==1: return legal[0]
  p,side,h = g['position'].split()
  b,w,k = (sum(x for x,c in zip(sq,p) if c in pcs) for pcs in ('bB','wW','BW'))
  u,v,s = (b,w,1) if side=='b' else (w,b,-1)
  root = u,v,k,s,int(h),g['max_plies']-g['plies']
  names = {m:''.join(map(sq.get,m[0])) for m in moves(u,v,k,s)}
  if set(names.values())!=set(legal): return legal[0]
  if len(tt)>65000: tt.clear()
  nodes,limit = 0,max(2400,min(29000,(680000*g['game']-used)//max(10,46-g['plies']//3)))
  for d in range(1,25):
    try: val = search(root,d,-10000,10000,1)
    except StopIteration: break
    if abs(val)>=9000: break
  used += nodes
  return names.get(tt.get(root,(0,))[-1],legal[0])

if __name__=='__main__':
  url = os.environ['MAKEFUN_ENV_URL']
  def post(path,**body):
    with urlopen(Request(url+path,json.dumps(body).encode(),{'Content-Type':'application/json'})) as r: return json.load(r)
  while (g:=post('/game'))['status']!='done':
    while g['status']=='your_move':
      g = post('/move',game=g['game'],move=choose(g))
