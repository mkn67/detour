#!/usr/bin/env python3
"""G1 exact DAG-MCF, LP, and HiGHS MILP audit. Tuning inputs only."""
from __future__ import annotations

import heapq
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import coo_matrix, csr_matrix, vstack

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
V5 = ROOT / "scripts/chapter_05/alternative_paper/v5"
V3 = ROOT / "scripts/chapter_05/alternative_paper/v3"
V4 = ROOT / "scripts/chapter_05/alternative_paper/v4"
for path in (V5, V4, V3):
    sys.path.insert(0, str(path))

# Reuse only read/importable loaders and policy helpers from the prior code.
from run_wp_a3_swap_risk import load_complete_daily_panel  # noqa: E402
from r8_forecast_grid import f2_r8_forecast  # noqa: E402
import decision_certified  # noqa: E402
import stage_d_runner as stage_d  # noqa: E402

TUNING_HVFHV_PANEL = ROOT / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_panel_20261130_01/panel.parquet"
TUNING_HVFHV_FORECASTS = {
    "2026-05": ROOT / "data/benchmarks/alternative_pickup_hotspots/may_forecast_20261129_01/may_forecasts_no_labels.parquet",
    "2026-06": ROOT / "data/benchmarks/alternative_pickup_hotspots/june_forecast_20261129_01/forecasts_no_labels.parquet",
}
YELLOW_RAW = ROOT / "data/raw_yellow"
OUT = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g1_mcf_lp_audit"
T_COMP_SECONDS = 60.0
G_OPT_TOL = 1e-8
COST_TOL = 1e-8
COST_SCALE = 10**12
LEX_OBJ_TOL = 1e-10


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


def _pair_neg(a: tuple[int, int]) -> tuple[int, int]:
    return -a[0], -a[1]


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
    K = int(initial.sum())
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
        # Keep arcs and removals leave period t; re-entry is through the shared hub.
        for z in range(Z):
            add(int(vout[t, z]), int(vin[tr, z]), 1, 0.0, 0, "hold", z, tr)
            add(int(vout[t, z]), int(hin[tr]), 1, gamma_minus[tr - 1, z], 0, "remove", z, tr)
        add(int(hin[tr]), int(hout[tr]), cap, gamma_hub[tr - 1], 1, "hub", -1, tr)
        for z in range(Z):
            add(int(hout[tr]), int(vin[tr, z]), 1, gamma_plus[tr - 1, z], 0, "add", z, tr)

    # Original-network topological order; every initial forward arc points ahead.
    topo = [source]
    for z in range(Z):
        topo.extend((int(vin[0, z]), int(vout[0, z])))
    # The interleaved t=0 order above puts vout before some vin but no t0 inter-zone arcs exist.
    # Build a valid layer order explicitly for all remaining periods.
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
        raise ValueError("Proposition 2 requires gamma+ + gamma- >= 0 and gamma_hub >= 0")
    n, source, sink, arcs, topo, key_to_arc = _build_network(reward, initial, cap, gp, gm, gh)
    graph: list[list[ResidualEdge]] = [[] for _ in range(n)]
    for i, a in enumerate(arcs):
        fwd = ResidualEdge(a.v, len(graph[a.v]), a.cap, a.primary, a.hub, i, 1)
        rev = ResidualEdge(a.u, len(graph[a.u]), 0, -a.primary, -a.hub, i, -1)
        graph[a.u].append(fwd)
        graph[a.v].append(rev)

    # One DAG shortest-path pass for Johnson potentials (pair costs, exact ints).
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
    K = int(initial.sum())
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
        # Flow equals original capacity minus residual capacity on forward edge.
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


