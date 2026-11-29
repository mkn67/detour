"""Exhaustive reference for tiny synthetic schedules, never for production scale."""
import itertools
import numpy as np

def tail(values, weights, alpha, upper=False):
    v=np.asarray(values,float);p=np.asarray(weights,float)
    if v.ndim!=1 or p.shape!=v.shape or not np.isfinite(v).all() or not np.isfinite(p).all() or (p<0).any() or not np.isclose(p.sum(),1) or not 0<alpha<=1: raise ValueError('invalid tail distribution')
    order=np.argsort(v);order=order[::-1] if upper else order
    remaining=float(alpha);total=0.0
    for i in order:
        take=min(remaining,float(p[i]));total+=take*v[i];remaining-=take
        if remaining<=1e-12: break
    return total/alpha

def enumerate_schedules(zones, horizon, k, initial, cap, budget):
    initial=frozenset(initial)
    if not 1<=k<=zones or horizon<1 or len(initial)!=k or any(z<0 or z>=zones for z in initial) or not 0<=cap<=k or budget<0:raise ValueError('invalid constraints')
    sets=[frozenset(x) for x in itertools.combinations(range(zones),k)]
    def walk(path,used):
        if len(path)==horizon:
            yield tuple(path);return
        for nxt in sets:
            add=len(nxt-path[-1])
            if add<=cap and used+add<=budget:yield from walk(path+[nxt],used+add)
    return list(walk([initial],0))

def analyze(scenarios,weights,k,initial,cap,budget,alpha,lam):
    a=np.asarray(scenarios,float);p=np.asarray(weights,float)
    if a.ndim!=3 or not np.isfinite(a).all() or (a<0).any() or (a.sum(axis=(1,2))<=0).any() or not 0<=lam<=1:raise ValueError('invalid scenarios')
    tail(np.zeros(len(a)),p,alpha)
    schedules=enumerate_schedules(a.shape[2],a.shape[1],k,initial,cap,budget)
    coverage=np.array([[sum(a[s,t,list(z)].sum() for t,z in enumerate(path))/a[s].sum() for s in range(len(a))] for path in schedules])
    oracles=coverage.max(axis=0);regret=oracles-coverage
    expected=coverage@p; exp_regret=regret@p
    coverage_obj=np.array([(1-lam)*expected[i]+lam*tail(c,p,alpha) for i,c in enumerate(coverage)])
    regret_obj=np.array([(1-lam)*exp_regret[i]+lam*tail(r,p,alpha,True) for i,r in enumerate(regret)])
    return {'schedules':schedules,'coverage':coverage,'oracle':oracles,'expected_coverage':expected,'expected_regret':exp_regret,'coverage_objective':coverage_obj,'regret_objective':regret_obj}
