// Read-only offline comparison. Source occupancy comes from two Scout recordings.
// ROS1 NavFn uses start=target, goal=robot in NavfnROS::makePlan.
#include <explore/frontier_search.h>
#include <navfn/navfn.h>
#include <cmath>
#include <iostream>
#include <fstream>
#include <set>
using namespace std;
int main(int argc,char**argv){
 if(argc!=2) return 2;
 string base=argv[1]; ifstream meta(base+".in"), raster(base+".raw",ios::binary);
 int nx,ny,sx,sy,count; double r,ox,oz;
 if(!(meta>>nx>>ny>>r>>sx>>sy>>count>>ox>>oz)||nx<=0||ny<=0||nx>512||ny>512) return 3;
 costmap_2d::Costmap2D cm(nx,ny,r,ox,oz,255);
 if(!raster.read(reinterpret_cast<char*>(cm.getCharMap()),nx*ny))return 4;
 if(cm.getCost(sx,sy)!=0) {cout<<"invalid_seed\n";return 5;}
 int start[2]={sx,sy};
 navfn::NavFn solver(nx,ny);
 auto getpath=[&](int x,int y,bool save,const std::string &key){
   if(x<0||y<0||x>=nx||y>=ny||cm.getCost(x,y)!=0) return -1;
   solver.setNavArr(nx,ny);
   solver.setCostmap(cm.getCharMap(),true,false);
   int goal[2]={x,y};
   solver.setStart(goal);solver.setGoal(start);
   if (!solver.calcNavFnDijkstra(true))return 0;
   int n=solver.calcPath(nx*4);
   if(n&&save){
       ofstream path(base+"-"+key+".path");for(int i=n-1;i>=0;--i) path<<solver.getPathX()[i]<<' '<<solver.getPathY()[i]<<"\n";
   }
   return n;
 };
 for(int i=1;i<=count;++i){
    int gx,gy; if(!(meta>>gx>>gy)) return 6;
    std::cout<<"scout "<<i<<' '<<gx<<' '<<gy<<' '<<int(cm.getCost(gx,gy))<<' '<<getpath(gx,gy,true,"scout"+to_string(i))<<"\n";
 }
 geometry_msgs::Point p;
 cm.mapToWorld(sx,sy,p.x,p.y);
 frontier_exploration::FrontierSearch search(&cm,0.001,1.0,0.5);
 auto fs=search.searchFrom(p);
 std::cout<<"frontier_count "<<fs.size()<<"\n";
 int group=0;
 for(const auto &f:fs) {
    ++group;
    unsigned int x,y; if(!cm.worldToMap(f.centroid.x,f.centroid.y,x,y)) return 7;
    int c=getpath(x,y,true,"centroid"+to_string(group));
    // A diagnostic custom candidate set, separate from explore_lite: enumerate
    // free 4-neighbors of this real cluster, including its initial cell.
    auto pts=f.points;pts.push_back(f.initial);
    set<pair<int,int>> neighbors;
    for(const auto &pt:pts) {
       unsigned int px,py; if(!cm.worldToMap(pt.x,pt.y,px,py)) return 8;
       for(auto step:vector<pair<int,int>>{{1,0},{-1,0},{0,1},{0,-1}}) {
          int a=int(px)+step.first,b=int(py)+step.second;
          if(a>=0&&b>=0&&a<nx&&b<ny&&cm.getCost(a,b)==0)neighbors.emplace(a,b);
       }
    }
    int feasible=0,maxpath=0,gx=-1,gy=-1;
    double min_to_center=1e12;
    for(auto pair:neighbors) {
        int a=pair.first,b=pair.second;int n=getpath(a,b,false,"");
        if(n<=0) continue;
        ++feasible;
        maxpath=std::max(maxpath,n);
        double delta=hypot(ox+(a+0.5)*r-f.centroid.x,oz+(b+0.5)*r-f.centroid.y);
        if(delta<min_to_center){min_to_center=delta;gx=a;gy=b;}
    }
    int best=getpath(gx,gy,true,"adjacent"+to_string(group));
    cout<<"upstream "<<group<<' '<<f.size<<' '<<x<<' '<<y<<' '<<int(cm.getCost(x,y))<<' '<<c<<' '<<neighbors.size()<<' '<<feasible<<' '<<gx<<' '<<gy<<' '<<best<<' '<<maxpath<<"\n";
 }
}
