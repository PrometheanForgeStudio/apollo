"""Which nodes of a graph run together, because they hand each other values kept in memory."""

from __future__ import annotations

from typing import Callable


def groups(order: list[str], wires: dict, shares: Callable[[str, str], bool],
           joins: Callable[[str], bool]) -> list[list[str]]:
    """The stages to make, each the nodes it runs, in the order they run.

    `order` has every node after what feeds it; `wires` is {target: {port: (source, source port)}};
    `shares(source, port)` says an output is kept in memory; `joins(node)` that a node can run in a
    worker. A node is a group of its own, except nodes that share a value, and any worker node on a
    path between them. Raises ValueError when a node that cannot join is between them."""
    before: dict[str, set[str]] = {}
    for nid in order:
        sources = {source for source, _ in wires[nid].values()}
        before[nid] = sources.union(*(before[s] for s in sources))
    group = {nid: {nid} for nid in order}

    def join(members: set[str]) -> None:
        merged = set().union(*(group[n] for n in members))
        for n in merged:
            group[n] = merged

    for nid in order:
        for source, port in wires[nid].values():
            if shares(source, port):
                join({source, nid})
    changed = True
    while changed:
        changed = False
        for nid in order:
            members = group[nid]
            fed_by = set().union(*(before[m] for m in members))
            between = {n for n in fed_by - members if before[n] & members}
            if between:
                outside = sorted(n for n in between if not joins(n))
                if outside:
                    raise ValueError(f"{', '.join(sorted(members))} share values in memory, so {outside[0]} "
                                     "cannot run between them")
                join(members | between)
                changed = True
    found, done, waiting = [], set(), list(order)
    while waiting:
        nid = next(n for n in waiting if set().union(*(before[m] for m in group[n])) - group[n] <= done)
        members = [n for n in order if n in group[nid]]
        found.append(members)
        done.update(members)
        waiting = [n for n in waiting if n not in done]
    return found
