"""CPU check of the fixed RGB camera against every manifest case.

For each scenario the hole rim, the peg-tip start and the expert waypoints are
projected with a pinhole model built from the contract (pose, look-at, focal
length; Isaac Lab's default 20.955 mm horizontal aperture). The report states
whether everything stays inside the frame and how many pixels one millimetre
of hole motion spans at 640x480 and after the loader's 224x224 resize.

    python camera_check.py manifest_v2.json [--focal 30 60 90] [--output camera_check.json]
"""
import argparse
import json
from math import atan2, cos, degrees, dist, hypot, pi, sin, sqrt
from pathlib import Path

from dataset_manifest import load_manifest, make_contract
from overlay_vectors import project
from task_math import TaskSpec, hole_top_position

HORIZONTAL_APERTURE_MM=20.955
MODEL_RESOLUTION=(224,224)
# Recorded by Isaac Sim for the week-4 camera (job 2114159, focal 30 mm).
RECORDED_V1_QUATERNION_ROS=[0.17842885851860046,-0.3190985918045044,-0.8123944401741028,0.45426270365715027]
RECORDED_V1_FX=916.2490844726562


def normalize(v):
    n=sqrt(sum(x*x for x in v))
    return [x/n for x in v]


def cross(a,b):
    return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]


def look_at_quaternion_ros(eye,target,up=(0,0,1)):
    """Camera-to-world wxyz quaternion, ROS optical axes: +Z forward, +X right, +Y down."""
    forward=normalize([t-e for t,e in zip(target,eye)])
    right=normalize(cross(forward,up))
    down=cross(forward,right)
    m=[[right[i],down[i],forward[i]] for i in range(3)]
    trace=m[0][0]+m[1][1]+m[2][2]
    if trace>0:
        s=2*sqrt(trace+1)
        q=[s/4,(m[2][1]-m[1][2])/s,(m[0][2]-m[2][0])/s,(m[1][0]-m[0][1])/s]
    else:
        i=max(range(3),key=lambda k:m[k][k])
        j,k=(i+1)%3,(i+2)%3
        s=2*sqrt(1+m[i][i]-m[j][j]-m[k][k])
        q=[0.0]*4
        q[0]=(m[k][j]-m[j][k])/s
        q[1+i]=s/4
        q[1+j]=(m[j][i]+m[i][j])/s
        q[1+k]=(m[k][i]+m[i][k])/s
    return q if q[0]>=0 else [-x for x in q]


def intrinsics(contract):
    width,height=contract['camera_resolution']
    fx=width*contract['camera_focal_length_mm']/HORIZONTAL_APERTURE_MM
    return [[fx,0,width/2],[0,fx,height/2],[0,0,1]]


def camera_model(contract):
    return (contract['camera_position_world_m'],
            look_at_quaternion_ros(contract['camera_position_world_m'],contract['camera_look_at_world_m']),
            intrinsics(contract))


def case_points(parameters,spec=TaskSpec()):
    hole=hole_top_position((parameters['offset_x_mm']/1000,parameters['offset_y_mm']/1000),spec)
    nominal=hole_top_position((0,0),spec)
    rim=[[hole[0]+spec.hole_radius_m*cos(a),hole[1]+spec.hole_radius_m*sin(a),hole[2]]
         for a in [2*pi*i/32 for i in range(32)]]
    start=[nominal[0],nominal[1],nominal[2]+spec.approach_gap_m]
    above=[hole[0],hole[1],hole[2]+spec.approach_gap_m]
    return hole,rim,[start,above]


def pixel_per_mm(point,camera,quat,K):
    base=project(point,camera,quat,K)
    out=[]
    for axis in (0,1):
        moved=list(point);moved[axis]+=.001
        p=project(moved,camera,quat,K)
        out.append(hypot(p[0]-base[0],p[1]-base[1]))
    return min(out)


def evaluate(manifest,focal_length_mm=None):
    contract=manifest['contract'] if focal_length_mm is None else make_contract(focal_length_mm)
    camera,quat,K=camera_model(contract)
    width,height=contract['camera_resolution']
    scale_x,scale_y=MODEL_RESOLUTION[0]/width,MODEL_RESOLUTION[1]/height
    worst_margin=float('inf');worst_case=None;resolutions=[];centres=[]
    for case in manifest['cases']:
        hole,rim,waypoints=case_points(case['parameters'])
        pixels=[project(p,camera,quat,K) for p in rim+waypoints]
        if any(p is None for p in pixels):
            raise ValueError(f'{case["id"]} projects behind the camera')
        margin=min(min(x,width-x,y,height-y) for x,y in pixels)
        if margin<worst_margin: worst_margin,worst_case=margin,case['id']
        resolutions.append(pixel_per_mm(hole,camera,quat,K))
        centres.append(project(hole,camera,quat,K))
    clearance_mm=TaskSpec().metadata()['radial_clearance_m']*1000
    ppm=min(resolutions)
    xs=[c[0] for c in centres];ys=[c[1] for c in centres]
    return {'camera_focal_length_mm':contract['camera_focal_length_mm'],'fx_px':K[0][0],
            'horizontal_fov_deg':degrees(2*atan2(width/2,K[0][0])),
            'all_points_in_frame':worst_margin>0,'worst_margin_px':worst_margin,'worst_margin_case':worst_case,
            'hole_centre_span_px_640':[max(xs)-min(xs),max(ys)-min(ys)],
            'min_px_per_mm_640':ppm,
            'min_px_per_mm_224':ppm*min(scale_x,scale_y),
            'radial_clearance_mm':clearance_mm,
            'clearance_px_224':clearance_mm*ppm*min(scale_x,scale_y)}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--focal',type=float,nargs='*',help='Also evaluate these focal lengths (mm).')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args(argv)
    manifest,sha=load_manifest(args.manifest)
    contract=manifest['contract']
    _,quat,K=camera_model(make_contract(30.0))
    sign=1 if sum(a*b for a,b in zip(quat,RECORDED_V1_QUATERNION_ROS))>=0 else -1
    model_check={'quaternion_error':max(abs(a-sign*b) for a,b in zip(quat,RECORDED_V1_QUATERNION_ROS)),
                 'fx_error_px':abs(K[0][0]-RECORDED_V1_FX)}
    if model_check['quaternion_error']>1e-5 or model_check['fx_error_px']>.01:
        raise RuntimeError(f'Pinhole model does not reproduce the recorded Isaac camera: {model_check}')
    reports=[evaluate(manifest)]+[evaluate(manifest,f) for f in (args.focal or []) if f!=contract['camera_focal_length_mm']]
    result={'manifest_sha256':sha,'model_matches_recorded_isaac_camera':model_check,'reports':reports,
            'occlusion_by_robot_checked':False}
    for r in reports:
        print(f"focal {r['camera_focal_length_mm']:5.1f} mm | in frame: {r['all_points_in_frame']} "
              f"(margin {r['worst_margin_px']:.0f} px) | 1 mm = {r['min_px_per_mm_640']:.2f} px @640, "
              f"{r['min_px_per_mm_224']:.2f} px @224 | clearance {r['clearance_px_224']:.2f} px @224")
    if args.output: args.output.write_text(json.dumps(result,indent=2)+'\n')
    if not reports[0]['all_points_in_frame']:
        raise SystemExit('Manifest camera does not keep every case in frame.')
    return result


if __name__=='__main__':
    main()
