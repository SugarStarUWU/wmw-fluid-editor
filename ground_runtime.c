/* Freestanding PIC code. No globals, imported symbols or C++ ownership.
 * All engine calls use a per-call API table supplied by ARM/A64 bridges.
 * Soil identities live in a calloc'd sidecar owned by each Fluids instance.
 */
typedef unsigned char U8;
typedef unsigned int U32;
typedef __SIZE_TYPE__ Size;
typedef struct { int x,y; } Cell;
typedef struct { float x,y; } Vec;
typedef struct { int type,index,cookie; } Desc;
typedef struct { float seconds; int kind,target; U32 wet_mask; float still_speed; U32 dry_color,reserved1,reserved2; } Dry;
typedef struct { U8 action,soil,fluid,event; } Rule;
typedef struct { U32 count,soils,land_offset,reserved; Dry dry[12]; Rule rules[12][17]; U32 colors[16]; int closest_delta; U8 materials[16]; int enqueue_delta; U32 render_shift; Rule native_rock[12]; } Config;
_Static_assert(__builtin_offsetof(Config,native_rock)==1308,"Append rock rules without moving existing configuration fields");
_Static_assert(sizeof(Config)==1356,"Ground configuration ABI");
typedef struct {
 int (*change)(void*,int,const Desc*);
 void (*remove)(void*,const Desc*);
 Cell (*cell)(void*,const Vec*);
 void (*plop)(void*,int,int,int);
 void (*clear)(void*,const Cell*);
 void (*redraw)(void*,Cell);
 void (*rebuild)(void*,Cell,Cell);
 void *(*alloc)(Size,Size);
 void (*release)(void*);
 void (*decorate)(void*,Cell,int);
} API;
typedef struct { int parent,size; U32 flags; float minimum; } MoistNode;
typedef struct { int base[12],limit[12]; MoistNode nodes[]; } Moist;
typedef struct { void *data; int fill,border; } SoilMesh;
/* Render partitions are independent of texture UVs: a level image still spans
 * the entire world. A small edit never rebuilds a whole profile's geometry. */
#define SOIL_TILE 32
typedef struct { SoilMesh profiles[16]; U32 dirty; } SoilTile;
typedef struct { int cols,rows; SoilTile tiles[]; } SoilCache;
typedef struct { U8 *tags; int width,height; void *grid; Moist *moist; Size capacity; int ready; SoilCache *meshes; int dirty,native_rebuild_depth; } Land;
_Static_assert(sizeof(Land)<=64,"Land must fit its per-Fluids header");
static void cache_release(Land*l,void (*release)(void*)){
 if(!l->meshes)return;SoilCache*s=l->meshes;
 for(int j=0;j<s->cols*s->rows;j++)for(int i=0;i<16;i++)if(s->tiles[j].profiles[i].data)release(s->tiles[j].profiles[i].data);
 release(s);l->meshes=0;
}
static SoilCache *cache_create(Land*l,void *(*alloc)(Size,Size)){
 int cols=(l->width+SOIL_TILE-1)/SOIL_TILE,rows=(l->height+SOIL_TILE-1)/SOIL_TILE;
 SoilCache*s=alloc(1,sizeof(SoilCache)+(Size)cols*rows*sizeof(SoilTile));if(!s)return 0;
 s->cols=cols;s->rows=rows;for(int i=0;i<cols*rows;i++)s->tiles[i].dirty=65535;
 l->meshes=s;l->dirty=0;return s;
}
/* The field samples the cell, its four neighbors, and an ordinary Dirt seam.
 * Three cells of halo invalidate both sides of a partition boundary. Capture
 * the old identity BEFORE clearing a tag so the last cell disappears too. */
static void dirty_cell(Land*l,Cell q){
 if(!l->meshes){l->dirty=65535;return;}
 if(!l->tags)return;U32 mask=0;
 int x0=q.x-3,y0=q.y-3,x1=q.x+3,y1=q.y+3;
 if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=l->width)x1=l->width-1;if(y1>=l->height)y1=l->height-1;
 for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){int id=l->tags[y*l->width+x]&63;if(id>0&&id<=16)mask|=1u<<(id-1);}
 if(!mask)return;SoilCache*s=l->meshes;
 for(int y=y0/SOIL_TILE;y<=y1/SOIL_TILE;y++)for(int x=x0/SOIL_TILE;x<=x1/SOIL_TILE;x++)s->tiles[y*s->cols+x].dirty|=mask;
}
#if __SIZEOF_POINTER__ == 8
#define WORLD_FLUIDS 0x488
#define WORLD_GRID 0x10
#define FLUID_STRIDE 240
#define FLUID_SET 0xe0
#define SET_LAST 0x28
#else
#define WORLD_FLUIDS 0x3c8
#define WORLD_GRID 0xc
#define FLUID_STRIDE 200
#define FLUID_SET 0xc0
#define SET_LAST 0x14
#endif
static void *ptr(void *p,int o){return *(void**)((U8*)p+o);}
static int integer(void *p,int o){return *(int*)((U8*)p+o);}
static void *fluids(void *w){return ptr(w,WORLD_FLUIDS);}
static void *grid(void *w){return ptr(w,WORLD_GRID);}
static Land *land(void *w,const Config*c){return (Land*)((U8*)fluids(w)+c->land_offset);}
static int inside(void*g,Cell q){return g&&q.x>=0&&q.y>=0&&q.x<integer(g,0)&&q.y<integer(g,4);}
static int idx(void*g,Cell q){return q.y*integer(g,0)+q.x;}
static U8 *info(void*g,Cell q){return (U8*)ptr(g,8)+idx(g,q)*28;}
void soil_clear_cell(void*w,const Cell*q,const Config*c){
 void*g=grid(w);if(!inside(g,*q))return;U8*m=info(g,*q);
 if(m[20]<1||m[20]>4)return;
 if(fluids(w)){Land*l=land(w,c);if(l->tags&&l->grid==g){dirty_cell(l,*q);l->tags[idx(g,*q)]=0;}}
 m[20]=0;m[22]=0;m[24]=0;m[25]=0;m[26]=0;
}
int soil_protect_cell(void*w,const Cell*q,const Config*c){
 if(!fluids(w)||!inside(grid(w),*q))return 0;Land*l=land(w,c);void*g=grid(w);
 if(!l->tags||l->grid!=g||l->native_rebuild_depth)return 0;int id=l->tags[idx(g,*q)]&63;
 return id>0&&(U32)id<=c->soils&&c->materials[id-1]==3;
}
/* Native collision smoothing clears cells and rewinds its scan until the
 * geometry converges. Restoring Rock during that scan makes it loop forever.
 * This scoped depth allows structural edits; ordinary cutters stay protected. */