def _linear_model(reward, initial, cap, gamma_plus, gamma_minus, gamma_hub, b_sw=None):
    reward = np.asarray(reward, dtype=float)
    T, Z = reward.shape
    L = T - 1
    n_x = T * Z
    n_a = n_r = L * Z
    ia = n_x
    ir = n_x + n_a
    n = n_x + n_a + n_r
    def xidx(t, z): return t * Z + z
    def aidx(t, z): return ia + (t - 1) * Z + z
    def ridx(t, z): return ir + (t - 1) * Z + z
    c = np.zeros(n)
    c[:n_x] = -reward.ravel()
    for t in range(1, T):
        for z in range(Z):
            c[aidx(t, z)] = gamma_plus[t - 1, z] + gamma_hub[t - 1]
            c[ridx(t, z)] = gamma_minus[t - 1, z]
    eq_rows, eq_cols, eq_data, beq = [], [], [], []
    row = 0
    for t in range(T):
        for z in range(Z):
            eq_rows.append(row); eq_cols.append(xidx(t, z)); eq_data.append(1.0)
        beq.append(int(initial.sum())); row += 1
    for t in range(1, T):
        for z in range(Z):
            eq_rows.extend((row, row, row, row))
            eq_cols.extend((aidx(t,z), ridx(t,z), xidx(t,z), xidx(t-1,z)))
            eq_data.extend((1.0,-1.0,-1.0,1.0))
            beq.append(0.0); row += 1
    Aeq = coo_matrix((eq_data,(eq_rows,eq_cols)),shape=(row,n)).tocsr()
    Aub_rows, Aub_cols, Aub_data, bub = [], [], [], []
    row = 0
    for t in range(1, T):
        for z in range(Z):
            Aub_rows.extend((row,row)); Aub_cols.extend((aidx(t,z),ridx(t,z))); Aub_data.extend((1.0,1.0))
            bub.append(1.0); row += 1
        for z in range(Z):
            Aub_rows.append(row); Aub_cols.append(aidx(t,z)); Aub_data.append(1.0)
        bub.append(float(cap)); row += 1
    if b_sw is not None:
        for t in range(1,T):
            for z in range(Z):
                Aub_rows.append(row); Aub_cols.append(aidx(t,z)); Aub_data.append(1.0)
        bub.append(float(b_sw)); row += 1
    Aub = coo_matrix((Aub_data,(Aub_rows,Aub_cols)),shape=(row,n)).tocsr()
    lb = np.zeros(n); ub = np.ones(n)
    for z in range(Z):
        lb[xidx(0,z)] = ub[xidx(0,z)] = float(initial[z])
    integrality = np.zeros(n,dtype=int); integrality[:n_x] = 1
    return c, Aeq, np.asarray(beq), Aub, np.asarray(bub), lb, ub, integrality, (xidx,aidx,ridx)


def solve_lp(reward, initial, cap, gamma_plus, gamma_minus, gamma_hub, b_sw=None):
    c, Aeq, beq, Aub, bub, lb, ub, _, idx = _linear_model(reward,initial,cap,gamma_plus,gamma_minus,gamma_hub,b_sw)
    start = time.perf_counter()
    res = linprog(c,A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=beq,bounds=list(zip(lb,ub)),method="highs")
    elapsed = time.perf_counter()-start
    if not res.success:
        raise RuntimeError(f"LP failed: {res.message}")
    xidx,_,_ = idx
    T,Z=np.asarray(reward).shape
    sched=np.array([[res.x[xidx(t,z)] for z in range(Z)] for t in range(T)])
    return {"objective":-float(res.fun),"schedule_relax":sched,"fractional":bool(np.any(np.minimum(np.abs(sched),np.abs(1-sched))>1e-7)),"runtime":elapsed,"raw":res}


