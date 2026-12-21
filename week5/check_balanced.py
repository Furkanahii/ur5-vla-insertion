"""Check real V2 phase slices, mixed draws and a genuine collator batch."""
import argparse,json
from pathlib import Path
import numpy as np
from balanced_loader import make_balanced_dataset
from transformers import AutoProcessor
from prismatic.vla.action_tokenizer import ActionTokenizer
from prismatic.vla.datasets import RLDSBatchTransform
from prismatic.models.backbones.llm.prompting import PurePromptBuilder
from prismatic.util.data_utils import PaddedCollatorForActionPrediction

p=argparse.ArgumentParser();p.add_argument('dataset',type=Path);p.add_argument('model',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
ds,stats=make_balanced_dataset(a.dataset);counts=[0,0,0];examples=[]
processor=AutoProcessor.from_pretrained(str(a.model),trust_remote_code=True,local_files_only=True)
transform=RLDSBatchTransform(ActionTokenizer(processor.tokenizer),processor.tokenizer,image_transform=processor.image_processor.apply_transform,
                            prompt_builder_fn=PurePromptBuilder,use_wrist_image=False,use_proprio=True)
for i,row in enumerate(ds.take(100).as_numpy_iterator()):
    counts[int(row['sample_phase'])]+=1
    assert row['action'].shape==(8,7) and row['observation']['image_primary'].shape==(1,224,224,3)
    assert np.isfinite(row['action']).all() and np.all(row['action'][...,6]==0)
    if i<2:examples.append(transform(row))
assert min(counts)>0 and counts[0]>=25 and counts[1]>=25
collator=PaddedCollatorForActionPrediction(processor.tokenizer.model_max_length,processor.tokenizer.pad_token_id,padding_side='right')
batch=collator(examples);assert tuple(batch['actions'].shape)==(2,8,7)
result={'passed':True,'sampled_phase_counts':counts,'target_weights':[.45,.45,.10],'dataset':'frozen V2 train only','actions_shape':list(batch['actions'].shape)}
a.output.write_text(json.dumps(result,indent=2)+'\n');print('BALANCED_LOADER_VERIFIED',json.dumps(result))
