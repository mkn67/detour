#!/usr/bin/env python3
"""Exact integral DAG-MCF solver (SSP with Johnson potentials and lexicographic (cost, hub) costs)."""
from __future__ import annotations

import heapq
from dataclasses import dataclass

import numpy as np

COST_SCALE = 10**12


@dataclass
class Arc:
    u: int
    v: int
    cap: int
    primary: int
    hub: int
    kind: str
    z: int = -1
    t: int = -1
    flow: int = 0


@dataclass
class ResidualEdge:
    to: int
    rev: int
    cap: int
    primary: int
    hub: int
    arc_id: int
    sign: int


def _pair_add(a: tuple[int, int], b: tuple[int, int]) -> tuple[int, int]:
    return a[0] + b[0], a[1] + b[1]


def _pair_sub(a: tuple[int, int], b: tuple[int, int]) -> tuple[int, int]:
    return a[0] - b[0], a[1] - b[1]


def _nonnegative_reduced(c: tuple[int, int]) -> tuple[int, int]:
    # Primary arc costs are fixed-point integers, so lexicographic feasibility
    # does not depend on floating-point tie rounding.
    if c[0] < 0 or (c[0] == 0 and c[1] < 0):
        raise RuntimeError(f"Negative reduced lexicographic cost: {c}")
    return c


def _build_network(
    reward: np.ndarray,
    initial: np.ndarray,
    cap: int,
    gamma_plus: np.ndarray,
    gamma_minus: np.ndarray,
    gamma_hub: np.ndarray,
) -> tuple[int, int, int, list[Arc], list[int], dict[tuple[str, int, int], int]]:
    T, Z = reward.shape
    source = 0
    sink = 1
    next_node = 2
    vin = np.empty((T, Z), dtype=int)
    vout = np.empty((T, Z), dtype=int)
    for t in range(T):
        for z in range(Z):
            vin[t, z] = next_node
            next_node += 1
            vout[t, z] = next_node
            next_node += 1
    hin = np.full(T, -1, dtype=int)
    hout = np.full(T, -1, dtype=int)
    for t in range(1, T):
        hin[t] = next_node
        hout[t] = next_node + 1
        next_node += 2
    n_nodes = next_node
    arcs: list[Arc] = []
    key_to_arc: dict[tuple[str, int, int], int] = {}

    def add(u: int, v: int, upper: int, primary: float, hub: int, kind: str, z: int = -1, t: int = -1) -> None:
        idx = len(arcs)
        arcs.append(Arc(u, v, upper, int(round(float(primary) * COST_SCALE)), int(hub), kind, z, t))
        if kind in {"select", "hold", "remove", "add", "hub"}:
            key_to_arc[(kind, z, t)] = idx

    for z in range(Z):
        if initial[z]:
            add(source, int(vin[0, z]), 1, 0.0, 0, "source", z, 0)
    for t in range(T):
        for z in range(Z):
            add(int(vin[t, z]), int(vout[t, z]), 1, -reward[t, z], 0, "select", z, t)
        if t == T - 1:
            for z in range(Z):
                add(int(vout[t, z]), sink, 1, 0.0, 0, "sink", z, t)
            continue
        tr = t + 1
        for z in range(Z):
            add(int(vout[t, z]), int(vin[tr, z]), 1, 0.0, 0, "hold", z, tr)
            add(int(vout[t, z]), int(hin[tr]), 1, gamma_minus[tr - 1, z], 0, "remove", z, tr)
        add(int(hin[tr]), int(hout[tr]), cap, gamma_hub[tr - 1], 1, "hub", -1, tr)
        for z in range(Z):
            add(int(hout[tr]), int(vin[tr, z]), 1, gamma_plus[tr - 1, z], 0, "add", z, tr)

    topo = [source, *[int(vin[0, z]) for z in range(Z)], *[int(vout[0, z]) for z in range(Z)]]
    for t in range(1, T):
        topo.extend((int(hin[t]), int(hout[t])))
        topo.extend(int(vin[t, z]) for z in range(Z))
        topo.extend(int(vout[t, z]) for z in range(Z))
    topo.append(sink)
    return n_nodes, source, sink, arcs, topo, key_to_arc


