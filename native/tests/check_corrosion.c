/* Focused host execution of our C runtime; engine callbacks are stubs.
 * Build from the repository root with Zig cc -O2 -fno-builtin. */
#include <stdlib.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include "../ground_runtime.c"
static Config cfg;
static unsigned char world_mem[0x600],fluid_mem[0x1000],records[240*7],sets[7][256],parts[7][144*256],grid_mem[32];
static unsigned char cells[128*96*28];
static int redraws,rebuilds,removes,allocs,frees;
static void* host_alloc(Size a,Size b){allocs++;return calloc(a,b);}
static void host_free(void*p){if(p)frees++;free(p);}
static void remove_particle(void*f,const Desc*d){(void)f;parts[d->type][d->index*144+52]=0;removes++;}
static void clear_cell(void*w,const Cell*q){soil_clear_cell(w,q,&cfg);}
static void redraw(void*w,Cell q){redraws++;soil_redraw(w,q,&cfg);}
static void rebuild(void*w,Cell lo,Cell hi){(void)w;(void)lo;(void)hi;rebuilds++;}
static API api={.remove=remove_particle,.clear=clear_cell,.redraw=redraw,.rebuild=rebuild,.alloc=host_alloc,.release=host_free};
static void nop_drop(void*p){(void)p;}
static void nop_load(void*p,int id){*(void**)p=(void*)(Size)(id+1);}
static void nop_flush(void*p){(void)p;}
static void nop_start(void*p,int mode){(void)p;(void)mode;}
static void nop_vertices(void*b,void*t,int n,const Vec*p,const Vec*uv,const U32*color){(void)b;(void)t;(void)n;(void)p;(void)uv;(void)color;}
static PaintAPI paint={nop_load,nop_drop,nop_vertices,host_alloc,host_free,nop_flush,nop_start};
static void set_ptr(void*p,int off,void*v){*(void**)((U8*)p+off)=v;}
static void make_cell(Land*l,int x,int y,int profile){Cell q={x,y};info(grid_mem,q)[20]=cfg.materials[profile-1];l->tags[y*128+x]=profile;}
int main(void){
 cfg.count=7;cfg.soils=2;cfg.land_offset=512;cfg.materials[0]=3;cfg.materials[1]=1;cfg.reserved=3;cfg.render_shift=5;
 cfg.rules[5][1]=(Rule){2,0,255,0};
 set_ptr(world_mem,WORLD_FLUIDS,fluid_mem);set_ptr(world_mem,WORLD_GRID,grid_mem);set_ptr(fluid_mem,0,records);
 *(int*)grid_mem=128;*(int*)(grid_mem+4)=96;set_ptr(grid_mem,8,cells);
 float space[16]={-20,30,0,0,0,0,.5,-.5};set_ptr(world_mem,0,space);
 for(int t=0;t<7;t++){set_ptr(records+t*240,FLUID_SET,sets[t]);set_ptr(sets[t],0,parts[t]);}
 Land*l=ensure(world_mem,&cfg,&api);assert(l&&l->tags);
 for(int y=10;y<86;y++)for(int x=10;x<118;x++)make_cell(l,x,y,x<96?1:2);
 PaintConfig pc={.land_offset=512,.count=2,.mask=3};
 soil_paint(world_mem,(void*)1,&pc,&paint);
 SoilCache*cache=l->meshes;assert(cache&&cache->cols==4&&cache->rows==3);
 void*before[12][2];for(int j=0;j<12;j++)for(int i=0;i<2;i++)before[j][i]=cache->tiles[j].profiles[i].data;
 /* All tiles retain global UVs. Fully filled partition seams have no border. */
 for(int j=0;j<12;j++)for(int id=0;id<2;id++){
  SoilMesh*m=cache->tiles[j].profiles+id;if(!m->data)continue;int n=m->fill+m->border;Vec*p=m->data,*uv=p+n;
  for(int i=0;i<m->fill;i++){
   float s=(p[i].x+20)/64,t=(30-p[i].y)/48;if(s<0)s=0;if(s>1)s=1;if(t<0)t=0;if(t>1)t=1;
   assert(__builtin_fabsf(s-uv[i].x)<.00001f&&__builtin_fabsf(t-uv[i].y)<.00001f);
  }
  if(j==5&&id==0)assert(m->border==0); /* Interior 32..64 square. */
 }
 /* A stream cuts many unique cells, all in one partition, no immediate rebuild. */
 for(int i=0;i<100;i++){
  Cell q={18+i%10,18+i/10};parts[5][i*144+52]=1;
  assert(soil_contact(world_mem,5,i,&q,&cfg,&api)==1);
  assert(info(grid_mem,q)[20]==0&&l->tags[q.y*128+q.x]==0&&parts[5][i*144+52]==0);
 }
 assert(removes==100&&redraws==100&&rebuilds==0);
 /* Repeated contact with empty space cannot consume particles or rebuild. */
 Cell empty={18,18};parts[5][52]=1;assert(soil_contact(world_mem,5,0,&empty,&cfg,&api)==0);assert(parts[5][52]==1);
 int dirty_tiles=0;for(int j=0;j<12;j++){if(cache->tiles[j].dirty&1)dirty_tiles++;assert(!(cache->tiles[j].dirty&2));}
 assert(dirty_tiles==1);
 soil_paint(world_mem,(void*)1,&pc,&paint);
 int changed=0;for(int j=0;j<12;j++)for(int i=0;i<2;i++)if(before[j][i]!=cache->tiles[j].profiles[i].data){changed++;assert(j==0&&i==0);}
 assert(changed==1);
 /* Cut at a four-partition intersection; all four dependent fields invalidate. */
 Cell seam={32,32};clear_cell(world_mem,&seam);redraw(world_mem,seam);int halo=0;
 for(int j=0;j<12;j++)if(cache->tiles[j].dirty&1)halo++;
 assert(halo==4);soil_paint(world_mem,(void*)1,&pc,&paint);
 /* Last-cell removal must invalidate its previous profile even with no neighbors. */
 for(int y=0;y<96;y++)for(int x=0;x<128;x++)l->tags[y*128+x]=0;
 memset(cells,0,sizeof(cells));make_cell(l,110,80,1);l->dirty=65535;soil_paint(world_mem,(void*)1,&pc,&paint);
 Cell last_cell={110,80};clear_cell(world_mem,&last_cell);redraw(world_mem,last_cell);soil_paint(world_mem,(void*)1,&pc,&paint);
 for(int j=0;j<12;j++)assert(cache->tiles[j].profiles[0].data==0);
 /* Render-only hiding remains local, synchronous and restores real Rock. */
 make_cell(l,32,32,1);make_cell(l,110,80,1);soil_mesh_region(world_mem,3,(Cell){1,1},&cfg);
 assert(info(grid_mem,(Cell){32,32})[20]==0&&info(grid_mem,(Cell){110,80})[20]==3);
 soil_mesh_region(world_mem,0,(Cell){1,1},&cfg);assert(info(grid_mem,(Cell){32,32})[20]==3);
 /* Native collision smoothing must still be able to clear protected Rock. */
 Cell rock={32,32};assert(soil_protect_cell(world_mem,&rock,&cfg)==1);
 soil_rebuild_begin(world_mem,&cfg);assert(!soil_protect_cell(world_mem,&rock,&cfg));info(grid_mem,rock)[20]=0;soil_redraw(world_mem,rock,&cfg);soil_rebuild_end(world_mem,&cfg);
 assert(l->tags[32*128+32]==0&&info(grid_mem,rock)[20]==0&&l->native_rebuild_depth==0);
 soil_release(fluid_mem,&cfg,&api);assert(l->meshes==0&&l->tags==0&&allocs==frees);
 printf("{\"scope\":\"host C execution with engine callbacks mocked, no Android FPS measurement\",\"contact_cells\":100,\"per_contact_collision_rebuilds_before\":100,\"per_contact_collision_rebuilds_after\":0,\"profiles_rebuilt_after_local_edit\":1,\"total_partition_profiles\":24,\"unchanged_partition_profiles\":23,\"seam_halo_tiles\":4,\"global_uvs\":true,\"no_internal_seam_border\":true,\"last_cell_removed\":true,\"scope_guard_preserved\":true,\"owned_allocations_released\":true}\n");
 return 0;
}
