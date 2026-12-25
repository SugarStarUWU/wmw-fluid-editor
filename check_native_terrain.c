/* Host execution of owned code. Engine callbacks are mocked, not gameplay. */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include "../ground_runtime.c"
static Config cfg;
static U8 world[0x600],fluid[0x1000],records[240*7],sets[7][256],parts[7][144*4];
static U8 gridmem[32],cells[32*32*28],tags[32*32];
static float space[16];
static int cleared,redrawn,rebuilt,removed,converted,events,decorated;
static void putptr(void*p,int n,void*v){*(void**)((U8*)p+n)=v;}
static Cell getcell(void*g,const Vec*p){float*s=g;return (Cell){(int)((p->x-s[0])/s[6]),(int)((p->y-s[1])/s[7])};}
static void clear(void*w,const Cell*q){cleared++;soil_clear_cell(w,q,&cfg);}
static void redraw(void*w,Cell q){(void)w;(void)q;redrawn++;}
static void rebuild(void*w,Cell a,Cell b){(void)w;(void)a;(void)b;rebuilt++;}
static void remove_p(void*f,const Desc*d){(void)f;removed++;parts[d->type][52]=0;}
static int change(void*f,int t,const Desc*d){(void)f;converted=t;parts[d->type][52]=0;parts[t][52]=1;return 0;}
static void decorate(void*w,Cell q,int t){(void)w;(void)q;decorated=t;}
static void event(void*f,int id,const Vec*p){(void)f;(void)p;events=id;}
static API api={change,remove_p,getcell,0,clear,redraw,rebuild,calloc,free,decorate};
static void reset(int mat,int profile){
 memset(cells,0,sizeof(cells));memset(tags,0,sizeof(tags));memset(cfg.rules,0,sizeof(cfg.rules));memset(cfg.native_rock,0,sizeof(cfg.native_rock));
 memset(parts,0,sizeof(parts));parts[5][52]=1;*(Vec*)parts[5]=(Vec){15.5f,22.1f};*((Vec*)parts[5]+1)=(Vec){15.5f,22.1f};
 info(gridmem,(Cell){15,10})[20]=mat;tags[10*32+15]=profile;
 Vec*edge=(Vec*)info(gridmem,(Cell){15,9});edge[0]=(Vec){10,22};edge[1]=(Vec){20,22};
 cleared=redrawn=rebuilt=removed=converted=events=decorated=0;
}
static int surface(void){return soil_surface_contact(world,5,0,info(gridmem,(Cell){15,9}),&cfg,&api);}
int main(void){
 cfg.count=7;cfg.soils=2;cfg.land_offset=512;cfg.materials[0]=3;cfg.materials[1]=1;
 cfg.enqueue_delta=(int)((U8*)(void*)event-(U8*)&cfg);
 putptr(world,WORLD_FLUIDS,fluid);putptr(world,WORLD_GRID,gridmem);putptr(world,0,space);putptr(fluid,0,records);
 *(int*)gridmem=32;*(int*)(gridmem+4)=32;putptr(gridmem,8,cells);
 space[1]=32;space[6]=1;space[7]=-1;
 Land*l=land(world,&cfg);l->tags=tags;l->width=l->height=32;l->grid=gridmem;
 for(int t=0;t<7;t++){putptr(records+t*240,FLUID_SET,sets[t]);putptr(sets[t],0,parts[t]);}
 Cell q={15,10};
 for(int mat=1;mat<=4;mat++){
  reset(mat,0);assert(!surface()&&parts[5][52]&&cleared==0);
  Rule*r=mat==1?&cfg.rules[5][0]:&cfg.native_rock[5];*r=(Rule){2,0,255,7};
  assert(surface()==1&&info(gridmem,q)[20]==0&&removed==1&&events==7);
  assert(cleared==1&&redrawn==1&&rebuilt==0);
 }
 /* Rock rule never falls through to Dirt, custom Rock, algae or coal. */
 for(int mat=1;mat<=6;mat++){
  reset(mat,mat==3?1:0);cfg.native_rock[5]=(Rule){2,0,255,0};
  int expected=mat==2||mat==4;assert(surface()==expected);assert(cleared==expected);
 }
 reset(3,1);cfg.rules[5][1]=(Rule){2,0,255,0};assert(surface()==1&&tags[335]==0);
 reset(1,2);cfg.rules[5][0]=(Rule){2,0,255,0};assert(!surface()&&tags[335]==2);
 reset(1,2);cfg.rules[5][2]=(Rule){2,0,255,0};assert(surface()==1);
 /* Material and particle results are independent, including sound. */
 reset(3,0);cfg.native_rock[5]=(Rule){6,0,2,8};assert(surface());assert(info(gridmem,q)[20]==1&&converted==1&&events==8);
 reset(1,0);cfg.rules[5][0]=(Rule){7,0,0,0};assert(surface()&&info(gridmem,q)[20]==5&&decorated==5);
 reset(3,0);cfg.native_rock[5]=(Rule){5,0,0,0};assert(surface()&&info(gridmem,q)[20]==3&&parts[5][52]);
 /* AIR edge ownership: its cell stays empty; only the segment's solid side
    is edited. Degenerate edges and a missing solid side cannot erase nearby. */
 reset(3,0);cfg.native_rock[5]=(Rule){2,0,255,0};Vec*e=(Vec*)info(gridmem,(Cell){15,9});e[1]=e[0];assert(!surface());
 reset(3,0);cfg.native_rock[5]=(Rule){2,0,255,0};info(gridmem,q)[20]=0;info(gridmem,(Cell){16,10})[20]=3;assert(!surface()&&!cleared);
 puts("{\"scope\":\"host C with mocked engine callbacks\",\"native_dirt\":true,\"rock_materials\":[2,3,4],\"custom_rules_isolated\":true,\"air_owned_segment\":true,\"conversion_sound\":true,\"no_per_contact_rebuild\":true}");
 return 0;
}