def solve_highs_milp(reward, initial, cap, gamma_plus, gamma_minus, gamma_hub, b_sw=None, time_limit=T_COMP_SECONDS, lexicographic=False):
    c, Aeq, beq, Aub, bub, lb, ub, integrality, idx = _linear_model(reward,initial,cap,gamma_plus,gamma_minus,gamma_hub,b_sw)
    constraints=[LinearConstraint(Aeq,beq,beq),LinearConstraint(Aub,-np.inf,bub)]
    start=time.perf_counter()
    res=milp(c,integrality=integrality,bounds=Bounds(lb,ub),constraints=constraints,options={"time_limit":float(time_limit),"mip_rel_gap":0.0})
    first_elapsed=time.perf_counter()-start
    if res.x is None or res.fun is None:
        raise RuntimeError(f"MILP has no incumbent: status={res.status}, {res.message}")
    gap=getattr(res,"mip_gap",None)
    bound=getattr(res,"mip_dual_bound",None)
    certified=(res.status==0 and gap is not None and bound is not None and np.isfinite([gap,bound,res.fun]).all() and float(gap)<=G_OPT_TOL and abs(float(res.fun)-float(bound))<=G_OPT_TOL)
    if not certified:
        raise RuntimeError(f"MILP not certified g_opt <= {G_OPT_TOL}: status={res.status} gap={gap} bound_delta={None if bound is None else abs(float(res.fun)-float(bound))}")
    primary_res=res
    total_runtime=first_elapsed
    total_nodes=int(getattr(res,"mip_node_count",0) or 0)
    all_gaps=[float(gap)]
    if lexicographic:
        # Secondary solve: preserve the primary optimum and minimize swaps.
        _,aidx,_=idx
        sec=np.zeros_like(c)
        T,Z=np.asarray(reward).shape
        for t in range(1,T):
            for z in range(Z): sec[aidx(t,z)]=1.0
        primary_value=float(res.fun)
        primary_band=LinearConstraint(c.reshape(1,-1),primary_value-LEX_OBJ_TOL,primary_value+LEX_OBJ_TOL)
        t2=time.perf_counter()
        second=milp(sec,integrality=integrality,bounds=Bounds(lb,ub),constraints=constraints+[primary_band],options={"time_limit":float(time_limit),"mip_rel_gap":0.0})
        second_elapsed=time.perf_counter()-t2
        sbound=getattr(second,"mip_dual_bound",None)
        sec_value=None if second.fun is None else int(round(float(second.fun)))
        # The secondary objective is an integer swap count. A dual bound whose
        # conservative integer ceiling reaches the incumbent proves its optimum.
        sec_cert=(second.status==0 and second.x is not None and second.fun is not None and sbound is not None
                  and np.isfinite([sbound,second.fun]).all()
                  and abs(float(second.fun)-sec_value)<=1e-6
                  and int(np.ceil(float(sbound)-1e-7))>=sec_value)
        if not sec_cert:
            raise RuntimeError(f"Secondary integer-swap optimum not certified: status={second.status} fun={second.fun} dual={sbound}")
        res=second
        total_runtime+=second_elapsed
        total_nodes+=int(getattr(second,"mip_node_count",0) or 0)
    xidx,_,_=idx
    T,Z=np.asarray(reward).shape
    sched=np.array([[res.x[xidx(t,z)] for z in range(Z)] for t in range(T)])>=0.5
    swaps=np.logical_and(sched[1:],~sched[:-1]).sum(axis=1).astype(int)
    primary_fun=float(np.dot(c,res.x))
    return {"objective":-primary_fun,"schedule":sched,"swaps":swaps,"runtime":total_runtime,"gap":max(all_gaps),"primary_gap":float(gap),"root_bound_objective":-float(bound),"nodes":total_nodes,"raw":res,"lexicographic":bool(lexicographic)}


def cost_arrays(T: int, Z: int) -> tuple[np.ndarray,np.ndarray,np.ndarray]:
    tt=np.arange(T-1)[:,None]
    zz=np.arange(Z)[None,:]
    gp=0.05+0.01*((zz+2*tt)%5)
    gm=0.08+0.01*((2*zz+tt)%7)
    gh=0.03+0.005*(np.arange(T-1)%3)
    return np.broadcast_to(gp,(T-1,Z)).copy(),np.broadcast_to(gm,(T-1,Z)).copy(),gh


