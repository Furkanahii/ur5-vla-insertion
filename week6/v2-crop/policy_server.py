"""Serve the trained OpenVLA-OFT policy on the same Slurm GPU as Isaac Lab."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace

import numpy as np
from PIL import Image
import tensorflow as tf
tf.config.set_visible_devices([], 'GPU')
import torch
from transformers import AutoModelForVision2Seq, AutoProcessor
from peft import PeftModel
from experiments.robot.openvla_utils import get_action_head, get_proprio_projector, get_vla_action
from policy_client import atomic_json

def main(args):
    stats=json.loads((args.checkpoint/'dataset_statistics.json').read_text())
    fitted=json.loads((args.dataset/'train_statistics.json').read_text())
    key='ur5_insertion_v2'
    for field in ('action','proprio'):
        for name in ('q01','q99','mask'):
            if not np.array_equal(np.asarray(stats[key][field][name]),np.asarray(fitted[field][name])):
                raise ValueError(f'Checkpoint normalization mismatch: {field}/{name}')
    base=AutoModelForVision2Seq.from_pretrained(str(args.base),torch_dtype=torch.bfloat16,low_cpu_mem_usage=True,
                                                 trust_remote_code=True,local_files_only=True).to('cuda:0')
    vla=PeftModel.from_pretrained(base,str(args.checkpoint/'lora_adapter'),is_trainable=False).merge_and_unload()
    vla.vision_backbone.set_num_images_in_input(1)
    vla.norm_stats=stats
    vla.eval()
    processor=AutoProcessor.from_pretrained(str(args.base),trust_remote_code=True,local_files_only=True)
    cfg=SimpleNamespace(pretrained_checkpoint=str(args.checkpoint),use_l1_regression=True,use_diffusion=False,
                        use_proprio=True,num_images_in_input=1,center_crop=False,unnorm_key=key)
    head=get_action_head(cfg,vla.llm_dim)
    projector=get_proprio_projector(cfg,vla.llm_dim,8)
    from crop import crop_box,crop_array
    box=crop_box()
    atomic_json(args.exchange/'ready.json',{'checkpoint':str(args.checkpoint),'dataset':str(args.dataset),'input':'RGB + instruction + proprio','action_shape':[8,7],'crop_box':box})
    print('UR5_POLICY_READY',flush=True)
    while not (args.exchange/'stop').exists():
        for path in sorted(args.exchange.glob('request-*.json')):
            request=json.loads(path.read_text());step=request['step']
            response=args.exchange/f'response-{step:04d}.json'
            if response.exists():continue
            rgbpath=(args.run/request['rgb']).resolve()
            if not rgbpath.is_relative_to(args.run.resolve()):raise ValueError('Invalid observation image path')
            with Image.open(rgbpath) as image: rgb=np.asarray(image.convert('RGB'))
            proprio=np.asarray(request['proprio'],dtype=np.float32)
            if rgb.shape!=(480,640,3) or proprio.shape!=(8,) or not np.isfinite(proprio).all():raise ValueError('Unexpected observation contract')
            if box is not None: rgb=np.ascontiguousarray(crop_array(rgb,box))
            # Match recorded training resize: the upstream RLDS image transform
            # receives a square 224 image, with no center crop.
            from prismatic.vla.datasets.rlds.obs_transforms import decode_and_resize
            resized=decode_and_resize({'image_primary':tf.convert_to_tensor(rgb)},resize_size=(224,224),depth_resize_size={})['image_primary'].numpy()
            start=time.monotonic()
            actions=np.asarray(get_vla_action(cfg,vla,processor,{'full_image':resized,'state':proprio},request['instruction'],
                                              action_head=head,proprio_projector=projector),dtype=np.float64)
            if actions.shape!=(8,7) or not np.isfinite(actions).all():raise ValueError('Unexpected policy output')
            atomic_json(response,{'step':step,'actions':actions.tolist(),'latency_s':time.monotonic()-start})
            print('POLICY_QUERY',step,flush=True)
        time.sleep(.02)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('base','checkpoint','dataset','run','exchange'):p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args()
    try:main(args)
    except BaseException as error:
        atomic_json(args.exchange/'error.json',{'error':str(error)})
        traceback.print_exc()
        raise
