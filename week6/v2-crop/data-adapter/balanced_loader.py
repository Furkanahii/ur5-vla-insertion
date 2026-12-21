"""Development sampler for the frozen V2 training split.

Balance chunk start phases without exposing phase labels to the VLA. The
validation loader and training-only normalization are the original ones.
"""
import tensorflow as tf
from torch.utils.data import IterableDataset
from prismatic.vla.datasets.rlds.dataset import apply_frame_transforms
from ur5_loader import make_ur5_dataset

# 143 valid chunk starts: align 0..29, insertion 30..129, dwell 130..142.
PHASES=((0,30,.45),(30,130,.45),(130,143,.10))

def phase_trajectory(trajectory,start,end,phase):
    with tf.control_dependencies([tf.debugging.assert_equal(tf.shape(trajectory['action'])[0],143)]):
        out=tf.nest.map_structure(lambda v:v[start:end],trajectory)
        out['sample_phase']=tf.fill([end-start],tf.constant(phase,tf.int32))
        return out

def make_balanced_dataset(root,seed=17):
    base,stats=make_ur5_dataset(root,'train',decode_images=False,flatten=False)
    streams=[]
    for phase,(start,end,_) in enumerate(PHASES):
        ds=base.traj_map(lambda traj,s=start,e=end,p=phase:phase_trajectory(traj,s,e,p),num_parallel_calls=1)
        # Shuffle only compressed sequences/chunks before pixel decoding.
        ds=ds.shuffle(32,seed=seed+phase,reshuffle_each_iteration=True)
        ds=ds.flatten(num_parallel_calls=1).shuffle(512,seed=seed+10+phase,reshuffle_each_iteration=True)
        from crop import apply_crop
        ds=apply_crop(ds)
        ds=apply_frame_transforms(ds,train=False,resize_size=(224,224),num_parallel_calls=1).repeat()
        streams.append(ds)
    mixed=tf.data.Dataset.sample_from_datasets(streams,weights=[p[2] for p in PHASES],seed=seed)
    return mixed,stats

class BalancedUR5RLDSDataset(IterableDataset):
    def __init__(self,root,batch_transform,seed=17):
        self.dataset,stats=make_balanced_dataset(root,seed)
        self.dataset_statistics={'ur5_insertion_v2':stats}
        self.batch_transform=batch_transform
        self.length=28600
    def __iter__(self):
        counts=[0,0,0]
        for i,row in enumerate(self.dataset.as_numpy_iterator(),1):
            counts[int(row['sample_phase'])]+=1
            if i%500==0:print('UR5_TRAIN_PHASE_SAMPLES',i,counts,flush=True)
            yield self.batch_transform(row)
    def __len__(self):return self.length
