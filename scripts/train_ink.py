"""Fine-tune SmallCNN for stylus input, without touching the three baselines."""
import json
import time
from datetime import datetime

import numpy as np
import torch
from torch.nn import functional as F

from train import ROOT, augment_affine, build_model, seed_everything
from mathassistant.taxonomy import keys_for

EPOCHS = 8
SEED = 207
AUG = dict(max_angle_deg=8, max_shear_deg=7, min_scale=.95, max_scale=1.07,
           max_translate=.052)


def tensors(profile, name):
    with np.load(ROOT/f"data/processed/{profile}/dataset.npz") as data:
        x = torch.from_numpy(data[name+"_images"]).float().unsqueeze(1)/255
        y = torch.from_numpy(data[name+"_labels"]).long()
    return x, y


def jitter(batch, gen):
    # Preserve some original images, especially for narrow symbols like 1, l and |.
    x = augment_affine(batch,gen,AUG)
    wide = F.max_pool2d(x,3,stride=1,padding=1)
    variation = torch.rand((len(x),1,1,1), generator=gen)
    x = torch.where(variation < .25, x+.24*(wide-x), x)
    return torch.where(variation > .68,batch,x)


def main():
    seed_everything(SEED)
    gen = torch.Generator().manual_seed(SEED+1)
    torch.set_num_threads(8)
    checkpoint = torch.load(ROOT/"models_math170/cnn.pt",map_location="cpu",weights_only=True)
    keys = keys_for("math170")
    assert checkpoint["class_keys"] == keys
    model = build_model("small_cnn",len(keys))
    model.load_state_dict(checkpoint["state_dict"])
    model.to(memory_format=torch.channels_last)
    mean, std = [checkpoint["input"][k] for k in ("mean","std")]
    old, y_old = tensors("math170","train")
    ink, y_ink = tensors("ink170","train")
    x,y = torch.cat([old,ink]),torch.cat([y_old,y_ink])
    val = [tensors(profile,"val") for profile in ("math170","ink170")]
    difficult = "x X chi times lt gt 0 O o l 1 I vbar e epsilon rho s integral 5 2 z Z 4 A 7 r gamma lparen rparen".split()
    special = torch.where(torch.isin(y_ink,torch.tensor([keys.index(k) for k in difficult])))[0]
    opt = torch.optim.AdamW(model.parameters(),lr=.00055,weight_decay=.01)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt,EPOCHS,eta_min=.000025)
    dest = ROOT/"models_math170_ink"
    dest.mkdir(exist_ok=True)
    log = ROOT/"artifacts/training/ink170_history.json"
    log.parent.mkdir(parents=True,exist_ok=True)
    history = []
    best = -1
    for epoch in range(EPOCHS+1):
        start = time.monotonic()
        if epoch:
            model.train()
            # Replay old symbols to limit forgetting and oversample ambiguous pen strokes.
            ids = torch.cat((torch.randperm(len(old))[:32000],
                             torch.arange(len(ink))+len(old),special+len(old)))
            loss_sum = 0
            for idx in ids[torch.randperm(len(ids))].split(256):
                batch = jitter(x[idx],gen)
                opt.zero_grad(set_to_none=True)
                pred = model(((batch-mean)/std).contiguous(memory_format=torch.channels_last))
                loss = F.cross_entropy(pred,y[idx],label_smoothing=.015)
                loss.backward()
                opt.step()
                loss_sum += float(loss.detach())*len(idx)
            scheduler.step()
        model.eval()
        with torch.inference_mode():
            rates = []
            for vx,vy in val:
                pred = torch.cat([model((b-mean)/std).argmax(1) for b in vx.split(256)])
                rates.append(float((pred==vy).float().mean()))
        score = .5*(rates[0]+rates[1])
        row = dict(epoch=epoch,original_val=rates[0],ink_val=rates[1],score=score,
                   loss=loss_sum/len(ids) if epoch else None,seconds=round(time.monotonic()-start,2))
        history.append(row)
        if score > best:
            best, best_epoch = score, epoch
            if epoch:
                meta = dict(initialized_from="math170/cnn.pt", seed=SEED, best_epoch=epoch,
                            selection="mean of original and ink validation accuracy",
                            replay=32000, ink=len(ink), hard_repeat=len(special), augmentation=AUG)
                payload = dict(checkpoint, training=meta, train_size=len(ids),
                               val_size=sum(len(a) for a,_ in val),state_dict=model.state_dict(),
                               trained_at=datetime.now().astimezone().isoformat(timespec="seconds"))
                torch.save(payload,dest/"cnn.pt.tmp")
                (dest/"cnn.pt.tmp").replace(dest/"cnn.pt")
        log.write_text(json.dumps(dict(history=history, best_epoch=best_epoch, seed=SEED),
                                   indent=2), encoding="utf8")
        print(row, "selected", best_epoch,flush=True)
    if not best_epoch:
        raise RuntimeError("Validation did not improve. Keep the baseline.")


if __name__ == "__main__":
    main()
