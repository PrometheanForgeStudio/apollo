"""Model-free operations on game pictures, each module one concern. The `2d` provider runs them."""

from tools.core.imageops import (basic, channels, cleanup, files, filters, layout, lists, mask, normals, pages, palette, shape,
                                 sprite, text, tile)
from tools.core.imageops.base import Operation

OPERATIONS: dict[str, Operation] = {
    op.capability: op
    for module in (palette, cleanup, shape, sprite, tile, mask, basic, layout, channels, filters, text, normals, files, lists, pages)
    for op in module.OPERATIONS
}