void soil_rebuild_begin(void*w,const Config*c){if(fluids(w))land(w,c)->native_rebuild_depth++;}
void soil_rebuild_end(void*w,const Config*c){if(fluids(w)){Land*l=land(w,c);if(l->native_rebuild_depth>0)l->native_rebuild_depth--;}}
static void ground_event(void*w,U32 event,const Vec*pos,const Config*c){
 if(!event)return;typedef void (*Queue)(void*,int,const Vec*);
 Queue queue=(Queue)((const U8*)c+c->enqueue_delta);queue(fluids(w),(int)event,pos);
}
static U8 *particle(void*f,int type,int i){void*s=ptr((U8*)ptr(f,0)+type*FLUID_STRIDE,FLUID_SET);return (U8*)ptr(s,0)+i*144;}
static int last(void*f,int type){return integer(ptr((U8*)ptr(f,0)+type*FLUID_STRIDE,FLUID_SET),SET_LAST);}
/* The native particle vector is preallocated; use its constructed length, not
 * live count. New spout particles created during World::update then have slots.
 * No native particle padding or C++ owning member is borrowed for this state. */
static MoistNode *node(void*f,int t,U8*p,const Config*c){
 if(t<5||(U32)t>=c->count)return 0;
 Land*l=(Land*)((U8*)f+c->land_offset);if(!l->ready||!l->moist)return 0;
 Moist*m=l->moist;if(m->limit[t]<=0)return 0;
 U8*start=particle(f,t,0);if(p<start)return 0;
 Size delta=(Size)(p-start),i=delta/144;
 if(i>=(Size)m->limit[t]||delta!=i*144)return 0;
 return m->nodes+m->base[t]+i;
}
static int root(Moist*m,int i){
 while(m->nodes[i].parent!=i){m->nodes[i].parent=m->nodes[m->nodes[i].parent].parent;i=m->nodes[i].parent;}
 return i;
}
void soil_pair(void*f,int ta,U8*pa,int tb,U8*pb,const Config*c){
 Land*l=(Land*)((U8*)f+c->land_offset);if(!l->ready)return;
 Moist*m=l->moist;MoistNode*a=node(f,ta,pa,c),*b=node(f,tb,pb,c);
 if(a&&tb>=0&&tb<12&&(c->dry[ta].wet_mask&(1u<<tb))){m->nodes[root(m,(int)(a-m->nodes))].flags|=1;*(float*)(pa+132)=0;}
 if(b&&ta>=0&&ta<12&&(c->dry[tb].wet_mask&(1u<<ta))){m->nodes[root(m,(int)(b-m->nodes))].flags|=1;*(float*)(pb+132)=0;}
 if(ta==tb&&a&&b){
  /* Original MudVsMud: the drier particle moves toward the wetter one by
   * the live Mud description's mixing coefficient (not a pool minimum). */
  float mix=*(const float*)((const U8*)c+(int)c->dry[ta].reserved1);
  float*da=(float*)(pa+132),*db=(float*)(pb+132);
  if(*da>*db)*da+=mix*(*db-*da);else if(*db>*da)*db+=mix*(*da-*db);
  int x=root(m,(int)(a-m->nodes)),y=root(m,(int)(b-m->nodes));if(x==y)return;
  if(m->nodes[x].size<m->nodes[y].size){int swap=x;x=y;y=swap;}
  m->nodes[y].parent=x;m->nodes[x].size+=m->nodes[y].size;m->nodes[x].flags|=m->nodes[y].flags;
 }
}
/* Called exactly where native terrain resolution tests Mud's dry threshold.
 * The engine has selected its collision surface; no guessed cell probe/speed
 * gate is used. Custom outputs are committed after native traversal finishes. */
int soil_support(void*w,int t,U8*p,const Config*c){
 if(t<5||(U32)t>=c->count||c->dry[t].seconds<=0)return 0;
 void*f=fluids(w);MoistNode*n=node(f,t,p,c);
 if(n){Land*l=land(w,c);n->flags|=8;l->moist->nodes[root(l->moist,(int)(n-l->moist->nodes))].flags|=2;}
 return 1;
}
void soil_prepare(void*w,const Config*c,const API*a){
 void*f=fluids(w);if(!f)return;
 Land*l=land(w,c);l->ready=0;int counts[12]={0},total=0;
 for(int t=5;t<(int)c->count;t++)if(c->dry[t].seconds>0){
  U8*record=(U8*)ptr(f,0)+t*FLUID_STRIDE;
#if __SIZEOF_POINTER__ == 8
  *(float*)(record+0xa4)=1.0f/c->dry[t].seconds;
#else
  *(float*)(record+0x88)=1.0f/c->dry[t].seconds;
#endif
  void*s=ptr(record,FLUID_SET);if(!s)continue;
  Size count=((Size)ptr(s,sizeof(void*))-(Size)ptr(s,0))/144;
  if(count>100000)return;
  counts[t]=(int)count;total+=(int)count;
 }
 if(!total)return;
 Size need=sizeof(Moist)+(Size)total*sizeof(MoistNode);
 if(need>l->capacity){
  Moist*next=(Moist*)a->alloc(1,need);if(!next)return;
  if(l->moist)a->release(l->moist);l->moist=next;l->capacity=need;
 }
 Moist*m=l->moist;int base=0;
 for(int t=0;t<12;t++){m->base[t]=base;m->limit[t]=counts[t];base+=counts[t];}
 for(int i=0;i<total;i++){m->nodes[i].parent=i;m->nodes[i].size=1;m->nodes[i].flags=0;m->nodes[i].minimum=1;}
 l->ready=1;
}
static Land *ensure(void*w,const Config*c,const API*a){
 Land*l=land(w,c);void*g=grid(w);if(!g)return 0;
 int width=integer(g,0),height=integer(g,4);
 if(width<=0||height<=0||(Size)width*(Size)height>4194304)return 0;
 if(l->grid!=g||l->width!=width||l->height!=height){
  cache_release(l,a->release);
  if(l->tags)a->release(l->tags);
  l->tags=0;l->grid=g;l->width=width;l->height=height;l->dirty=65535;
 }
 if(!l->tags&&c->soils)l->tags=(U8*)a->alloc((Size)width*(Size)height,1);
 return l;
}
void soil_release(void*f,const Config*c,const API*a){
 Land*l=(Land*)((U8*)f+c->land_offset);if(l->tags)a->release(l->tags);l->tags=0;l->grid=0;
 if(l->moist)a->release(l->moist);l->moist=0;l->capacity=0;l->ready=0;
 cache_release(l,a->release);l->dirty=0;l->native_rebuild_depth=0;
}
/* Called whenever the native cell is marked dirty, including finger digging. */
void soil_redraw(void*w,Cell q,const Config*c){
 if(!fluids(w))return;
 Land*l=land(w,c);void*g=grid(w);
 if(l->tags&&l->grid==g&&inside(g,q)){
  dirty_cell(l,q);
  int tag=l->tags[idx(g,q)],id=tag&63;if(id<1||(U32)id>c->soils||tag&128)return;
  /* Authorized liquid edits clear/change the tag first. Other native cuts
   * keep this profile solid, including paths that write before redraw. */
  if(c->materials[id-1]==3&&!l->native_rebuild_depth)info(g,q)[20]=3;
  else if(info(g,q)[20]!=c->materials[id-1])l->tags[idx(g,q)]=0;
 }
}
void soil_seed(void*w,const Cell*q,U32 rgb,const Config*c,const API*a){
 if(!fluids(w))return;
 if(!inside(grid(w),*q))return;
 int id=0;for(U32 i=0;i<c->soils;i++)if(c->colors[i]==(rgb&0xffffff)){id=i+1;break;}
 if(!id)return;
 Land*l=ensure(w,c,a);
 if(l&&l->tags&&info(grid(w),*q)[20]==c->materials[id-1]){dirty_cell(l,*q);l->tags[idx(grid(w),*q)]=(U8)id;dirty_cell(l,*q);}
}
/* Original Lava's terrain branch (A64 0x402320..0x402338) clears the
 * MaterialInfo bytes and flags a native dirty partition. World::postUpdate
 * then batches collision and polygon generation via createPolygonsForGrid.
 * Rebuilding synchronously per contact duplicates that work and mutates the
 * very collision traversal we are in. Use the same native dirty pipeline. */