def load_hvfhv_tuning() -> tuple[list[tuple[str,np.ndarray,np.ndarray]], dict]:
    if not TUNING_HVFHV_PANEL.is_file():
        raise FileNotFoundError(TUNING_HVFHV_PANEL)
    daily=load_complete_daily_panel(TUNING_HVFHV_PANEL)
    data=[]
    for month,path in TUNING_HVFHV_FORECASTS.items():
        tbl=pq.read_table(path,columns=["origin","local_timestamp","zone_id","F2"])
        df=tbl.to_pandas()
        df["origin"]=pd.to_datetime(df["origin"]).dt.normalize()
        df["local_timestamp"]=pd.to_datetime(df["local_timestamp"])
        for origin,g in df.groupby("origin",sort=True):
            day=pd.Timestamp(origin).normalize()
            if not (pd.Timestamp(month+"-01")<=day<pd.Timestamp(month+"-01")+pd.offsets.MonthBegin(1)):
                raise RuntimeError(f"Unexpected origin {day} in {path}")
            w=g.pivot(index="local_timestamp",columns="zone_id",values="F2").reindex(index=sorted(g.local_timestamp.unique()),columns=stage_d.EXPECTED_ZONES)
            if w.shape!=(24,len(stage_d.EXPECTED_ZONES)) or w.isna().any().any() or day not in daily:
                raise RuntimeError(f"Incomplete HVFHV tuning forecast/panel day: {day}")
            data.append((day.date().isoformat(),w.to_numpy(float),daily[day]))
    data.sort(key=lambda q:q[0])
    if len(data)!=61:
        raise RuntimeError(f"Expected 61 HVFHV Tuning days, got {len(data)}")
    return data,{"service":"HVFHV","n_days":len(data),"panel":str(TUNING_HVFHV_PANEL),"forecast_sources":[str(x) for x in TUNING_HVFHV_FORECASTS.values()]}


def load_yellow_tuning() -> tuple[list[tuple[str,np.ndarray,np.ndarray]],dict]:
    """Build Yellow's May-Jun outcomes and R8 forecasts from Jan-Jun raw data only."""
    import pyarrow.parquet as pq_local
    zones=list(stage_d.EXPECTED_ZONES)
    daily_counts:dict[pd.Timestamp,np.ndarray]={}
    hours:dict[pd.Timestamp,set[int]]={}
    for month in range(1,7):
        path=YELLOW_RAW/f"yellow_tripdata_2026-{month:02d}.parquet"
        if not path.is_file():
            raise FileNotFoundError(path)
        df=pq_local.read_table(path,columns=["tpep_pickup_datetime","PULocationID"]).to_pandas()
        ts=pd.to_datetime(df["tpep_pickup_datetime"],errors="coerce")
        pu=pd.to_numeric(df["PULocationID"],errors="coerce")
        mask=ts.notna() & pu.notna() & pu.between(1,263)
        frame=pd.DataFrame({"day":ts[mask].dt.normalize(),"hour":ts[mask].dt.hour.astype(int),"zone":pu[mask].astype(int)})
        for (d,h,z),count in frame.groupby(["day","hour","zone"]).size().items():
            d=pd.Timestamp(d).normalize()
            daily_counts.setdefault(d,np.zeros((24,263),dtype=float))[int(h),int(z)-1]=float(count)
            hours.setdefault(d,set()).add(int(h))
    daily={d:a for d,a in daily_counts.items() if len(hours[d])==24}
    origins=[d for d in sorted(daily) if pd.Timestamp("2026-05-01")<=d<pd.Timestamp("2026-07-01")]
    if len(origins)!=61:
        raise RuntimeError(f"Expected 61 complete Yellow Tuning days, got {len(origins)}")
    out=[]
    for d in origins:
        key=d.date().isoformat()
        pit_daily={day:mat for day,mat in daily.items() if day<=d-pd.Timedelta(days=8)}
        forecast,meta=f2_r8_forecast(d,pit_daily,tuple(zones))
        if forecast is None:
            raise RuntimeError(f"Yellow F2-R8 unavailable for {key}: {meta}")
        w=np.asarray(forecast,dtype=float)
        if w.shape!=(24,263) or np.isnan(w).any():
            raise RuntimeError(f"Invalid Yellow R8 F2 forecast for {key}")
        out.append((key,w,daily[d]))
    return out,{"service":"Yellow","n_days":len(out),"raw_months_read":"2026-01..06 only","no Jul-Sep data read":True}


