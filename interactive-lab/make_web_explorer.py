from pathlib import Path
s=Path('interactive-lab/explore_ur5.py').read_text()
head=s[:s.index('    import time\n')]
head=head.replace('    contacts=ContactSensorCfg(','''    observer=CameraCfg(prim_path='{ENV_REGEX_NS}/Observer',width=960,height=600,data_types=['rgb'],update_period=0,
                     spawn=sim_utils.PinholeCameraCfg(focal_length=20.0,clipping_range=(.03,10.0)))
    contacts=ContactSensorCfg(''')
body='''    import time,io,queue,secrets
    from http.server import BaseHTTPRequestHandler,HTTPServer
    from math import sin,cos,atan2,sqrt
    commands=queue.Queue(maxsize=20)
    token=Path('/explorer/.http-token').read_text().strip()
    state={'frame':None,'status':{'ready':False},'frozen':False,'plan':None,'index':0,'view':'overview'}
    observer=scene['observer']
    view_eye=[1.5,1.4,1.25]
    view_target=[0,0,.45]
    def update_view():
        observer.set_world_poses_from_view(torch.tensor([view_eye],device=sim.device),torch.tensor([view_target],device=sim.device))
    update_view()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*unused): pass
        def authorized(self):
            return secrets.compare_digest(self.headers.get('Authorization',''),'Bearer '+token)
        def reply(self,code,kind,data):
            self.send_response(code);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store');self.end_headers()
            try: self.wfile.write(data)
            except (BrokenPipeError,ConnectionResetError): pass
        def do_GET(self):
            if not self.authorized(): self.reply(401,'text/plain',b'Unauthorized');return
            if self.path.startswith('/frame.jpg'):
                frame=state['frame']
                self.reply(200 if frame else 503,'image/jpeg' if frame else 'text/plain',frame or b'Loading')
            elif self.path.startswith('/status'):
                self.reply(200,'application/json',json.dumps(state['status']).encode())
            else: self.reply(404,'text/plain',b'Not found')
        def do_POST(self):
            if not self.authorized(): self.reply(401,'text/plain',b'Unauthorized');return
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=1024: raise ValueError('Invalid body')
                data=json.loads(self.rfile.read(length))
                if data.get('op') not in {'overview','close','sensor','left','right','zoom-in','zoom-out','expert','reset','freeze','add','remove','save','x+','x-','y+','y-','z+','z-'}: raise ValueError('Unknown operation')
                commands.put_nowait(data['op'])
                self.reply(202,'application/json',b'{"accepted":true}')
            except (ValueError,queue.Full): self.reply(400,'text/plain',b'Invalid command')
    server=HTTPServer(('0.0.0.0',18777),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    home=start[:];hold=p[0].tolist();hold_q=q[0].tolist()
    deadline=time.monotonic()+45*60
    next_frame=0
    print('WEB_EXPLORER_READY port=18777',flush=True)
    while app.is_running() and time.monotonic()<deadline:
        tick=time.monotonic()
        try: op=commands.get_nowait()
        except queue.Empty: op=None
        stage=get_current_stage()
        if op in ('overview','close'):
            state['view']='observer'
            view_eye[:]=[1.5,1.4,1.25] if op=='overview' else list(CONTRACT['camera_position_world_m'])
            view_target[:]=[0,0,.45] if op=='overview' else list(CONTRACT['camera_look_at_world_m'])
            update_view()
        elif op=='sensor': state['view']='sensor'
        elif op in ('left','right','zoom-in','zoom-out'):
            state['view']='observer'
            dx,dy,dz=[a-b for a,b in zip(view_eye,view_target)]
            if op in ('left','right'):
                angle=(1 if op=='left' else -1)*15*3.141592653589793/180
                dx,dy=dx*cos(angle)-dy*sin(angle),dx*sin(angle)+dy*cos(angle)
            else:
                factor=.85 if op=='zoom-in' else 1/.85
                if .15<sqrt(dx*dx+dy*dy+dz*dz)*factor<4: dx,dy,dz=dx*factor,dy*factor,dz*factor
            view_eye[:]=[view_target[0]+dx,view_target[1]+dy,view_target[2]+dz]
            update_view()
        elif op=='freeze': state['frozen']=not state['frozen']
        elif op=='reset':
            state['plan']=None
            robot.write_joint_state_to_sim(robot.data.default_joint_pos,robot.data.default_joint_vel)
            robot.set_joint_position_target(robot.data.default_joint_pos)
            controller.reset();scene.reset()
            hold=home[:];hold_q=[1,0,0,0];state['frozen']=False
            update_view()
        elif op=='expert':
            p,q,*_=tcp()
            state['plan']=expert_targets(p[0].tolist(),hole_top,args.scenario,SPEC,q[0].tolist());state['index']=0;state['frozen']=False
        elif op in ('x+','x-','y+','y-','z+','z-'):
            state['plan']=None;state['frozen']=False
            axis='xyz'.index(op[0]);hold[axis]=max(home[axis]-.02,min(home[axis]+.02,hold[axis]+(.001 if op[1]=='+' else -.001)))
        elif op=='add' and not stage.GetPrimAtPath('/World/ExploreObstacle').IsValid():
            cfg=sim_utils.CuboidCfg(size=(.03,.03,.03),collision_props=sim_utils.CollisionPropertiesCfg(),visual_material=sim_utils.PreviewSurfaceCfg(diffuse_color=(.95,.25,.05)))
            cfg.func('/World/ExploreObstacle',cfg,translation=(hole_top[0]+.08,hole_top[1],hole_top[2]+.015))
        elif op=='remove' and stage.GetPrimAtPath('/World/ExploreObstacle').IsValid(): stage.RemovePrim('/World/ExploreObstacle')
        elif op=='save':
            stage.GetRootLayer().Export(str(args.output/'exploration_scene.usda'));print('WEB_SCENE_SAVED',flush=True)
        if not state['frozen']:
            if state['plan'] is not None:
                ref=state['plan'][state['index']];hold,hold_q=ref['position'],ref['orientation'];state['index']+=1
                if state['index']>=len(state['plan']): state['plan']=None
            advance_control(hold,hold_q)
        else: sim.render()
        p,q,p_world,q_world,_=tcp()
        metrics=insertion_metrics(p_world[0].tolist(),q_world[0].tolist(),hole_top,SPEC)
        state['status']={'ready':True,'depth_mm':metrics['depth_m']*1000,'tilt_deg':metrics['axis_tilt_deg'],'frozen':state['frozen'],'expert_running':state['plan'] is not None,'view':state['view'],'seconds_remaining':max(0,int(deadline-time.monotonic())),'obstacle_present':stage.GetPrimAtPath('/World/ExploreObstacle').IsValid(),'model_used':False}
        if time.monotonic()>=next_frame:
            selected=camera if state['view']=='sensor' else observer
            rgb=selected.data.output['rgb'][0,...,:3].cpu().numpy()
            stream=io.BytesIO();Image.fromarray(rgb).save(stream,format='JPEG',quality=82)
            state['frame']=stream.getvalue();next_frame=time.monotonic()+.2
        time.sleep(max(0,.05-(time.monotonic()-tick)))
    server.shutdown()
'''
footer=s[s.index('\n\ntry:\n    main()'):]
Path('interactive-lab/web_explore_ur5.py').write_text(head+body+footer)
compile(head+body+footer,'web_explore_ur5.py','exec')
job=Path('interactive-lab/job.slurm').read_text().replace('ur5-explore','ur5-web-lab').replace('explore-%j.log','web-%j.log').replace('/explorer/explore_ur5.py','/explorer/web_explore_ur5.py').replace('--livestream 1','--livestream 0')
Path('interactive-lab/web.slurm').write_text(job)
