import { normalizeJoints, type JointMap } from "../pose-camera/rig";

export type Point = [number,number,number];
export function lift(points:Point[], threshold=0.35) {
  const joints:JointMap = {};
  const uncertain:string[]=[];
  for(const [side,arm,leg] of [["R",2,8],["L",5,11]] as const) {
    for(const [index,parent,child,sign] of [[arm,"shoulder","elbow",-1],[leg,"hip","knee",1]] as const) {
      const [a,b,c]=points.slice(index,index+3);
      if(!a || !b || Math.min(a[2],b[2])<threshold || Math.hypot(b[0]-a[0],b[1]-a[1])<1e-6) {
        uncertain.push(parent+side,child+side); continue;
      }
      const angle=Math.atan2(b[0]-a[0],b[1]-a[1]);
      joints[parent+side]={x:0,y:0,z:angle*180/Math.PI};
      if(!c || c[2]<threshold || Math.hypot(c[0]-b[0],c[1]-b[1])<1e-6) {
        uncertain.push(child+side); continue;
      }
      const delta=Math.atan2(c[0]-b[0],c[1]-b[1])-angle;
      joints[child+side]={x:sign*Math.acos(Math.cos(delta))*180/Math.PI,y:0,z:0};
    }
  }
  return {joints:normalizeJoints(joints),uncertain,usable:Object.keys(joints).length>0};
}