def run_panel(dataset: str, days: list[tuple[str,np.ndarray,np.ndarray]]) -> tuple[pd.DataFrame,pd.DataFrame]:
    daily_rows=[]
    for day_index,(date,w,y) in enumerate(days,1):
        T,Z=w.shape
        for K in (5,10,15):
            if K>=Z: raise ValueError("K must be below zone count")
            initial=np.zeros(Z,dtype=bool)
            initial[np.argsort(-w[0],kind="stable")[:K]]=True
            gp,gm,gh=cost_arrays(T,Z)
            for cap in (1,2,3):
                greedy=decision_certified.greedy(w,K,cap,initial=initial)
                bsw=int(decision_certified.churn(greedy))
                for mode in ("infinite","finite"):
                    budget=None if mode=="infinite" else bsw
                    mcf=None
                    mcf_time=np.nan
                    if mode=="infinite":
                        t0=time.perf_counter()
                        mcf=solve_dag_mcf(w,initial,cap,gp,gm,gh)
                        mcf_time=time.perf_counter()-t0
                    lp=solve_lp(w,initial,cap,gp,gm,gh,budget)
                    ip=solve_highs_milp(w,initial,cap,gp,gm,gh,budget,lexicographic=(mode=="infinite"))
                    mcf_ip_error=abs(mcf["objective"]-ip["objective"]) if mcf is not None else np.nan
                    lp_gap=lp["objective"]-ip["objective"]
                    if lp_gap < -COST_TOL:
                        raise RuntimeError(f"LP objective below certified IP objective by {-lp_gap}")
                    lp_gap=max(0.0,lp_gap)
                    frac=lp["fractional"]
                    tight=(budget is not None and int(ip["swaps"].sum())>=budget)
                    daily_rows.append({
                        "dataset":dataset,"date":date,"K":K,"c_swaps_per_hour":cap,"B_swaps_per_day":"inf" if budget is None else budget,"B_mode":mode,
                        "T_comp_wall_seconds_per_day":T_COMP_SECONDS,"g_opt_target":G_OPT_TOL,"g_opt_actual":ip["gap"],
                        "V_dag_mcf":mcf["objective"] if mcf is not None else np.nan,"V_lp":lp["objective"],"V_highs_milp":ip["objective"],
                        "abs_V_mcf_minus_milp":mcf_ip_error,"lp_gap_Vlp_minusVip":lp_gap,"lp_fractional_x":int(frac),
                        "B_sw_binding":int(tight) if budget is not None else np.nan,
                        "runtime_dag_seconds":mcf_time,"runtime_lp_seconds":lp["runtime"],"runtime_milp_seconds":ip["runtime"],
                        "root_gap_abs":lp_gap,"root_gap_pct":100.0*lp_gap/max(1.0,abs(ip["objective"])),"bb_nodes":ip["nodes"],
                        "dag_hub_swaps":mcf["hub_flow"] if mcf is not None else np.nan,"milp_swaps":int(ip["swaps"].sum()),"dag_self_swap_count":len(mcf["self_swaps"]) if mcf is not None else np.nan,
                    })
        print(f"{dataset}: processed {day_index}/{len(days)} Tuning days",flush=True)
    daily_df=pd.DataFrame(daily_rows)
    summaries=[]
    keys=["dataset","K","c_swaps_per_hour","B_mode"]
    for key,g in daily_df.groupby(keys,sort=True):
        row=dict(zip(keys,key)); row["n_days"]=len(g)
        for method in ("dag","lp","milp"):
            c=f"runtime_{method}_seconds"
            row[f"{method}_runtime_median_s"]=g[c].median()
            row[f"{method}_runtime_p95_s"]=g[c].quantile(.95)
            row[f"{method}_runtime_max_s"]=g[c].max()
        row["lp_gap_mean"]=g.lp_gap_Vlp_minusVip.mean()
        row["lp_gap_max"]=g.lp_gap_Vlp_minusVip.max()
        row["lp_fractional_days_pct"]=100*g.lp_fractional_x.mean()
        row["B_sw_binding_days_pct"]=100*g.B_sw_binding.mean() if g.B_sw_binding.notna().any() else np.nan
        row["root_gap_mean_abs"]=g.root_gap_abs.mean()
        row["root_gap_max_abs"]=g.root_gap_abs.max()
        row["root_gap_mean_pct"]=g.root_gap_pct.mean()
        row["root_gap_max_pct"]=g.root_gap_pct.max()
        row["bb_nodes_median"]=g.bb_nodes.median()
        row["bb_nodes_p95"]=g.bb_nodes.quantile(.95)
        row["bb_nodes_max"]=g.bb_nodes.max()
        row["max_abs_V_mcf_minus_milp"]=g.abs_V_mcf_minus_milp.max()
        row["dag_self_swap_days_pct"]=100*(g.dag_self_swap_count>0).mean()
        row["T_comp_wall_s_per_day"]=T_COMP_SECONDS
        row["g_opt_certification_tol"]=G_OPT_TOL
        summaries.append(row)
    return daily_df,pd.DataFrame(summaries)


