using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using static System.Math;
using System.Globalization;
// Grid coordinates are in units of 50 um. Layers 0/1/2/3 are F/In2/In3/B. In1 and In4 are GND.
public class Routing {
 const int W=1081,H=761,N=W*H,L=4,S=N*L;
 int[] blocked=new int[S],holes=new int[N],mask=new int[N],dist=new int[S],parent=new int[S],target=new int[S],seen=new int[S],routed=new int[S];
 byte[] turn=new byte[S],proximity=new byte[S];
 List<string> nets=new(){"-"};Dictionary<string,int> id=new();Dictionary<int,List<string>> terms=new();Dictionary<string,int> pads=new();
 List<string> output=new();List<int> ground=new();int gnd,stamp=0,mode=0,hh=0,fail=0;
 int[] delta={1,W+1,W,W-1,-1,-W-1,-W,-W+1};
 int num(string n){if(id.TryGetValue(n,out int val))return val;int k=nets.Count;nets.Add(n);id[n]=k;terms[k]=new();return k;}
 static double parse(string s)=>double.Parse(s,CultureInfo.InvariantCulture);
 static int px(int i)=>i%W;
 static int py(int i)=>i%N/W;
 static int cell(double x,double y)=>(int)Round(x*20)+(int)Round(y*20)*W;
 static int d(int a,int b){int x=Abs(px(a)-px(b)),y=Abs(py(a)-py(b));return Max(x,y)*10+Min(x,y)*4;}
 static void tag(int[] tab,int i,int n){int old=tab[i];tab[i]=old==0||old==n?n:-1;}
 // round vias and swept copper, rectangular bounds for pads (conservative)
 void mark(int n,int l,double x,double y,double w,double h,int type,double x2=0,double y2=0) {
  double rad=type==0?0:w*.5;
  double xlo=x-w/2,xhi=x+w/2,ylo=y-h/2,yhi=y+h/2;
  if(type==2){xlo=Min(x,x2);xhi=Max(x,x2);ylo=Min(y,y2);yhi=Max(y,y2);}
  double vx=x2-x,vy=y2-y,mag=Max(1e-12,vx*vx+vy*vy);
  int a=Max(0,(int)Floor((xlo-rad-1)*20)),b=Min(W-1,(int)Ceiling((xhi+rad+1)*20));
  int c=Max(0,(int)Floor((ylo-rad-1)*20)),e=Min(H-1,(int)Ceiling((yhi+rad+1)*20));
  for(int j=c;j<=e;j++)for(int i=a;i<=b;i++){
   double X=i*.05,Y=j*.05,dx=X-x,dy=Y-y;
   if(type==0){dx=Max(0,Abs(dx)-w/2);dy=Max(0,Abs(dy)-h/2);}
   if(type==2){double t=Clamp((dx*vx+dy*vy)/mag,0,1);dx-=vx*t;dy-=vy*t;}
   double ds=Sqrt(dx*dx+dy*dy)-rad;
   int p=i+j*W;
   if(ds<.449999)tag(holes,p,n);
   if(type==0&&ds<.36 || type==1&&ds<.44999)mask[p]=-1;
   if(ds>.48)continue;
   for(int q=type==1?0:l;q<=(type==1?3:l);q++){
    int u=p+q*N;
    if(ds<.224999)tag(blocked,u,n);
    if(ds<.305)proximity[u]=2;else if(ds<.405&&proximity[u]==0)proximity[u]=1;
   }
  }
 }
 void draw(int n,int p,int q){
  if(p==q)return;
  int l=p/N;
  if(q/N!=l)throw new Exception("layer change");
  double x=px(p)*.05,y=py(p)*.05,a=px(q)*.05,b=py(q)*.05;
  mark(n,l,x,y,.15,.15,2,a,b);
  output.Add($"T {nets[n]} {l} 0.15 {x:F3} {y:F3} {a:F3} {b:F3}");
 }
 void via(int n,int p){
  int i=p%N;
  double x=px(i)*.05,y=py(i)*.05;
  mark(n,0,x,y,.6,.6,1);
  output.Add($"V {nets[n]} {x:F3} {y:F3}");
  if(n==gnd)ground.Add(i);hh++;
 }
 bool canvia(int p,int n){
  int pos=p%N,x=px(pos),y=py(pos);
  if(mask[pos]!=0 || holes[pos]!=0&&holes[pos]!=n||x<15||x>973||y<15||y>745)return false;
  if(x>59&&x<186&&y>20&&y<740)return false;
  return true;
 }
 PriorityQueue<int,int> pq=new(4000);
 List<int> search(int n,int start,List<int> destinations,bool groundOnly,int attempt=0){
  int t=++stamp;int x0=W,y0=H,x1=0,y1=0,tl=0;
  if(!groundOnly)foreach(int e in destinations){
   target[e]=t;x0=Min(x0,px(e));x1=Max(x1,px(e));y0=Min(y0,py(e));y1=Max(y1,py(e));tl|=1<<(e/N);
  }
  int vc=attempt==0?790:470;
  if(nets[n].Contains("CLK")||nets[n].Contains("VCAP")||nets[n]=="SCK"||nets[n]=="BIASINV")vc=1450;
  int heur(int pos){
   if(groundOnly)return 0;
   int x=px(pos),y=py(pos);int dx=Max(0,Max(x0-x,x-x1)),dy=Max(0,Max(y0-y,y-y1));
   return (Max(dx,dy)*10+Min(dx,dy)*4)*11/10+(((tl>>(pos/N))&1)==0?vc:0);
  }
  pq.Clear();
  void push(int p,int from,int cost,int direction){
   if(seen[p]==t&&dist[p]<=cost||seen[p]==-t)return;
   seen[p]=t;dist[p]=cost;parent[p]=from;turn[p]=(byte)direction;
   pq.Enqueue(p,cost+heur(p));
  }
  push(start,-1,0,9);
  int best=-1,viaScore=int.MaxValue,loops=0;
  while(pq.TryDequeue(out int p,out int estimate)){
   if(seen[p]==-t)continue;
   seen[p]=-t;
   int cost=dist[p],x=px(p),y=py(p),layer=p/N;
   if(++loops>(groundOnly?60000:600000))break;
   if(groundOnly){
    if(estimate>=viaScore)break;
    if(routed[p]==gnd){best=p;viaScore=cost;break;}
    if(canvia(p,n)&&cost+225<viaScore){best=p;viaScore=cost+225;}
   }else if(target[p]==t){best=p;break;}
   if(!groundOnly&&canvia(p,n)&&turn[p]!=8){
    for(int q=0;q<4;q++)if(q!=layer){
     int u=p%N+q*N; if(blocked[u]!=0&&blocked[u]!=n)continue;
     int extra=q==3?0:q==1?60:85;
     push(u,p,cost+vc+extra,8);
    }
   }
   for(int i=0;i<8;i++){
    int z=p+delta[i],xx=px(z),yy=py(z);
    if(xx<10||xx>978||yy<10||yy>750||seen[z]==-t)continue;
    int block=blocked[z];if(block!=0&&block!=n)continue;
    if(xx<177&&n!=id["BIAS_PAD"]&&n!=id["A1_BIASOUT"]&&n!=gnd)continue;
    int step=i%2==0?10:14,pen=0;
    if(turn[p]<8&&i!=turn[p]){
     int a=Abs(i-turn[p]);a=Min(a,8-a);
     if(a>1&&attempt==0)continue;
     pen=(a==1?34:230);
    }
    if(layer==1||layer==2)pen+=2;
    if(block!=n)pen+=proximity[z];
    if(layer>0&&x>525&&x<664&&y>514&&y<620)pen+=6;
    push(z,p,cost+step+pen,i);
   }
  }
  if(best<0)return null;
  List<int> path=new();for(int i=best;i!=-1;i=parent[i])path.Add(i);
  if(groundOnly&&routed[best]!=gnd)via(gnd,best);
  int last=best,prev=best,dir=-1;
  foreach(int i in path){
   routed[i]=n;
   if(i==best)continue;
   if(i/N!=prev/N){draw(n,last,prev);via(n,i);last=i;dir=-1;}
   else if(i-prev!=dir){draw(n,last,prev);last=prev;dir=i-prev;}
   prev=i;
  }
  draw(n,last,prev);return path;
 }
 void addOne(int n,string pin,List<int> ends){
  int start=pads[pin];
  var pp=search(n,start,ends,false)??search(n,start,ends,false,1);
  if(pp==null){Console.WriteLine("OPEN "+nets[n]+" "+pin+" to "+ends.Count);fail++;return;}
  ends.AddRange(pp);
  for(int i=1;i<pp.Count;i++)if(pp[i]/N!=pp[i-1]/N)for(int j=0;j<4;j++)ends.Add(pp[i]%N+N*j);
 }
 void connect(int n){
  var todo=terms[n].ToList();if(todo.Count<2)return;
  string name=nets[n];
  if(name.StartsWith("NC_")||name is "SW_BST" or "BAT_BST" or "FB_BST" or "VBAT"||name.Length>=5&&(name.Substring(2,2)=="_J"||name.Substring(2,3)=="_IN"))return;
  if(name=="BOOST")todo.RemoveAll(i=>i!="C505.1"&&i is "D1.1" or "R501.1" or "C504.1");
  if(name=="BAT_SAFE")todo.Remove("FB1.1");
  if(name=="AVDD"||name=="DVDD"){plane(n,todo);return;}
  string start=todo[0];
  if(name=="BOOST")start="C505.1";
  if(name=="A1_BIASOUT")start="U1.63";
  if(name=="BIASINV")start="U1.61";
  if(name=="BAT_SAFE")start="Q1.2";
  if(name=="VIN_A")start="U6.1";
  if(name=="CLK1")start="R185.2";
  if(name=="CLK2")start="R182.2";
  List<int> ends=new(){pads[start]};todo.Remove(start);
  while(todo.Count>0){
   string q=todo.MinBy(a=>ends.Min(i=>d(i,pads[a])));
   addOne(n,q,ends);todo.Remove(q);
  }
 }
 void plane(int n,List<string> todo){
  List<int> ends=new();string name=nets[n];
  while(todo.Count>0){
   string pin=todo[0];todo.RemoveAt(0);int p=pads[pin];var tree=new List<int>{p};
   // Use short top-side local routes for bypass groups.
   var local=todo.Where(q=>d(pads[q],p)<700).OrderBy(q=>d(pads[q],p)).ToList();
   foreach(string q in local)if(d(pads[q],p)<540||q.StartsWith("C")&&tree.Min(v=>d(v,pads[q]))<525){
    var pp=search(n,pads[q],tree,false);
    if(pp!=null){tree.AddRange(pp);todo.Remove(q);}
   }
   if(ends.Count>0){
    int nearest=tree.MinBy(a=>ends.Min(i=>d(i,a)));
    var pp=search(n,nearest,ends,false)??search(n,nearest,ends,false,1);
    if(pp==null){Console.WriteLine("OPEN plane "+name+" "+pin);fail++;}else ends.AddRange(pp);
   }
   ends.AddRange(tree);
  }
 }
 void groundAll(){
  foreach(string key in terms[gnd]){
   if(key=="C145.2")continue;
   if(key.StartsWith("D10")&&key!="D105.2"||key.StartsWith("D20"))continue;
   if((key.StartsWith("C1")||key.StartsWith("C2"))&&px(pads[key])==180)continue;
   if(search(gnd,pads[key],null,true)==null&&search(gnd,pads[key],null,true,1)==null){Console.WriteLine("GND open "+key);fail++;}
  }
 }
 public void Run(string path,int version){
  mode=version;gnd=num("GND");
  foreach(string row in File.ReadLines(Path.Combine(path,"critical.txt"))){
   string[] a=row.Split(' ');if(a[0]=="P"){
    int k=num(a[2]);double x=parse(a[3]),y=parse(a[4]);
    mark(k,0,x,y,parse(a[5]),parse(a[6]),0);
    pads[a[1]]=cell(x,y);terms[k].Add(a[1]);continue;
   }
   int n=num(a[1]);
   if(a[0]=="T")mark(n,int.Parse(a[2]),parse(a[4]),parse(a[5]),parse(a[3]),0,2,parse(a[6]),parse(a[7]));
   else {mark(n,0,parse(a[2]),parse(a[3]),.6,.6,1);routed[cell(parse(a[2]),parse(a[3]))]=n;}
   output.Add(row);
  }
  foreach(string key in new[]{"R609.1","R610.1","R613.1","R614.1","R615.1"})pads[key]=pads[key]/W*W+595+N*3;
  pads["R609.1"]-=N*2;pads["R614.1"]-=N;
  pads["U2.38"]=cell(24.2,29.75)+N;
  pads["R181.2"]=cell(31.85,6.20)+2*N;
  pads["R604.2"]=cell(34.8,15.85)+N;
  HashSet<int> done=new(){gnd};
  void take(string name){int n=id[name];if(done.Add(n))connect(n);}
  foreach(var n in new[]{"BIASINV","A1_BIASOUT","BIAS_PAD","VIN_A","SET_A","OSC","A1_VCAP1","A2_VCAP1","A1_VREFP","A2_VREFP","A1_VCAP4","A2_VCAP4","A1_VCAP3","A2_VCAP3","A1_VCAP2","A2_VCAP2"})take(n);
  groundAll();
  foreach(var n in new[]{"A1_CLKSEL","A2_CLKSEL","A2_GPIO4","A2_GPIO3","A2_GPIO2","A2_GPIO1","A1_GPIO1","A1_GPIO2","A1_GPIO3","A1_GPIO4"})take(n);
  foreach(var n in new[]{"DRDY1_M","DRDY2_M","AVDD","DVDD","DRDY2","DRDY1","MISO"})take(n);

  foreach(var n in new[]{"AVDD","DVDD","CLK1","CLK2","CS1_M","SCK_M","SCK","MISO","MOSI","MOSI_M","DRDY1","DRDY2","CS1","CS2","BOOST","BAT_SAFE","PWDN_N","RESET_N","START","IMU_INT","SCL","SDA","VBAT_ADC","AVDD_MON"})take(n);
  foreach(var n in terms.Keys.OrderBy(i=>terms[i].Count>1?d(pads[terms[i][0]],pads[terms[i][1]]):99999))if(done.Add(n))connect(n);
  Console.WriteLine("tracks "+output.Count+" vias "+hh+" fail "+fail);
  File.WriteAllLines(Path.Combine(path,"routed.txt"),output);
 }
 public static void Main(string[] args){CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;new Routing().Run(args[0],args.Length>1?int.Parse(args[1]):0);}
}

