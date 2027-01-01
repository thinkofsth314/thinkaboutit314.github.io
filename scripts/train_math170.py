"""Incrementally learn the last five logits on fixed math165 features."""
from datetime import datetime
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mathassistant.inference import EXPERIMENTS
from mathassistant.models import build_model
from mathassistant.taxonomy import keys_for

EPOCHS = 18


@torch.no_grad()
def features(backbone, x, normalization):
    batches = []
    for k in range(0,len(x),256):
        xb = torch.from_numpy(x[k:k+256]).float().unsqueeze(1)/255
        batches.append(backbone((xb-normalization["mean"])/normalization["std"]))
    return torch.cat(batches,0)


def train(exp, data):
    torch.manual_seed(42)
    start = time.monotonic()
    name = EXPERIMENTS[exp]["filename"]
    old = torch.load(ROOT/"models_math165"/name, map_location="cpu", weights_only=True)
    assert old["class_keys"] == keys_for("math170")[:165] and old["experiment"] == exp
    model = build_model(old["model_type"],165)
    model.load_state_dict(old["state_dict"])
    model.eval().requires_grad_(False)
    if exp != "mlp":
        model.to(memory_format=torch.channels_last)
    block = model.net if exp=="mlp" else model.classifier
    head = block[-1]
    block[-1] = nn.Identity()
    train_x = features(model,data["train_images"],old["input"])
    val_x = features(model,data["val_images"],old["input"])
    train_y = torch.from_numpy(data["train_labels"])
    val_y = torch.from_numpy(data["val_labels"])
    new = nn.Linear(head.in_features,5)
    opt = torch.optim.AdamW(new.parameters(),lr=.01)
    decay = torch.optim.lr_scheduler.CosineAnnealingLR(opt,EPOCHS,eta_min=.0003)
    # The 165 old logits remain fixed. logsumexp gives their joint contribution
    # to the softmax denominator, so each epoch only needs five trainable rows.
    frozen = head(train_x).logsumexp(1,keepdim=True)
    old_val = head(val_x)
    targets = (train_y-164).clamp_min(0)
    weights = torch.ones(6)
    weights[1:] = 350 / torch.bincount(targets)[1:].float()
    best_score, best, history = -1, None, []
    print(exp,"feature cache ready",flush=True)
    for epoch in range(1,EPOCHS+1):
        loss_sum = 0
        for ids in torch.randperm(len(train_y)).split(256):
            opt.zero_grad(set_to_none=True)
            pred=torch.cat((frozen[ids],new(train_x[ids])),1)
            loss=nn.functional.cross_entropy(pred,targets[ids],weight=weights)
            loss.backward()
            opt.step()
            loss_sum+=float(loss.detach())*len(ids)
        decay.step()
        with torch.no_grad():
            pred=torch.cat((old_val,new(val_x)),1).argmax(1)
            correct=(pred==val_y).float()
            val_acc=correct.mean().item()
            new_recall=torch.stack([correct[val_y==i].mean() for i in range(165,170)]).mean().item()
            old_acc=correct[val_y<165].mean().item()
            score=.9*old_acc+.1*new_recall
            history.append(dict(epoch=epoch,loss=loss_sum/len(train_y),val_acc=val_acc,
                                new_macro_recall=new_recall,old_val_acc=old_acc,score=score))
            if score>best_score:
                best_score=score
                best={k:v.clone() for k,v in new.state_dict().items()}
                best_epoch=epoch
    with torch.no_grad():
        merged=nn.Linear(head.in_features,170)
        merged.weight.copy_(torch.cat((head.weight,best["weight"])))
        merged.bias.copy_(torch.cat((head.bias,best["bias"])))
        block[-1]=merged
    dest=ROOT/"models_math170"
    dest.mkdir(exist_ok=True)
    h=history[best_epoch-1]
    params=dict(initialized_from="math165", trainable_outputs=5, frozen_outputs=165,
                training_method="fixed feature incremental softmax",optimizer="AdamW",
                selection="0.9 * old_val_acc + 0.1 * new_macro_recall",
                epochs_run=EPOCHS,seed=42,batch_size=256,best_epoch=best_epoch,
                selected_val_acc=h["val_acc"],seconds=round(time.monotonic()-start,1))
    payload=dict(old, profile="math170",class_keys=keys_for("math170"),
                 state_dict=model.state_dict(),train_size=len(train_y),val_size=len(val_y),
                 trained_at=datetime.now().astimezone().isoformat(timespec="seconds"),training=params)
    tmp=dest/(name+".tmp")
    torch.save(payload,tmp)
    tmp.replace(dest/name)
    log=ROOT/"artifacts/training"/f"math170_{exp}_history.json"
    log.parent.mkdir(exist_ok=True,parents=True)
    log.write_text(json.dumps(dict(experiment=exp,profile="math170",history=history,**params),
                              indent=2),encoding="utf8")
    print(exp,"selected:",h,"seconds:",params["seconds"],flush=True)


if __name__=="__main__":
    torch.set_num_threads(8)
    with np.load(ROOT/"data/processed/math170/dataset.npz") as data:
        for experiment in EXPERIMENTS:
            train(experiment,data)

