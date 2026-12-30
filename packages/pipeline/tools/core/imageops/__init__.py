"""Model-free operations on game pictures, each module one concern. The `2d` provider runs them."""

from tools.core.imageops import basic, cleanup, mask, palette, shape, sprite, tile
from tools.core.imageops.base import Operation

OPERATIONS: dict[str, Operation] = {
    op.capability: op for module in (palette, cleanup, shape, sprite, tile, mask, basic) for op in module.OPERATIONS
}