def run_scalability() -> pd.DataFrame:
    rows=[]
    rng=np.random.default_rng(8122026)
    for Z in (40,80,160,263):
        for T in (12,24):
            K=min(10,Z-1); c=min(2,K)
            w=rng.gamma(shape=2.0,scale=5.0,size=(T,Z))
            init=np.zeros(Z,dtype=bool); init[:K]=True
            gp,gm,gh=cost_arrays(T,Z)
            t0=time.perf_counter(); dag=solve_dag_mcf(w,init,c,gp,gm,gh); td=time.perf_counter()-t0
            lp=solve_lp(w,init,c,gp,gm,gh,None)
            ip=solve_highs_milp(w,init,c,gp,gm,gh,None)
            rows.append({"input":"synthetic_tuning_scale_probe","Z":Z,"T_hours":T,"K":K,"c_swaps_per_hour":c,
                         "dag_runtime_s":td,"lp_runtime_s":lp["runtime"],"milp_runtime_s":ip["runtime"],
                         "abs_V_mcf_minus_milp":abs(dag["objective"]-ip["objective"]),"bb_nodes":ip["nodes"],"g_opt":ip["gap"]})
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True,exist_ok=True)
    manifests=[]; all_daily=[]; all_summaries=[]
    hv,hm=load_hvfhv_tuning(); manifests.append(hm)
    print(f"HVFHV inputs ready: {len(hv)} May-Jun Tuning days",flush=True)
    d,s=run_panel("HVFHV",hv); all_daily.append(d); all_summaries.append(s)
    try:
        yy,ym=load_yellow_tuning(); manifests.append(ym)
        print(f"Yellow inputs ready: {len(yy)} May-Jun Tuning days (Jan-Jun raw only)",flush=True)
        d,s=run_panel("Yellow",yy); all_daily.append(d); all_summaries.append(s)
    except (FileNotFoundError,RuntimeError) as exc:
        manifests.append({"service":"Yellow","status":"not_run","reason":str(exc)})
    pd.concat(all_daily,ignore_index=True).to_csv(OUT/"g1_mcf_lp_daily.csv",index=False)
    summary=pd.concat(all_summaries,ignore_index=True)
    summary.to_csv(OUT/"g1_mcf_lp_summary.csv",index=False)
    scale=run_scalability(); scale.to_csv(OUT/"g1_scalability.csv",index=False)
    (OUT/"input_manifest.json").write_text(json.dumps({"inputs":manifests,"T_comp_seconds_per_day":T_COMP_SECONDS,"T_comp_scope":"per solver call for one day/configuration; HiGHS MILP hard wall-clock cap","g_opt_tolerance":G_OPT_TOL,"switching_cost_design":"deterministic asymmetric positive gamma-plus/gamma-minus and nonnegative per-transition hub charge; SSP primary costs rounded to 1e-12 fixed-point units; structural audit only","finite_B_sw":"per-day Greedy Cap-c swap count under same forecast and initial set","benchmark_or_q3_2025_read":False},indent=2)+"\n")
    md=["# G1 Table 2 — Draft", "", "Structural solver comparison on Tuning only. No Benchmark/Q3/2025 data is read.", "",
        "| Dataset | K | c (swaps/hour) | B_sw mode (swaps/day) | DAG median/P95/max (s/day) | LP median/P95/max (s/day) | HiGHS MILP median/P95/max (s/day) | LP gap max | Root gap max (%) | Fractional LP days | B_sw tight days | B&B nodes median/max |", "|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for _,r in summary.iterrows():
        b="∞" if r.B_mode=="infinite" else "finite (Greedy budget)"
        dag_s=(f"{r.dag_runtime_median_s:.4g}/{r.dag_runtime_p95_s:.4g}/{r.dag_runtime_max_s:.4g}" if r.B_mode=="infinite" else "—")
        tight=(f"{r.B_sw_binding_days_pct:.2f}%" if pd.notna(r.B_sw_binding_days_pct) else "—")
        md.append(f"| {r.dataset} | {int(r.K)} | {int(r.c_swaps_per_hour)} | {b} | {dag_s} | {r.lp_runtime_median_s:.4g}/{r.lp_runtime_p95_s:.4g}/{r.lp_runtime_max_s:.4g} | {r.milp_runtime_median_s:.4g}/{r.milp_runtime_p95_s:.4g}/{r.milp_runtime_max_s:.4g} | {r.lp_gap_max:.6g} | {r.root_gap_max_pct:.6g} | {r.lp_fractional_days_pct:.2f}% | {tight} | {r.bb_nodes_median:.0f}/{r.bb_nodes_max:.0f} |")
    md += ["", "`B_sw` is a daily swap budget; `c` is per-hour swaps; `T_comp` is a 60-second wall-clock cap per solver call/day/configuration; `g_opt` is HiGHS relative MIP gap, certified at `≤1e-8` with objective/bound agreement `≤1e-8`; for the no-`B_sw` swap-count check a second HiGHS MILP preserves the primary optimum within `1e-8` and minimizes swaps. A timeout without certificate is an audit failure, not an accepted value.", "", "Exact DAG-MCF is guaranteed only without aggregate `B_sw` and without risk hinge. LP/MILP numerical comparison tolerance is `≤1e-8`; TU/integrality is an exact-arithmetic statement. Pure-LP gaps in finite-`B_sw` rows are formulation diagnostics, not evidence of NP-hardness.", "", "Switching charges in this structural table are fixed, asymmetric, nonnegative test coefficients (not tuned operational parameters). Finite `B_sw` equals the forecast-only Greedy Cap-c daily swap count for each instance. See `g1_mcf_lp_daily.csv` for day-level records and `g1_scalability.csv` for a synthetic size probe."]
    (ROOT/"chapters/05_conclusion_future_work/alternative_paper/v8/G1_TABLE2_DRAFT.md").write_text("\n".join(md)+"\n")
    print(f"G1 done: datasets={','.join(sorted(summary.dataset.unique()))}; rows={len(summary)} configs; daily_rows={sum(len(d) for d in all_daily)}")
    print(f"max |V_MCF-V_MILP|={summary.max_abs_V_mcf_minus_milp.max():.3g}; B_sw LP fractional={summary[summary.B_mode=='finite'].lp_fractional_days_pct.mean():.2f}% (unweighted mean across K,c groups)")
    print(f"T_comp={T_COMP_SECONDS:g}s/solve; g_opt target={G_OPT_TOL:g}; outputs={OUT}")


if __name__ == "__main__":
    main()
