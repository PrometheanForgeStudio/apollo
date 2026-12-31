"""Give each face of a model a part, in the AI environment: `run.py <args.json>`.

SAM 2 marks the regions of each picture of the model. Regions that cover the same surface in
different pictures are one part, and each patch of the surface takes the part it was marked as most.
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import pipeline

SMALL = 0.01  # a part under this share of the surface joins a neighbour
ALIKE = 0.3  # how much two views' regions must overlap to be one part


def regions(generator, picture: np.ndarray, shown: np.ndarray) -> np.ndarray:
    """A number per pixel: the smallest region of the model that holds it (0: none)."""
    found = generator(Image.fromarray(picture), points_per_batch=64)
    masks = sorted((np.asarray(m) > 0 for m in found["masks"]), key=lambda m: -int(m.sum()))
    out = np.zeros(shown.shape, np.int32)
    for number, mask in enumerate(masks, 1):
        if (mask & shown).sum() > 0.6 * mask.sum():  # not the background
            out[mask] = number
    return out


def parts(marks: list[dict], touching: np.ndarray, areas: np.ndarray, most: int) -> np.ndarray:
    """A part per patch, from what each view marked it as (`marks[view][patch]`, 0: nothing).

    A region of one view and one of another are one part where they cover mostly the same patches
    that the view shows. A patch takes the part it was marked as most."""
    found: list[set] = []  # the patches of each part so far
    votes = [Counter() for _ in areas]
    for view in marks:
        shown = set(view)
        regions_of = defaultdict(set)
        for patch, region in view.items():
            if region:
                regions_of[region].add(patch)
        for region in sorted(regions_of.values(), key=len, reverse=True):
            alike = [(len(region & part) / len(region | (part & shown)), n) for n, part in enumerate(found)]
            share, number = max(alike, default=(0, -1))
            if share < ALIKE:
                number = len(found)
                found.append(set())
            found[number] |= region
            for patch in region:
                votes[patch][number] += 1

    beside = [set() for _ in areas]
    for a, b in touching.tolist():
        beside[a].add(b)
        beside[b].add(a)
    label = [v.most_common(1)[0][0] if v else -1 for v in votes]
    edge = [i for i, part in enumerate(label) if part >= 0]
    for i in edge:  # grows as it is read: outwards from what was marked, one step at a time
        for near in beside[i]:
            if label[near] < 0:
                label[near] = label[i]
                edge.append(near)
    label = [max(part, 0) for part in label]  # a loose piece no view marked

    size = defaultdict(float)
    for i, part in enumerate(label):
        size[part] += float(areas[i])
    joins = defaultdict(Counter)
    for a, others in enumerate(beside):
        for b in others:
            if label[a] != label[b]:
                joins[label[a]][label[b]] += 1
    into = {}
    total = sum(size.values())
    while len(size) > 1:
        part = min(size, key=size.get)
        if len(size) <= most and size[part] >= SMALL * total:
            break
        near = joins.pop(part, Counter())
        # A loose piece touches nothing: it goes with the largest part.
        other = near.most_common(1)[0][0] if near else max((p for p in size if p != part), key=size.get)
        into[part] = other
        size[other] += size.pop(part)
        for neighbour, shared in near.items():
            joins[neighbour].pop(part, None)
            if neighbour != other:
                joins[other][neighbour] += shared
                joins[neighbour][other] += shared

    def final(part: int) -> int:
        while part in into:
            part = into[part]
        return part

    return np.array([final(p) for p in label], np.int32)


def main() -> None:
    a = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    data = np.load(a["views"])
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    generator = pipeline("mask-generation", model=a["model"], device=device)
    patch = data["patch"]
    marks = []
    for number, (picture, seen) in enumerate(zip(data["pictures"], data["seen"]), 1):
        marked = regions(generator, picture, seen >= 0)
        counts = defaultdict(Counter)
        for at, region in zip(patch[seen[seen >= 0]].tolist(), marked[seen >= 0].tolist()):
            counts[at][region] += 1
        marks.append({at: c.most_common(1)[0][0] for at, c in counts.items()})
        print(f"[parts] view {number}: {marked.max()} regions", flush=True)
    areas = np.bincount(patch, weights=data["areas"])
    touching = patch[data["touching"]]
    label = parts(marks, touching[touching[:, 0] != touching[:, 1]], areas, a["most"])
    np.save(a["out"], label[patch])


if __name__ == "__main__":
    main()