def solve_dag_mcf(
    reward: np.ndarray,
    initial: np.ndarray,
    cap: int,
    gamma_plus: np.ndarray | None = None,
    gamma_minus: np.ndarray | None = None,
    gamma_hub: np.ndarray | None = None,
) -> dict:
    """Integral SSP with DAG Johnson initialization and lexicographic (cost, hub) costs."""
    reward = np.asarray(reward, dtype=float)
    initial = np.asarray(initial, dtype=bool)
    T, Z = reward.shape
    if initial.shape != (Z,) or initial.sum() > Z:
        raise ValueError("Initial state shape/cardinality invalid")
    K = int(initial.sum())
    if cap < 0:
        raise ValueError("cap must be nonnegative")
    gp = np.zeros((max(T - 1, 0), Z)) if gamma_plus is None else np.asarray(gamma_plus, dtype=float)
    gm = np.zeros((max(T - 1, 0), Z)) if gamma_minus is None else np.asarray(gamma_minus, dtype=float)
    gh = np.zeros(max(T - 1, 0)) if gamma_hub is None else np.asarray(gamma_hub, dtype=float)
    if gp.shape != (T - 1, Z) or gm.shape != gp.shape or gh.shape != (T - 1,):
        raise ValueError("Switching-cost shape mismatch")
    if np.any(gp + gm < -1e-12) or np.any(gh < -1e-12):
        raise ValueError("Assumption (A1) requires gamma+ + gamma- >= 0 and gamma_hub >= 0")
    n, source, sink, arcs, topo, key_to_arc = _build_network(reward, initial, cap, gp, gm, gh)
    graph: list[list[ResidualEdge]] = [[] for _ in range(n)]
    for i, a in enumerate(arcs):
        fwd = ResidualEdge(a.v, len(graph[a.v]), a.cap, a.primary, a.hub, i, 1)
        rev = ResidualEdge(a.u, len(graph[a.u]), 0, -a.primary, -a.hub, i, -1)
        graph[a.u].append(fwd)
        graph[a.v].append(rev)

    dist: list[tuple[int, int] | None] = [None] * n
    dist[source] = (0, 0)
    for u in topo:
        if dist[u] is None:
            continue
        for e in graph[u]:
            if e.sign < 0 or e.cap <= 0:
                continue
            cand = _pair_add(dist[u], (e.primary, e.hub))
            if dist[e.to] is None or cand < dist[e.to]:
                dist[e.to] = cand
    reachable = [d is not None for d in dist]
    potential = [d if d is not None else (0, 0) for d in dist]

    sent = 0
    total = (0, 0)
    while sent < K:
        d: list[tuple[int, int] | None] = [None] * n
        prev: list[tuple[int, int] | None] = [None] * n
        d[source] = (0, 0)
        heap: list[tuple[int, int, int]] = [(0, 0, source)]
        while heap:
            dp, dh, u = heapq.heappop(heap)
            if d[u] != (dp, dh):
                continue
            for ei, e in enumerate(graph[u]):
                if e.cap <= 0 or not reachable[e.to]:
                    continue
                raw = (e.primary, e.hub)
                rc = _nonnegative_reduced(_pair_add(raw, _pair_sub(potential[u], potential[e.to])))
                cand = _pair_add((dp, dh), rc)
                if d[e.to] is None or cand < d[e.to]:
                    d[e.to] = cand
                    prev[e.to] = (u, ei)
                    heapq.heappush(heap, (cand[0], cand[1], e.to))
        if d[sink] is None:
            raise RuntimeError("No augmenting path; flow infeasible")
        d_sink = d[sink]
        for v in range(n):
            if reachable[v]:
                dv = d[v]
                inc = d_sink if (dv is None or dv > d_sink) else dv
                potential[v] = _pair_add(potential[v], inc)
        delta = K - sent
        v = sink
        while v != source:
            u, ei = prev[v]  # type: ignore[misc]
            delta = min(delta, graph[u][ei].cap)
            v = u
        v = sink
        path_cost = (0, 0)
        while v != source:
            u, ei = prev[v]  # type: ignore[misc]
            e = graph[u][ei]
            path_cost = _pair_add(path_cost, (e.primary, e.hub))
            e.cap -= delta
            graph[v][e.rev].cap += delta
            v = u
        total = _pair_add(total, (path_cost[0] * delta, path_cost[1] * delta))
        sent += delta
    for i, a in enumerate(arcs):
        a.flow = a.cap - graph[a.u][next(j for j, e in enumerate(graph[a.u]) if e.arc_id == i and e.sign == 1)].cap
    schedule = np.zeros((T, Z), dtype=bool)
    for z in range(Z):
        for t in range(T):
            schedule[t, z] = arcs[key_to_arc[("select", z, t)]].flow == 1
    swaps = np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1).astype(int)
    self_swaps = []
    for t in range(1, T):
        for z in range(Z):
            removed = arcs[key_to_arc[("remove", z, t)]].flow
            added = arcs[key_to_arc[("add", z, t)]].flow
            if removed and added:
                self_swaps.append((t, z))
    return {
        "schedule": schedule,
        "objective": -float(total[0]) / COST_SCALE,
        "primary_cost": float(total[0]) / COST_SCALE,
        "hub_flow": int(total[1]),
        "swaps": swaps,
        "self_swaps": self_swaps,
        "n_nodes": n,
        "n_arcs": len(arcs),
    }
