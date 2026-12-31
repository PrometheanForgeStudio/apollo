"""A small palette that keeps small but distinct colours, such as a face among armour."""
from __future__ import annotations

import cv2
import numpy as np


def reduce(rgb: np.ndarray, colours: int) -> tuple[np.ndarray, np.ndarray]:
    """(each pixel's colour number, the palette) for an (N, 3) uint8 array, at most `colours` of
    them. Clusters in Lab, where distance is close to how different two colours look."""
    seen, back = np.unique(rgb, axis=0, return_inverse=True)
    back = back.reshape(-1)
    if len(seen) <= colours:
        return back, seen
    lab = cv2.cvtColor(rgb[None], cv2.COLOR_RGB2LAB)[0].astype(np.float32)
    sample = lab[:: max(1, len(lab) // 30000)]
    if len(sample) < colours:
        sample = lab
    cv2.setRNGSeed(0)                       # the same picture gives the same palette
    stop = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    _, _, centres = cv2.kmeans(sample, colours, None, stop, 3, cv2.KMEANS_PP_CENTERS)
    numbers = np.concatenate([((part[:, None, :] - centres[None]) ** 2).sum(axis=2).argmin(axis=1)
                              for part in np.array_split(lab, max(1, len(lab) // 20000))])
    palette = np.zeros((colours, 3), np.uint8)
    for n in np.unique(numbers):
        palette[n] = np.median(rgb[numbers == n], axis=0)
    return numbers, palette