static void refresh(void*w,Cell q,const API*a){
 a->redraw(w,q);
}
static void stop(U8*p){
 float*x=(float*)p;float dx=x[0]-x[2],dy=x[1]-x[3];
 if(dx<0)dx=-dx;if(dy<0)dy=-dy;
 if(dx>dy){x[0]=x[2];x[4]=x[6]=0;}else{x[1]=x[3];x[5]=x[7]=0;}
}
static void convert(void*f,Desc*d,int dest,const API*a){
 if(dest==255){a->remove(f,d);return;}
 if(dest&&dest-1!=d->type){
  int n=a->change(f,dest-1,d);
  if(n>=0)*(float*)(particle(f,dest-1,n)+132)=0;
 }
}
int soil_contact(void*w,int type,int index,const Cell*q,const Config*c,const API*a){
 if(type<0||(U32)type>=c->count||!inside(grid(w),*q))return 0;
 void*g=grid(w);U8*m=info(g,*q);if(m[20]<1||m[20]>4)return 0;
 Land*l=land(w,c);int id=0;
 if(l->tags&&l->grid==g)id=l->tags[idx(g,*q)]&63;
 if(id>(int)c->soils||(id&&c->materials[id-1]!=m[20]))id=0;
 /* Only untagged native Rock (palette materials 2/3/4) uses this separate
  * rule. Custom Rock profiles keep their own identities and explicit rules. */
 const Rule*r=!id&&m[20]!=1?&c->native_rock[type]:&c->rules[type][id];
 /* The material contact dispatcher also handles volumetric Dirt contacts
  * which need not visit the native boundary-segment dry gate. Preserve
  * explicit pass/erase/conversion rules; default and blocking Dirt support
  * configured drying even when no user ground reaction exists. */
 if(!r->fluid&&(r->action==0||r->action==1||r->action==3||r->action==4))
  soil_support(w,type,particle(fluids(w),type,index),c);
 if(!r->action&&!r->fluid&&!r->event)return 0;
 void*f=fluids(w);U8*p=particle(f,type,index);if(!p[52])return 1;
 Desc d={type,index,p[52]};Vec pos=*(Vec*)p;
 int changed=r->fluid&&(r->fluid==255||r->fluid!=type+1);
 if(r->action==2){a->clear(w,q);refresh(w,*q,a);}
 else if(r->action==3||r->action>=6){
  int dest=r->action==3?3:r->action==6?1:r->action==7?5:6;
  if(m[20]!=dest||id!=0){changed=1;a->clear(w,q);m[20]=(U8)dest;
   if(dest==5||dest==6)a->decorate(w,*q,dest);refresh(w,*q,a);}
  stop(p);
 }
 else if(r->action==4){
  int dest=c->materials[r->soil-1];
  if(id!=r->soil||m[20]!=dest){changed=1;l=ensure(w,c,a);if(!l||!l->tags)return 0;
   dirty_cell(l,*q);if(m[20]!=dest){a->clear(w,q);m[20]=(U8)dest;}
   l->tags[idx(g,*q)]=r->soil;refresh(w,*q,a);}
  stop(p);
 }else if(r->action!=5)stop(p);
 if(r->action==2)changed=1;
 if(changed)ground_event(w,r->event,&pos,c);
 convert(f,&d,r->fluid,a);
 return 1;
}
/* Called ONLY after the native signed-distance test confirms contact. The
 * selected edge can belong to an AIR cell, so its material byte is not the
 * contacted material. Project onto that same segment and sample its solid
 * side (native outward normal is (-dy,dx)), at 1/4 then 3/4 of one grid cell.
 * Stop at the first non-air material: never react through algae/coal/objects.
 * No radius scan, persistent edge pointer or synchronous collision rebuild. */
