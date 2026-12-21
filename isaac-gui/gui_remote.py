"""Runs inside the full Isaac Sim editor (kit --exec): loads the UR5 peg/hole scene and shares the editor window.

The window is captured as JPEG and mouse/keyboard events are injected through Kit's own input provider, so no
X server is needed. The only entry point is a Unix socket in a private directory (GUI_SOCKET); no network port.
"""
import asyncio, collections, ctypes, io, json, os, queue, socket, struct, sys, threading, time, traceback

import carb, carb.input, carb.settings
import omni.appwindow, omni.kit.app, omni.timeline, omni.usd
from carb.input import KeyboardEventType, KeyboardInput, MouseEventType
from PIL import Image

JOINTS = {'shoulder_pan_joint': 0.0, 'shoulder_lift_joint': -1.25, 'elbow_joint': 1.55,
          'wrist_1_joint': -1.35, 'wrist_2_joint': -1.57, 'wrist_3_joint': 0.0}
events, frames, state = collections.deque(), queue.Queue(1), dict(client=None, credit=0, busy=False, last=0.0, sent=0)
capture = None


def on_capture(buffer, size, width, height, fmt):
    try:
        get = ctypes.pythonapi.PyCapsule_GetPointer
        get.restype, get.argtypes = ctypes.POINTER(ctypes.c_byte * size), [ctypes.py_object, ctypes.c_char_p]
        frames.put_nowait((bytes(get(buffer, None).contents), width, height))
    except Exception:
        traceback.print_exc()
        state['busy'] = False


def encoder():
    previous = None
    while True:
        raw, width, height = frames.get()
        client = state['client']
        if state.pop('fresh', False): previous = None
        try:
            if raw != previous and client:
                previous = raw
                out = io.BytesIO()
                Image.frombuffer('RGBA', (width, height), raw, 'raw', 'RGBA', 0, 1).convert('RGB').save(out, 'JPEG', quality=80)
                state['credit'] -= 1
                client.sendall(struct.pack('!I', out.tell()) + out.getvalue())
                state['sent'] += 1
        except OSError:  # A new viewer may already have replaced this one; do not drop it.
            if state['client'] is client: state['client'] = None
        finally:
            state['busy'] = False


def reader(conn):
    try:
        for line in conn.makefile('r', encoding='utf-8'):
            e = json.loads(line)
            if e['t'] == 'ack':
                if state['client'] is conn: state['credit'] = min(state['credit'] + 1, 3)
            else: events.append(e)
    except (OSError, ValueError):
        pass
    if state['client'] is conn: state['client'] = None


def server():
    path = os.environ['GUI_SOCKET']
    if os.path.exists(path): os.unlink(path)
    s = socket.socket(socket.AF_UNIX); s.bind(path); os.chmod(path, 0o600); s.listen(1)
    print('GUI_SOCKET_READY', flush=True)
    while True:
        conn, _ = s.accept()
        old = state['client']
        state.update(client=conn, credit=3, fresh=True)
        if old:
            try: old.shutdown(socket.SHUT_RDWR)
            except OSError: pass
        threading.Thread(target=reader, args=(conn,), daemon=True).start()


def apply(e):
    provider, window = carb.input.acquire_input_provider(), omni.appwindow.get_default_app_window()
    mods = e.get('mod', 0)
    if e['t'] == 'm':
        w, h = window.get_width(), window.get_height()
        scaled = (e['x'], e['y']) if e['k'] == 'SCROLL' else (e['x'] / w, e['y'] / h)  # Scroll takes wheel steps, not a position.
        provider.buffer_mouse_event(window.get_mouse(), getattr(MouseEventType, e['k']), scaled, mods, (e['x'], e['y']))
    elif e['t'] == 'k' and e['key'] in KeyboardInput.__members__:
        provider.buffer_keyboard_key_event(window.get_keyboard(), KeyboardEventType.KEY_PRESS if e['down'] else KeyboardEventType.KEY_RELEASE,
                                           KeyboardInput.__members__[e['key']], mods)
    elif e['t'] == 'c':
        provider.buffer_keyboard_char_event(window.get_keyboard(), e['ch'], mods)


def on_update(_):
    # One button or key change per frame: the editor misses a press and release inside the same frame.
    while events:
        e = events.popleft()
        try: apply(e)
        except Exception: traceback.print_exc()
        if not (e['t'] == 'm' and e['k'] == 'MOVE'): break
    now = time.monotonic()
    if state['client'] and state['credit'] > 0 and not state['busy'] and now - state['last'] > 1 / 25:
        state.update(busy=True, last=now)
        capture.capture_next_frame_swapchain_callback(on_capture)


