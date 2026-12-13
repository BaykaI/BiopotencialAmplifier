from critical import *
dest=Path(sys.argv[1]);dest.mkdir(exist_ok=True,parents=True)
with (dest/'critical.txt').open('w',encoding='utf8')as f:
 for r,(n,x,y,w,h)in P.items():print('P',r,n,x,y,w,h,file=f)
 for i,(x,y) in enumerate([(13.86,19.71),(47.57,1.6),(47.43,28.70)]):print('P','FID'+str(i),'NC_FID'+str(i),x,y,1.93,1.93,file=f)
 for n,x,y in via:print('V',n,x,y,file=f)
 for n,l,w,x,y,u,v in track:print('T',n,l,w,x,y,u,v,file=f)

