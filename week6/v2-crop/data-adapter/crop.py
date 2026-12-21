"""Fixed region-of-interest crop applied before the 224x224 resize, identically in training and at inference.

The V2 camera sees the hole at about 0.6 px/mm after resizing the full 640x480 frame to 224x224, so the 0.75 mm
radial clearance is below half a pixel. A fixed 160x160 window around the workspace (x 240-400, y 175-335 in the
640x480 frame) contains the hole for every fixture offset up to 15 mm and the peg from its start pose, and gives
about 2.2 px/mm. The box comes from UR5_CROP_BOX="x0,y0,x1,y1"; unset means no crop (original behaviour).
"""
import os

def crop_box():
    raw = os.environ.get('UR5_CROP_BOX', '').strip()
    if not raw:
        return None
    box = tuple(int(v) for v in raw.split(','))
    if len(box) != 4 or not (0 <= box[0] < box[2] <= 640 and 0 <= box[1] < box[3] <= 480):
        raise ValueError(f'Invalid UR5_CROP_BOX {raw}')
    return box

def crop_array(rgb, box):
    x0, y0, x1, y1 = box
    return rgb[y0:y1, x0:x1]

def apply_crop(dataset):
    """Decode and crop 'image_primary' in every (chunked) observation; decode_and_resize then only resizes."""
    box = crop_box()
    if box is None:
        return dataset
    import tensorflow as tf
    import dlimp as dl
    x0, y0, x1, y1 = box
    def fn(obs):
        image = obs['image_primary']
        if image.dtype == tf.string:
            image = tf.io.decode_image(image, expand_animations=False, dtype=tf.uint8)
        obs = dict(obs); obs['image_primary'] = image[y0:y1, x0:x1]
        return obs
    def frame(f):
        f = dict(f); f['observation'] = dl.vmap(fn)(f['observation'])
        return f
    print('UR5_CROP_BOX_APPLIED', box, flush=True)
    return dataset.frame_map(frame, 1)