int soil_surface_contact(void*w,int type,int index,const void*edge,const Config*c,const API*a){
 if(type<0||(U32)type>=c->count||!fluids(w)||!grid(w)||!edge)return 0;void*g=grid(w);
 int configured=0;const Rule*r=&c->native_rock[type];
 if(r->action||r->fluid||r->event)configured=1;
 for(U32 s=0;!configured&&s<=c->soils;s++){
  r=&c->rules[type][s];if(r->action||r->fluid||r->event)configured=1;
 }
 if(!configured)return 0;
 int width=integer(g,0),height=integer(g,4);
 if(width<=0||height<=0||(Size)width*(Size)height>4194304)return 0;
 Size offset=(Size)edge-(Size)ptr(g,8),n=offset/28;
 if(offset!=n*28||n>=(Size)width*(Size)height)return 0;
 const Vec*line=edge;Vec p=*(Vec*)particle(fluids(w),type,index);
 float dx=line[1].x-line[0].x,dy=line[1].y-line[0].y,len2=dx*dx+dy*dy;
 if(!(len2>0.00000001f))return 0;
 float t=((p.x-line[0].x)*dx+(p.y-line[0].y)*dy)/len2;
 if(t<0)t=0;if(t>1)t=1;
 Vec hit={line[0].x+t*dx,line[0].y+t*dy};
 float*s=ptr(w,0);float sx=s[6],sy=s[7];if(sx<0)sx=-sx;if(sy<0)sy=-sy;
 if(!(sx>0&&sy>0))return 0;
 float nx=dy/sx,ny=dx/sy;if(nx<0)nx=-nx;if(ny<0)ny=-ny;
 float scale=nx>ny?nx:ny;
 for(int i=0;i<2;i++){
  float d=(i?0.75f:0.25f)/scale;
  Vec probe={hit.x+dy*d,hit.y-dx*d};Cell q=a->cell(s,&probe);
  if(!inside(g,q))return 0;
  int mat=info(g,q)[20];if(mat)return soil_contact(w,type,index,&q,c,a);
 }
 return 0;
}
typedef struct { Cell lo,hi; int changed; } DepositBatch;
static void deposit_bounds(DepositBatch*b,int x,int y){
 if(!b->changed){b->lo=b->hi=(Cell){x,y};b->changed=1;return;}
 if(x<b->lo.x)b->lo.x=x;if(y<b->lo.y)b->lo.y=y;
 if(x>b->hi.x)b->hi.x=x;if(y>b->hi.y)b->hi.y=y;
}
static int solidify(void*w,U8*p,int material,int profile,const Config*c,const API*a,DepositBatch*b){
 Vec pos=*(Vec*)p;Cell q=a->cell(ptr(w,0),&pos);void*g=grid(w);
 if(!inside(g,q))return 0;
 /* Native Mud projects an occupied current cell toward its previous
  * position before plopping. Do not stamp inside existing Dirt, overwrite
  * its profile, or remove a particle just because that cell is occupied. */
 if(info(g,q)[20]!=0){
  Vec previous=*(Vec*)(p+8);Cell old=a->cell(ptr(w,0),&previous);
  if(!inside(g,old))return 0;
  typedef Cell (*Closest)(void*,const Cell*,const Cell*,int);
  Closest closest=(Closest)((const U8*)c+c->closest_delta);
  q=closest(w,&q,&old,0);
  if(!inside(g,q)||info(g,q)[20]!=0)return 0;
 }
 Land*l=ensure(w,c,a);if(profile&&(!l||!l->tags))return 0;
 U8 before[49];int k=0;
 for(int y=-3;y<=3;y++)for(int x=-3;x<=3;x++){
  Cell t={q.x+x,q.y+y};before[k++]=!inside(g,t)||info(g,t)[20]!=0;
 }
 a->plop(w,material,q.x,q.y);k=0;int made=0;
 for(int y=-3;y<=3;y++)for(int x=-3;x<=3;x++){
  Cell t={q.x+x,q.y+y};
  if(!before[k]&&inside(g,t)&&info(g,t)[20]==material){
   made++;deposit_bounds(b,t.x,t.y);
   if(l&&l->tags){l->tags[idx(g,t)]=(U8)(profile|((material==1||material==3)?64:0));dirty_cell(l,t);}
   if(material==5||material==6)a->decorate(w,t,material);
  }k++;
 }
 if(!made){
  Cell here=a->cell(ptr(w,0),&pos);
  if(inside(g,here)&&info(g,here)[20]==material&&(!profile||(l&&l->tags&&l->tags[idx(g,here)]==profile)))return 1;
 }
 return made!=0;
}
/* New ground must not leave active dry particles embedded in it for the next
 * pressure/collision solve. Wet or unrelated particles preserve their space.
 * Only this frame's new Dirt has bit 6; existing terrain is never removed. */