async def load_scene():
    app = omni.kit.app.get_app()
    for _ in range(60): await app.next_update_async()
    from pxr import Gf, PhysxSchema, UsdGeom, UsdLux, UsdPhysics
    from isaacsim.storage.native import get_assets_root_path_async
    root = await get_assets_root_path_async()
    context = omni.usd.get_context(); await context.new_stage_async(); stage = context.get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z); UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    world = UsdGeom.Xform.Define(stage, '/World'); stage.SetDefaultPrim(world.GetPrim())
    physics = UsdPhysics.Scene.Define(stage, '/World/PhysicsScene')
    physics.CreateGravityDirectionAttr(Gf.Vec3f(0, 0, -1)); physics.CreateGravityMagnitudeAttr(9.81)
    PhysxSchema.PhysxSceneAPI.Apply(physics.GetPrim()).CreateTimeStepsPerSecondAttr(120)
    UsdLux.DomeLight.Define(stage, '/World/Light').CreateIntensityAttr(1000)
    ground = UsdGeom.Cube.Define(stage, '/World/Ground'); ground.CreateSizeAttr(1.0); ground.CreateDisplayColorAttr([Gf.Vec3f(.55, .57, .6)])
    g = UsdGeom.Xformable(ground); g.AddTranslateOp().Set(Gf.Vec3d(0, 0, -.01)); g.AddScaleOp().Set(Gf.Vec3f(4, 4, .02))
    UsdPhysics.CollisionAPI.Apply(ground.GetPrim())
    for p in ('/World/envs', '/World/envs/env_0'): UsdGeom.Xform.Define(stage, p)
    robot = stage.DefinePrim('/World/envs/env_0/Robot', 'Xform')
    robot.GetReferences().AddReference(root + '/Isaac/Robots/UniversalRobots/ur5/ur5.usd')
    await context.load_mdl_async() if hasattr(context, 'load_mdl_async') else None
    for _ in range(600):
        await app.next_update_async()
        if stage.GetPrimAtPath('/World/envs/env_0/Robot/wrist_3_link').IsValid() and context.get_stage_loading_status()[2] == 0: break
    from scene_geometry import build_geometry
    info = build_geometry(stage, 'aligned')
    for prim in stage.Traverse():
        if not str(prim.GetPath()).startswith('/World/envs/env_0/Robot'): continue
        if prim.HasAPI(UsdPhysics.RigidBodyAPI):  # The experiments compensate the arm's weight; here its links ignore gravity.
            PhysxSchema.PhysxRigidBodyAPI.Apply(prim).CreateDisableGravityAttr(True)
        if prim.GetName() in JOINTS:
            deg = JOINTS[prim.GetName()] * 57.29577951308232
            drive = UsdPhysics.DriveAPI.Apply(prim, 'angular')
            drive.CreateStiffnessAttr(800 / 57.29577951308232); drive.CreateDampingAttr(60 / 57.29577951308232); drive.CreateTargetPositionAttr(deg)
            PhysxSchema.JointStateAPI.Apply(prim, 'angular').CreatePositionAttr(deg)
    for i, colour in enumerate(((.9, .25, .1), (.1, .6, .25), (.95, .75, .1))):  # Loose cubes make a gravity change visible.
        cube = UsdGeom.Cube.Define(stage, f'/World/FreeCube_{i + 1}'); cube.CreateSizeAttr(.06); cube.CreateDisplayColorAttr([Gf.Vec3f(*colour)])
        UsdGeom.Xformable(cube).AddTranslateOp().Set(Gf.Vec3d(.45 + .1 * i, -.45, .4 + .15 * i))
        UsdPhysics.CollisionAPI.Apply(cube.GetPrim()); UsdPhysics.RigidBodyAPI.Apply(cube.GetPrim()); UsdPhysics.MassAPI.Apply(cube.GetPrim()).CreateMassAttr(.2)
    from isaacsim.core.utils.viewports import set_camera_view
    set_camera_view(eye=[1.7, -1.5, 1.2], target=[.3, 0, .35])
    omni.timeline.get_timeline_interface().set_end_time(100000)
    print('GUI_SCENE_READY', json.dumps(info), flush=True)


async def safe_load():
    try: await load_scene()
    except Exception: traceback.print_exc(); print('GUI_SCENE_FAILED', flush=True)


sys.path[:0] = ['/task-code', '/pilot-code']
omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate('omni.kit.renderer.capture', True)
import omni.renderer_capture
capture = omni.renderer_capture.acquire_renderer_capture_interface()
subscription = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(on_update, name='gui_remote')
sys.modules['__main__'].__dict__['_gui_remote_keep'] = subscription
for f in (server, encoder): threading.Thread(target=f, daemon=True).start()
asyncio.ensure_future(safe_load())
