"""Use the pinned upstream training entry with explicitly selected UR5 data."""
import importlib.util
import json
import os
from pathlib import Path
import random
import sys

import numpy as np
import torch

from ur5_loader import UR5RLDSDataset

def ur5_dataset(data_root_dir, dataset_name, batch_transform, *, resize_resolution,
                shuffle_buffer_size, image_aug, train=True):
    if dataset_name != 'ur5_insertion_v2' or image_aug:
        raise ValueError('Use the UR5 V2 dataset and the verified fixed camera transform.')
    if tuple(resize_resolution)[-2:] != (224,224):
        raise ValueError(f'Unexpected image size: {resize_resolution}')
    if train and os.environ.get("UR5_PHASE_BALANCED")=="1":
        from balanced_loader import BalancedUR5RLDSDataset
        print("UR5_PHASE_BALANCED_TRAINING",flush=True)
        return BalancedUR5RLDSDataset(data_root_dir,batch_transform)
    return UR5RLDSDataset(data_root_dir,batch_transform,train=train,
                          shuffle_buffer_size=max(1,min(256,shuffle_buffer_size)))

def main():
    seed=17
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)
    upstream=Path(os.environ['OFT_SOURCE'])/'vla-scripts/finetune.py'
    spec=importlib.util.spec_from_file_location('pinned_oft_finetune',upstream)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    module.RLDSDataset=ur5_dataset
    module.finetune()

if __name__=='__main__':main()