static int dry_matches(void*f,int t,U8*p,int profile,const Config*c){
 if(t<5||(U32)t>=c->count||c->dry[t].seconds<=0||*(float*)(p+132)<1)return 0;
 const Dry*d=&c->dry[t];if(!((d->kind==2&&profile==0)||(d->kind==3&&d->target==profile)))return 0;
 MoistNode*n=node(f,t,p,c);Land*l=(Land*)((U8*)f+c->land_offset);
 return n&&!(l->moist->nodes[root(l->moist,(int)(n-l->moist->nodes))].flags&1);
}
static void finish_deposits(void*w,const Config*c,const API*a,DepositBatch*b){
 if(!b->changed)return;void*f=fluids(w),*g=grid(w);Land*l=land(w,c);
 if(l->tags){
  for(int pass=0;pass<2;pass++)for(int t=0;t<(int)c->count;t++){
   int end=last(f,t);if(end<0||end>100000)continue;
   for(int i=0;i<=end;i++){
    U8*p=particle(f,t,i);if(!p[52])continue;Vec pos=*(Vec*)p;Cell q=a->cell(ptr(w,0),&pos);
    if(!inside(g,q)||q.x<b->lo.x||q.x>b->hi.x||q.y<b->lo.y||q.y>b->hi.y)continue;
    int j=idx(g,q),tag=l->tags[j];if(!(tag&64)||(info(g,q)[20]!=1&&info(g,q)[20]!=3))continue;
    int match=dry_matches(f,t,p,tag&63,c);
    if(!pass&&!match){a->clear(w,&q);l->tags[j]=0;a->redraw(w,q);}
    else if(pass&&match){Desc d={t,i,p[52]};ground_event(w,c->dry[t].reserved2,&pos,c);a->remove(f,&d);}
   }
  }
  for(int y=b->lo.y;y<=b->hi.y;y++)for(int x=b->lo.x;x<=b->hi.x;x++)l->tags[y*l->width+x]&=~64u;
 }
 Cell lo={b->lo.x-4,b->lo.y-4},hi={b->hi.x+4,b->hi.y+4};
 if(lo.x<0)lo.x=0;if(lo.y<0)lo.y=0;
 if(hi.x>=integer(g,0))hi.x=integer(g,0)-1;if(hi.y>=integer(g,4))hi.y=integer(g,4)-1;
 a->rebuild(w,lo,hi);
}
void soil_tick(void*w,float dt,const Config*c,const API*a){
 void*f=fluids(w);if(!f||!grid(w)||dt<=0||dt>1)return;
 DepositBatch batch={0};
 /* Pair markers 13/14 are terrain requests, never fluid indices. Commit
  * after the engine finishes traversing neighbors and collision callbacks. */
 for(int t=0;t<(int)c->count;t++){
  int end=last(f,t);if(end<0||end>100000)continue;
  for(int i=0;i<=end;i++){
   U8*p=particle(f,t,i);if(!p[52])continue;
   int action=p[54]&15;if(action!=13&&action!=14)continue;
   Desc desc={t,i,p[52]};p[54]&=240;
   if(solidify(w,p,action==13?5:6,0,c,a,&batch))a->remove(f,&desc);
  }
 }
 /* Native Fluids::_update_dryness advances each particle, including airborne
  * particles. Same-type neighbors mix locally in soil_pair; a new droplet
  * never replaces a whole pool's progress with its own. Only foreign-fluid
  * wetness propagates through the connected component. */
 Land*l=land(w,c);if(!l->ready||!l->moist){finish_deposits(w,c,a,&batch);return;}Moist*m=l->moist;
 /* Apply wetness to every source before committing any destination. */
 for(int t=5;t<(int)c->count;t++)if(c->dry[t].seconds>0){
  int end=last(f,t);if(end<0||end>100000)continue;
  for(int i=0;i<=end;i++){U8*p=particle(f,t,i);if(!p[52])continue;
   MoistNode*n=node(f,t,p,c);if(!n)continue;n=&m->nodes[root(m,(int)(n-m->nodes))];
   float*v=(float*)(p+132);
   if(n->flags&1)*v=0;
  }
 }
 for(int t=5;t<(int)c->count;t++)if(c->dry[t].seconds>0){
  int end=last(f,t);if(end<0||end>100000)continue;
  for(int i=0;i<=end;i++){
   U8*p=particle(f,t,i);if(!p[52]||*(float*)(p+132)<1)continue;
   MoistNode*n=node(f,t,p,c);if(!n)continue;
   /* Leaf bit 8 is this particle's native terrain contact, not support
    * borrowed from a grounded neighbor. The next collision pass reaches the
    * newly formed surface, producing an inward/upward solidification front. */
   if(!(n->flags&8)||(m->nodes[root(m,(int)(n-m->nodes))].flags&1))continue;
   const Dry*d=&c->dry[t];
   Desc desc={t,i,p[52]};
   if(d->kind==1){if(d->target==t){*(float*)(p+132)=0;continue;}Vec pos=*(Vec*)p;convert(f,&desc,d->target+1,a);ground_event(w,d->reserved2,&pos,c);}
   else if(solidify(w,p,d->kind==3?c->materials[d->target-1]:d->kind==4?3:d->kind==5?5:d->kind==6?6:1,d->kind==3?d->target:0,c,a,&batch)){Vec pos=*(Vec*)p;ground_event(w,d->reserved2,&pos,c);a->remove(f,&desc);}
   /* A failed stamp does not make a dry particle wet again. In particular,
    * a neighbor's new soil may already cover it; finish_deposits retires it. */
  }
 }
 finish_deposits(w,c,a,&batch);
}
/* No libc dependency may survive linking into the movable code blob. */
void *memset(void*d,int v,Size n){volatile U8*p=d;for(Size i=0;i<n;i++)p[i]=(U8)v;return d;}
void *memcpy(void*d,const void*s,Size n){U8*p=d;const U8*q=s;for(Size i=0;i<n;i++)p[i]=q[i];return d;}

/* Suppress the original Dirt fill and orange outline only while native render
 * polygons are generated. Restore the exact physical material before returning.
 * Bit 7 of our own sidecar tag tracks only cells hidden by this synchronous call. */
void soil_mesh_begin(void*w,int material,const Config*c){
 if((material!=1&&material!=3)||!c->reserved)return;
 void*f=fluids(w);void*g=grid(w);if(!f||!g)return;
 Land*l=(Land*)((U8*)f+c->land_offset);
 if(!l->tags||l->grid!=g)return;
 int end=l->width*l->height;
 U8*data=(U8*)ptr(g,8);
 for(int i=0;i<end;i++){
  int id=l->tags[i];if(id<1||id>16)continue;
  if((c->reserved&(1u<<(id-1)))&&c->materials[id-1]==material&&data[i*28+20]==material){data[i*28+20]=0;l->tags[i]=(U8)(id|128);}
 }
}
void soil_mesh_end(void*w,const Config*c){
 void*f=fluids(w);void*g=grid(w);if(!f||!g)return;
 Land*l=(Land*)((U8*)f+c->land_offset);if(!l->tags||l->grid!=g)return;
 int end=l->width*l->height;U8*data=(U8*)ptr(g,8);
 for(int i=0;i<end;i++)if(l->tags[i]&128){
  if(!data[i*28+20])data[i*28+20]=c->materials[(l->tags[i]&127)-1];
  l->tags[i]&=127;
 }
}
/* Native polygon generation is partitioned too. Hide/restore only its local
 * material samples, including the native redraw halo. Never scan all terrain
 * twice for every dirty partition. No hidden cell survives this sync wrapper. */
void soil_mesh_region(void*w,int material,Cell block,const Config*c){
 if((material!=0&&material!=1&&material!=3)||!c->reserved||c->render_shift>12)return;
 void*f=fluids(w),*g=grid(w);if(!f||!g)return;Land*l=land(w,c);
 if(!l->tags||l->grid!=g)return;
 int size=1<<c->render_shift;Cell lo={block.x*size-12,block.y*size-12},hi={(block.x+1)*size+12,(block.y+1)*size+12};
 if(lo.x<0)lo.x=0;if(lo.y<0)lo.y=0;if(hi.x>l->width)hi.x=l->width;if(hi.y>l->height)hi.y=l->height;
 for(int y=lo.y;y<hi.y;y++)for(int x=lo.x;x<hi.x;x++){
  int j=y*l->width+x,tag=l->tags[j],id=tag&63;if(id<1||id>16)continue;U8*m=info(g,(Cell){x,y});
  if(!material){if(tag&128){if(!m[20])m[20]=c->materials[id-1];l->tags[j]&=127;}}
  else if(!(tag&128)&&(c->reserved&(1u<<(id-1)))&&c->materials[id-1]==material&&m[20]==material){m[20]=0;l->tags[j]|=128;}
 }
}
/* Optional developer bridge only; normal builds never call or log this. */
void soil_debug_stats(void*w,const Config*c,int*out){
 for(int j=0;j<8;j++)out[j]=0;out[4]=100;
 void*f=fluids(w);if(!f)return;Land*l=land(w,c);if(!l->ready)return;
 for(int t=5;t<(int)c->count;t++)if(c->dry[t].seconds>0){
  int end=last(f,t);if(end<0||end>100000)continue;
  for(int i=0;i<=end;i++){
   U8*p=particle(f,t,i);if(!p[52])continue;out[0]++;
   MoistNode*n=node(f,t,p,c);if(!n){out[7]++;continue;}
   U32 flags=l->moist->nodes[root(l->moist,(int)(n-l->moist->nodes))].flags;
   if(flags&1)out[1]++;if(flags&2)out[2]++;if(flags&4)out[3]++;
   int dry=(int)(*(float*)(p+132)*100);if(dry<out[4])out[4]=dry;if(dry>out[5])out[5]=dry;
   float*x=(float*)p;float dx=x[0]-x[2],dy=x[1]-x[3];int move=(int)((dx*dx+dy*dy)*1000000);if(move>out[6])out[6]=move;
  }
 }

}


