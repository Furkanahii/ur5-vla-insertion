"""Simulation-only angle study. Independent of the historical training dataset."""
from math import acos, ceil, cos, degrees, hypot, isfinite, pi, sin
from task_math import toward_identity

STUDY_MAX_TILT_DEG = 20

def study_quaternion(x_deg, y_deg):
    """World/base rotation vector, NOT Euler roll/pitch. Limit is experimental."""
    a = hypot(x_deg, y_deg)
    if not all(isfinite(v) for v in (x_deg, y_deg)) or a > STUDY_MAX_TILT_DEG:
        raise ValueError(f'Angle study accepts finite rotation vectors up to {STUDY_MAX_TILT_DEG} degrees.')
    r = a*pi/180
    scale = sin(r/2)/a if a else pi/360
    return [cos(r/2), x_deg*scale, y_deg*scale, 0.0]

def ramp_steps(angle_deg, hz=20):
    # At most 2 degrees/second; preparation and prealignment share this limit.
    return max(30, ceil(abs(angle_deg)*hz/2-1e-9))

def targets(start, hole, spec, quaternion, protocol, speed_mm_s=4.5, contact_offset_x_mm=0.0, contact_offset_y_mm=0.0):
    if protocol not in ('prealign', 'hold_tilt'):
        raise ValueError('Unknown protocol')
    angle = degrees(2*acos(min(1, abs(quaternion[0]))))
    count = ramp_steps(angle, spec.control_hz)
    if not isfinite(speed_mm_s) or speed_mm_s <= 0 or not isfinite(contact_offset_x_mm) or not isfinite(contact_offset_y_mm):
        raise ValueError('Invalid study speed or offset')
    above = [hole[0]+contact_offset_x_mm/1000, hole[1]+contact_offset_y_mm/1000, hole[2]+spec.approach_gap_m]
    bottom = [above[0], above[1], hole[2]-spec.insertion_depth_m]
    descent_steps = ceil((spec.approach_gap_m+spec.insertion_depth_m)*1000*spec.control_hz/speed_mm_s-1e-9)
    previous = list(start)
    result = []
    # Both protocols share identical translational timing for paired comparisons.
    for dest, n, phase in [(above,count,'align'),(bottom,descent_steps,'insert'),(bottom,20,'dwell')]:
        for i in range(1,n+1):
            q = list(quaternion) if protocol=='hold_tilt' else (
                toward_identity(quaternion,i/n) if phase=='align' else [1.,0.,0.,0.])
            result.append({'position':[a+(b-a)*i/n for a,b in zip(previous,dest)],
                           'orientation':q,'phase':phase})
        previous=dest
    return result

class ForceGuard:
    """Latch a measured pose at the NEXT 20 Hz step after a raw-force crossing.

    Does not promise force limitation: PD holding can sustain contact, and
    opposite normal vectors can cancel. Not a validated hardware safety guard.
    """
    def __init__(self, threshold_n=5.):
        if not isfinite(threshold_n) or threshold_n<=0:
            raise ValueError('Guard threshold must be positive and finite')
        self.threshold=threshold_n
        self.hold=None

    def choose(self, reference, previous_peak, measured_position, measured_q):
        if not isfinite(previous_peak) or previous_peak<0:
            raise ValueError('Invalid contact norm')
        if self.hold is None and previous_peak>=self.threshold:
            self.hold={'position':list(measured_position), 'orientation':list(measured_q),
                       'phase':'guard_hold'}
        return self.hold if self.hold is not None else reference