/* Persistent render buffers belong to Fluids; temporary density samples use
 * the same alloc/free API and exist only while rebuilding one profile. */
typedef struct { Vec pos,uv; } TexVert;
typedef struct { Vec pos; U32 color; } ColorVert;
typedef struct { U32 land_offset,count,mask,reserved; int tiles[16]; U32 border_colors[16]; } PaintConfig;
typedef struct {
 void (*load)(void*,int);
 void (*drop)(void*);
 void (*vertices)(void*,void*,int,const Vec*,const Vec*,const U32*);
 void *(*alloc)(Size,Size);
 void (*release)(void*);
 void (*flush)(void*);
 void (*start)(void*,int);
} PaintAPI;
/* Contour and image use the same scalar field. Subcell bilinear contouring
 * removes the cell-quad staircase and keeps concave holes aligned with fill.
 * Physics stays native Dirt; only this owned render mesh is rebuilt. */
typedef struct { TexVert*fill;ColorVert*border;int nf,nb; } MeshBuild;
static void face(MeshBuild*b,Vec a,Vec c,Vec d){
 if(b->fill){b->fill[b->nf].pos=a;b->fill[b->nf+1].pos=c;b->fill[b->nf+2].pos=d;}b->nf+=3;
}
static void edgeface(MeshBuild*b,Vec a,Vec c,Vec d,U32 ca,U32 cc,U32 cd){
 if(b->border){b->border[b->nb]=(ColorVert){a,ca};b->border[b->nb+1]=(ColorVert){c,cc};b->border[b->nb+2]=(ColorVert){d,cd};}b->nb+=3;
}
static void contour(MeshBuild*b,Vec a,Vec c,float width){
 float dx=c.x-a.x,dy=c.y-a.y;float len=__builtin_sqrtf(dx*dx+dy*dy);if(len<.000001f)return;
 float nx=-dy/len*width,ny=dx/len*width;
 Vec p={a.x+nx,a.y+ny},q={c.x+nx,c.y+ny},r={c.x-nx,c.y-ny},t={a.x-nx,a.y-ny};
 edgeface(b,p,q,r,0xffffffffu,0xffffffffu,0xffffffffu);edgeface(b,p,r,t,0xffffffffu,0xffffffffu,0xffffffffu);
 /* A narrow alpha fringe covers subpixel stair steps without a glow. */
 float fx=nx*.22f,fy=ny*.22f;
 Vec po={p.x+fx,p.y+fy},qo={q.x+fx,q.y+fy},ro={r.x-fx,r.y-fy},to={t.x-fx,t.y-fy};
 edgeface(b,po,qo,q,0x00ffffffu,0x00ffffffu,0xffffffffu);edgeface(b,po,q,p,0x00ffffffu,0xffffffffu,0xffffffffu);
 edgeface(b,t,r,ro,0xffffffffu,0xffffffffu,0x00ffffffu);edgeface(b,t,ro,to,0xffffffffu,0x00ffffffu,0x00ffffffu);
}
static int soil_value(void*g,Land*l,int x,int y,int id){
 Cell q={x,y};if(!inside(g,q)||(info(g,q)[20]!=1&&info(g,q)[20]!=3))return 0;
 int tag=l->tags[idx(g,q)];if(tag==id)return 1;
 if(tag)return 0;
 /* Extend only beneath adjacent ordinary Dirt. Its later native pass covers
  * this overlap, avoiding two independently shrunken edges and a background gap. */
 Cell n[4]={{x-1,y},{x+1,y},{x,y-1},{x,y+1}};
 for(int i=0;i<4;i++)if(inside(g,n[i])&&info(g,n[i])[20]==info(g,q)[20]&&l->tags[idx(g,n[i])]==id)return 1;
 return 0;
}
static float field(const U8*d,int pitch,int x,int y,int left,int top){
 int ix=x>=0?x/4:(x-3)/4,iy=y>=0?y/4:(y-3)/4,fx=x-ix*4,fy=y-iy*4;
 const U8*p=d+(iy-top)*pitch+ix-left;
 return (float)(p[0]*(4-fx)*(4-fy)+p[1]*fx*(4-fy)+p[pitch+1]*fx*fy+p[pitch]*(4-fx)*fy)*(1.f/256.f);
}
static void patch_triangle(MeshBuild*b,Vec*p,float*v,float width){
 Vec out[6],cut[3];int n=0,k=0;Vec previous=p[2];float pv=v[2]-.5f;int pin=pv>=0;
 for(int j=0;j<3;j++){
  float cv=v[j]-.5f;int cin=cv>=0;
  if(pin!=cin){float f=pv/(pv-cv);Vec q={previous.x+(p[j].x-previous.x)*f,previous.y+(p[j].y-previous.y)*f};out[n++]=q;cut[k++]=q;}
  if(cin)out[n++]=p[j];previous=p[j];pv=cv;pin=cin;
 }
 for(int j=1;j+1<n;j++)face(b,out[0],out[j],out[j+1]);
 if(k==2)contour(b,cut[0],cut[1],width);
}
static void mesh_contour(void*w,Land*l,MeshBuild*b,const U8*d,int pitch,Cell lo,Cell hi){
 void*g=grid(w);float*s=ptr(w,0);float sx=s[6],sy=s[7],ox=s[0]+s[10],oy=s[1]+s[11],width=((sx<0?-sx:sx)<(sy<0?-sy:sy)?(sx<0?-sx:sx):(sy<0?-sy:sy))*.45f;
 for(int y=lo.y*4;y<hi.y*4;y++)for(int x=lo.x*4;x<hi.x*4;){
  float v[4]={field(d,pitch,x,y,lo.x,lo.y),field(d,pitch,x+1,y,lo.x,lo.y),field(d,pitch,x+1,y+1,lo.x,lo.y),field(d,pitch,x,y+1,lo.x,lo.y)};
  if(v[0]<.5f&&v[1]<.5f&&v[2]<.5f&&v[3]<.5f){x++;continue;}
  Vec p[4]={{ox+sx*(float)x*.25f,oy+sy*(float)y*.25f},{ox+sx*(float)(x+1)*.25f,oy+sy*(float)y*.25f},{ox+sx*(float)(x+1)*.25f,oy+sy*(float)(y+1)*.25f},{ox+sx*(float)x*.25f,oy+sy*(float)(y+1)*.25f}};
  if(v[0]>=.5f&&v[1]>=.5f&&v[2]>=.5f&&v[3]>=.5f){
   int end=x+1;while(end<hi.x*4&&field(d,pitch,end+1,y,lo.x,lo.y)>=.5f&&field(d,pitch,end+1,y+1,lo.x,lo.y)>=.5f)end++;
   p[1].x=p[2].x=ox+sx*(float)end*.25f;face(b,p[0],p[1],p[2]);face(b,p[0],p[2],p[3]);x=end;
  }else{
   Vec center={(p[0].x+p[2].x)*.5f,(p[0].y+p[2].y)*.5f};float value=(v[0]+v[1]+v[2]+v[3])*.25f;
   for(int j=0;j<4;j++){int next=(j+1)&3;Vec tri[3]={p[j],p[next],center};float values[3]={v[j],v[next],value};patch_triangle(b,tri,values,width);}x++;
  }
 }
}
typedef struct { TexVert *data; int count; } TileBuild;
static void tile_triangle(TileBuild*,const Vec*,float,float,float,float);
static void image_triangle(TileBuild*,const Vec*,float,float,float,float);
static int mesh_build(void*w,int id,Land*l,SoilMesh*dest,const PaintAPI*a,int tiles,int tx,int ty){
 Cell lo={tx*SOIL_TILE,ty*SOIL_TILE},hi={(tx+1)*SOIL_TILE,(ty+1)*SOIL_TILE};
 if(!tx)lo.x=-1;if(!ty)lo.y=-1;
 if(hi.x>l->width)hi.x=l->width;if(hi.y>l->height)hi.y=l->height;
 int found=0;
 for(int y=lo.y-2;y<=hi.y+2&&!found;y++)if(y>=0&&y<l->height)
  for(int x=lo.x-2;x<=hi.x+2;x++)if(x>=0&&x<l->width&&l->tags[y*l->width+x]==id){found=1;break;}
 if(!found){if(dest->data)a->release(dest->data);dest->data=0;dest->fill=dest->border=0;return 1;}
 int pitch=hi.x-lo.x+2;U8*d=a->alloc((Size)pitch,(Size)(hi.y-lo.y+2));if(!d)return 0;void*g=grid(w);
 for(int y=lo.y;y<=hi.y+1;y++)for(int x=lo.x;x<=hi.x+1;x++)
  d[(y-lo.y)*pitch+x-lo.x]=(U8)(12*soil_value(g,l,x,y,id)+soil_value(g,l,x-1,y,id)+soil_value(g,l,x+1,y,id)+soil_value(g,l,x,y-1,id)+soil_value(g,l,x,y+1,id));
 MeshBuild count={0,0,0,0};mesh_contour(w,l,&count,d,pitch,lo,hi);
 Size nf=(Size)count.nf*16,nb=(Size)count.nb*12;if(nf+nb>67108864){a->release(d);return 0;}
 U8*raw=nf+nb?(U8*)a->alloc(1,nf+nb):0;if(nf+nb&&!raw){a->release(d);return 0;}
 MeshBuild build={(TexVert*)raw,(ColorVert*)(raw?raw+nf:0),0,0};mesh_contour(w,l,&build,d,pitch,lo,hi);a->release(d);
 float*space=ptr(w,0);float ox=space[0],oy=space[1];
 float sx=space[6]*(tiles?tiles:l->width),sy=space[7]*(tiles?tiles:l->height);
 if(!tiles){if(sx<0)ox+=sx;if(sy<0)oy+=sy;}
 if(sx<0)sx=-sx;if(sy<0)sy=-sy;
 TileBuild tc={0,0};
 if(sx>0&&sy>0)for(int i=0;i+2<build.nf;i+=3){Vec tri[3]={build.fill[i].pos,build.fill[i+1].pos,build.fill[i+2].pos};if(tiles)tile_triangle(&tc,tri,ox,oy,sx,sy);else image_triangle(&tc,tri,ox,oy,sx,sy);}
 /* Native SpriteBatch always flushes GL_TRIANGLE_STRIP. Each drawTri adds
  * duplicate first/last vertices, yielding A,A,B,C,C. Encode those separators
  * for EVERY triangle here, not just around the entire submitted array. */
 int fill_count=tc.count/3*5,border_count=build.nb/3*5,total=fill_count+border_count;
 if((Size)total*20>67108864){a->release(raw);return 0;}
 TexVert*clipped=tc.count?a->alloc((Size)tc.count,sizeof(TexVert)):0;
 U8*data=total?a->alloc((Size)total,20):0;
 if((tc.count&&!clipped)||(total&&!data)){if(clipped)a->release(clipped);if(data)a->release(data);a->release(raw);return 0;}
 TileBuild out={clipped,0};
 if(sx>0&&sy>0)for(int i=0;i+2<build.nf;i+=3){Vec tri[3]={build.fill[i].pos,build.fill[i+1].pos,build.fill[i+2].pos};if(tiles)tile_triangle(&out,tri,ox,oy,sx,sy);else image_triangle(&out,tri,ox,oy,sx,sy);}
 Vec*positions=(Vec*)data,*uv=positions+total;U32*colors=(U32*)(uv+total);
 for(int i=0;i<out.count;i+=3)for(int k=0;k<5;k++){
  int src=i+(k<2?0:k==2?1:2),j=i/3*5+k;
  positions[j]=clipped[src].pos;uv[j]=clipped[src].uv;colors[j]=0xffffffffu;
 }
 for(int i=0;i<build.nb;i+=3)for(int k=0;k<5;k++){
  int src=i+(k<2?0:k==2?1:2),j=fill_count+i/3*5+k;
  positions[j]=build.border[src].pos;uv[j]=(Vec){.5f,.5f};colors[j]=build.border[src].color;
 }
 if(clipped)a->release(clipped);if(raw)a->release(raw);
 if(dest->data)a->release(dest->data);dest->data=data;dest->fill=fill_count;dest->border=border_count;return 1;
}
static float coord(Vec p,int axis){return axis?p.y:p.x;}
static int clip(const Vec*src,int n,Vec*dst,int axis,float boundary,int greater){
 int count=0;if(!n)return 0;Vec previous=src[n-1];float pv=coord(previous,axis)-boundary;int pin=greater?pv>=0:pv<=0;
 for(int i=0;i<n;i++){
  Vec current=src[i];float cv=coord(current,axis)-boundary;int cin=greater?cv>=0:cv<=0;
  if(pin!=cin){float f=pv/(pv-cv);Vec q={previous.x+(current.x-previous.x)*f,previous.y+(current.y-previous.y)*f};dst[count++]=q;}
  if(cin)dst[count++]=current;previous=current;pv=cv;pin=cin;
 }
 return count;
}
static int floorint(float v){int i=(int)v;return (float)i>v?i-1:i;}
static int nonzero(const Vec*v){float x=v[1].x-v[0].x,y=v[1].y-v[0].y;float area=x*(v[2].y-v[0].y)-y*(v[2].x-v[0].x);return area>0.000001f||area<-.000001f;}
static float clamp01(float v){return v<0?0:v>1?1:v;}
static void image_triangle(TileBuild*b,const Vec*tri,float ox,float oy,float sx,float sy){
 if(!nonzero(tri))return;Vec p[3]={tri[0],tri[1],tri[2]};
 float area=(p[1].x-p[0].x)*(p[2].y-p[0].y)-(p[1].y-p[0].y)*(p[2].x-p[0].x);
 if(area>0){Vec swap=p[1];p[1]=p[2];p[2]=swap;}
 if(b->data)for(int i=0;i<3;i++)b->data[b->count+i]=(TexVert){p[i],{clamp01((p[i].x-ox)/sx),clamp01(1.f-(p[i].y-oy)/sy)}};
 b->count+=3;
}
static void tile_triangle(TileBuild*b,const Vec*tri,float ox,float oy,float sx,float sy){
 if(!nonzero(tri))return;
 float minx=tri[0].x,maxx=minx,miny=tri[0].y,maxy=miny;
 for(int i=1;i<3;i++){if(tri[i].x<minx)minx=tri[i].x;if(tri[i].x>maxx)maxx=tri[i].x;if(tri[i].y<miny)miny=tri[i].y;if(tri[i].y>maxy)maxy=tri[i].y;}
 int x0=floorint((minx-ox)/sx),x1=floorint((maxx-ox)/sx),y0=floorint((miny-oy)/sy),y1=floorint((maxy-oy)/sy);
 if(x1-x0>4096||y1-y0>4096)return;
 for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
  float bx=ox+(float)x*sx,by=oy+(float)y*sy;Vec first[12],second[12];for(int i=0;i<3;i++)first[i]=tri[i];
  int n=clip(first,3,second,0,bx,1);n=clip(second,n,first,0,bx+sx,0);n=clip(first,n,second,1,by,1);n=clip(second,n,first,1,by+sy,0);
  for(int i=1;i+1<n;i++){
   Vec p[3]={first[0],first[i],first[i+1]},uv[3];if(!nonzero(p))continue;
   /* Use one consistent winding for the batch. Keep the UVs with the swap. */
   float area=(p[1].x-p[0].x)*(p[2].y-p[0].y)-(p[1].y-p[0].y)*(p[2].x-p[0].x);
   if(area>0){Vec swap=p[1];p[1]=p[2];p[2]=swap;}
   for(int j=0;j<3;j++){uv[j].x=(p[j].x-bx)/sx;uv[j].y=1.f-(p[j].y-by)/sy;}
   for(int j=0;j<3;j++)if(b->data)b->data[b->count+j]=(TexVert){p[j],uv[j]};b->count+=3;
  }
 }
}
/* Submit bounded, isolated triangle strips through native drawVerts. No clipping,
 * per-triangle SharedPtr operation, or UV calculation remains in this path. */
static void draw_cached(void*batch,void*tex,SoilMesh*m,int edge,U32 rgb,const PaintAPI*a){
 int total=m->fill+m->border,start=edge?m->fill:0,count=edge?m->border:m->fill;
 Vec*p=m->data,*uv=p+total;U32*colors=(U32*)(uv+total);
 if(edge)for(int i=start;i<total;i++)colors[i]=(colors[i]&0xff000000u)|(rgb&0xffffffu);
 for(int i=0;i<count;){int n=count-i;if(n>12285)n=12285;a->vertices(batch,tex,n,p+start+i,uv+start+i,colors+start+i);i+=n;}
}
void soil_paint(void*w,void*batch,const PaintConfig*c,const PaintAPI*a){
 void*f=fluids(w),*g=grid(w);if(!f||!g||!batch||!c->mask)return;
 Land*l=(Land*)((U8*)f+c->land_offset);if(!l->tags||l->grid!=g)return;
 if(!l->meshes&&!cache_create(l,a->alloc))return;
 SoilCache*s=l->meshes;int nt=s->cols*s->rows;
 if(l->dirty){for(int j=0;j<nt;j++)s->tiles[j].dirty|=l->dirty;l->dirty=0;}
 for(int ty=0;ty<s->rows;ty++)for(int tx=0;tx<s->cols;tx++){
  int j=ty*s->cols+tx;if(!(s->tiles[j].dirty&c->mask))continue;
  SoilTile*t=s->tiles+j;
  for(int i=0;i<(int)c->count;i++)if((c->mask&t->dirty)&(1u<<i))
   if(mesh_build(w,i+1,l,t->profiles+i,a,c->tiles[i],tx,ty))t->dirty&=~(1u<<i);
 }
 void*edge[2]={0,0};a->load(edge,16);
 if(edge[0])for(int i=0;i<(int)c->count;i++)if(c->mask&(1u<<i))for(int j=0;j<nt;j++){
  SoilMesh*m=s->tiles[j].profiles+i;if(m->data)draw_cached(batch,edge,m,1,c->border_colors[i],a);
 }
 a->drop(edge);a->flush(batch);a->start(batch,3);
 for(int i=0;i<(int)c->count;i++){
  if(!(c->mask&(1u<<i)))continue;
  void*tex[2]={0,0};a->load(tex,i);if(tex[0])for(int j=0;j<nt;j++){
   SoilMesh*m=s->tiles[j].profiles+i;if(m->data)draw_cached(batch,tex,m,0,0,a);
  }a->drop(tex);
 }
}
