#!/usr/bin/env python3
"""Prompt optimization laboratory: binary modules, finite-budget black-box search.

No external model API is called. Benchmark oracles are deterministic and synthetic.
A real scorer can be provided as a Python file with evaluate(prompt, bits).
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, dataclass
import importlib.util
import itertools
import json
import math
from pathlib import Path
import random
from typing import Callable, Sequence

State = tuple[int, ...]


@dataclass(frozen=True)
class Score:
    quality: float
    cost: float | None = None


class BudgetExhausted(Exception):
    pass


class Oracle:
    """Memoized deterministic oracle. Only cache misses consume a scoring call."""

    def __init__(self, n: int, scorer: Callable[[State], Score | float | dict],
                 budget: int, cost_weight: float = 0.0):
        if n < 1 or budget < 1 or cost_weight < 0:
            raise ValueError('n and budget must be positive; cost_weight cannot be negative')
        self.n, self.scorer, self.budget = n, scorer, budget
        self.cost_weight = cost_weight
        self.cache: dict[State, Score] = {}
        self.history: list[dict] = []
        self.best_state: State | None = None
        self.best_utility = -math.inf

    @property
    def calls(self) -> int:
        return len(self.cache)

    def utility(self, score: Score) -> float:
        if self.cost_weight and score.cost is None:
            raise ValueError('A scorer must return cost when --cost-weight is used')
        return score.quality - self.cost_weight * (score.cost or 0.0)

    def get(self, state: State) -> float:
        if len(state) != self.n or any(x not in (0, 1) for x in state):
            raise ValueError('invalid binary module state')
        if state not in self.cache:
            if self.calls >= self.budget:
                raise BudgetExhausted
            raw = self.scorer(state)
            if isinstance(raw, Score):
                score = raw
            elif isinstance(raw, dict):
                score = Score(float(raw['quality']), None if raw.get('cost') is None else float(raw['cost']))
            else:
                score = Score(float(raw))
            if not (math.isfinite(score.quality) and 0 <= score.quality <= 1):
                raise ValueError('quality must be finite in [0, 1]')
            if score.cost is not None and (not math.isfinite(score.cost) or score.cost < 0):
                raise ValueError('cost must be finite and nonnegative')
            utility = self.utility(score)
            self.cache[state] = score
            if utility > self.best_utility + 1e-12:
                self.best_utility, self.best_state = utility, state
            assert self.best_state is not None
            self.history.append({
                'call': self.calls, 'bits': ''.join(map(str, state)),
                'quality': score.quality, 'cost': score.cost,
                'utility': utility, 'best_utility': self.best_utility,
                'best_bits': ''.join(map(str, self.best_state)),
            })
        return self.utility(self.cache[state])


def flip(state: State, indices: Sequence[int]) -> State:
    v = list(state)
    for i in indices:
        v[i] = 1 - v[i]
    return tuple(v)


def greedy(oracle: Oracle, initial: State, rng: random.Random, **_):
    """Best-improvement one-bit neighborhood (steepest discrete ascent)."""
    cur = initial
    oracle.get(cur)
    while oracle.calls < oracle.budget:
        value = oracle.get(cur)
        best, best_value = cur, value
        choices = list(range(oracle.n))
        rng.shuffle(choices)
        for i in choices:
            try:
                cand = flip(cur, (i,))
                v = oracle.get(cand)
                if v > best_value + 1e-12:
                    best, best_value = cand, v
            except BudgetExhausted:
                break
        if best == cur:
            break
        cur = best


def coordinate(oracle: Oracle, initial: State, rng: random.Random, **_):
    """Cyclic first-improvement one-bit coordinate ascent."""
    cur = initial
    oracle.get(cur)
    order = list(range(oracle.n))
    rng.shuffle(order)
    while oracle.calls < oracle.budget:
        improved = False
        for i in order:
            try:
                cand = flip(cur, (i,))
                if oracle.get(cand) > oracle.get(cur) + 1e-12:
                    cur, improved = cand, True
                    break
            except BudgetExhausted:
                break
        if not improved:
            break


def joint(oracle: Oracle, initial: State, rng: random.Random, k: int = 2, **_):
    """Best improvement over all Hamming neighbors of radius <= k."""
    cur = initial
    oracle.get(cur)
    k = max(1, min(k, oracle.n))
    while oracle.calls < oracle.budget:
        best, best_value = cur, oracle.get(cur)
        moves = [indices for r in range(1, k + 1)
                 for indices in itertools.combinations(range(oracle.n), r)]
        rng.shuffle(moves)
        for indices in moves:
            try:
                cand = flip(cur, indices)
                v = oracle.get(cand)
                if v > best_value + 1e-12:
                    best, best_value = cand, v
            except BudgetExhausted:
                break
        if best == cur:
            break
        cur = best


def probgrad(oracle: Oracle, initial: State, rng: random.Random,
             lr: float = 1.5, exploration: float = 0.12, **_):
    """Stochastic paired-gradient ascent for F(p) = E[Q(M)], M_i ~ Bernoulli(p_i).

    Conditional Q(1,M_-i)-Q(0,M_-i) is an unbiased estimate of dF/dp_i.
    All evaluated states (including gradient probes) count toward the budget.
    """
    oracle.get(initial)
    n = oracle.n
    p = [1 - exploration if bit else exploration for bit in initial]
    stagnant = 0
    limit = max(100, oracle.budget * 12)
    for t in range(limit):
        if oracle.calls >= oracle.budget:
            break
        before = oracle.calls
        i = t % n
        sample = tuple(int(rng.random() < prob) for prob in p)
        sample0, sample1 = list(sample), list(sample)
        sample0[i], sample1[i] = 0, 1
        try:
            q0 = oracle.get(tuple(sample0))
            q1 = oracle.get(tuple(sample1))
            p[i] = max(exploration, min(1-exploration, p[i] + lr * (q1-q0)))
            if oracle.calls < oracle.budget:
                candidate = tuple(int(rng.random() < prob) for prob in p)
                oracle.get(candidate)
        except BudgetExhausted:
            break
        stagnant = stagnant + 1 if before == oracle.calls else 0
        if stagnant > n * 15:
            break


def anneal(oracle: Oracle, initial: State, rng: random.Random,
           k: int = 2, temp: float = 0.12, **_):
    """Optional annealing baseline; temperature cools with proposals."""
    cur = initial
    value = oracle.get(cur)
    max_attempts = max(100, oracle.budget * 15)
    stalled = 0
    for t in range(max_attempts):
        if oracle.calls >= oracle.budget:
            break
        before = oracle.calls
        radius = rng.randint(1, min(k, oracle.n))
        cand = flip(cur, rng.sample(range(oracle.n), radius))
        try:
            v = oracle.get(cand)
        except BudgetExhausted:
            break
        temperature = max(0.005, temp * (1 - t/max_attempts))
        if v >= value or rng.random() < math.exp((v-value)/temperature):
            cur, value = cand, v
        stalled = stalled+1 if oracle.calls == before else 0
        if stalled > oracle.n * 30:
            break


ALGORITHMS = {
    'greedy': greedy,
    'coordinate': coordinate,
    'joint': joint,
    'probgrad': probgrad,
    'anneal': anneal,
}


def make_landscape(name: str, n: int, seed: int = 26) -> Callable[[State], float]:
    """Known deterministic toy surfaces; synthetic quality only."""
    if n < 3:
        raise ValueError('benchmark n must be >= 3')
    if name == 'additive':
        weights = [(.055 if i % 3 == 0 else -.045 if i % 3 == 1 else .035)
                   for i in range(n)]
        return lambda m: max(0.0, min(1.0, 0.48+sum(w*x for w,x in zip(weights,m))))
    if name == 'synergy':
        return lambda m: max(0.0, min(1.0, 0.55-.055*(m[0]+m[1])
                            +.38*m[0]*m[1]-.015*sum(m[2:])))
    if name == 'conflict':
        return lambda m: max(0.0, min(1.0, 0.40+.065*sum(m)
                            -.16*sum(m[i]*m[i+1] for i in range(0,n-1,2))))
    if name == 'rugged':
        rng = random.Random(seed)
        tables = [[rng.uniform(.05,.95) for _ in range(8)] for _ in range(n)]
        def rugged(m: State) -> float:
            return sum(tables[i][m[i]*4+m[(i+1)%n]*2+m[(i+2)%n]]
                       for i in range(n))/n
        return rugged
    raise ValueError(f'unknown landscape: {name}')


def exact_optimum(n: int, scorer: Callable[[State], float]) -> tuple[State,float]:
    """Exhaustive ground truth ONLY for toy landscapes, not charged to algorithms."""
    if n > 18:
        raise ValueError('exact synthetic ground truth limited to n <= 18')
    return max(((bits,scorer(bits)) for bits in itertools.product((0,1),repeat=n)),
               key=lambda x:x[1])


def curve(oracle: Oracle) -> list[float]:
    if not oracle.history:
        return []
    result = [float(row['best_utility']) for row in oracle.history]
    return result + [result[-1]] * (oracle.budget-len(result))


def _save_history(path: Path, oracle: Oracle):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['call','bits','quality','cost','utility','best_utility','best_bits'])
        writer.writeheader()
        writer.writerows(oracle.history)


def benchmark(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    landscapes = ['additive','synergy','conflict','rugged']
    names = args.algorithms.split(',')
    if any(name not in ALGORITHMS for name in names):
        raise ValueError('unknown algorithm name')
    rows, curves = [], {}
    for landscape in landscapes:
        scorer = make_landscape(landscape,args.n,seed=args.landscape_seed)
        true_bits,true_q = exact_optimum(args.n,scorer)
        grouped = {name: [] for name in names}
        for rep in range(args.trials):
            start_rng = random.Random(10000+rep)
            # Start all methods at the SAME state for a given trial.
            # The synergy scenario starts at all-zero to test escaping a strict 1-flip local optimum.
            initial = ((0,)*args.n if landscape=='synergy'
                       else tuple(start_rng.randrange(2) for _ in range(args.n)))
            for name in names:
                oracle = Oracle(args.n,scorer,args.budget)
                ALGORITHMS[name](oracle,initial,random.Random(20000+rep),k=args.k,lr=args.lr)
                grouped[name].append(curve(oracle))
                rows.append({'landscape':landscape,'algorithm':name,'trial':rep,
                             'initial':''.join(map(str,initial)),
                             'best_bits':''.join(map(str,oracle.best_state)),
                             'best_quality':round(oracle.best_utility,8),
                             'optimum_quality':round(true_q,8),
                             'regret':round(true_q-oracle.best_utility,8),
                             'success':int(abs(true_q-oracle.best_utility)<1e-9),
                             'calls_used':oracle.calls,'budget':args.budget})
        for name in names:
            curves[(landscape,name)] = [sum(run[t] for run in grouped[name])/len(grouped[name])
                                        for t in range(args.budget)]

    with (out/'benchmark_trials.csv').open('w',encoding='utf-8',newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (out/'benchmark_curves.csv').open('w',encoding='utf-8',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['landscape','algorithm','calls','mean_best_quality'])
        for (landscape,name), arr in curves.items():
            for t,v in enumerate(arr,1):
                writer.writerow([landscape,name,t,round(v,8)])
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        for landscape in landscapes:
            fig,ax = plt.subplots(figsize=(7.8,4.8))
            for name in names:
                ax.plot(range(1,args.budget+1),curves[(landscape,name)],label=name,linewidth=1.8)
            ax.set(xlabel='Unique quality evaluations (budget)',ylabel='Mean best quality',
                   title=f'{landscape}: n={args.n}, {args.trials} matched starts')
            ax.grid(alpha=.25)
            ax.legend(fontsize=9)
            fig.tight_layout()
            fig.savefig(out/f'{landscape}.png',dpi=170)
            plt.close(fig)
    except ImportError:
        print('matplotlib not installed: CSV results saved without charts')
    print('Synthetic results (mean regret, success rate, mean calls; matched initial states):')
    for landscape in landscapes:
        print(f'\n{landscape}:')
        for name in names:
            rs = [r for r in rows if r['landscape']==landscape and r['algorithm']==name]
            print(f'  {name:<11} regret={sum(r["regret"] for r in rs)/len(rs):.4f}  '
                  f'success={sum(r["success"] for r in rs)/len(rs):.1%}  '
                  f'calls={sum(r["calls_used"] for r in rs)/len(rs):.1f}')
    print(f'\nSaved to {out.resolve()}')


def render_prompt(config: dict, bits: State) -> str:
    modules = config['modules']
    if len(bits)!=len(modules):
        raise ValueError('state length does not match modules')
    separator = config.get('separator','\n\n')
    chunks = [config.get('base','')]
    chunks.extend(item['text'] for bit,item in zip(bits,modules) if bit)
    return separator.join(c for c in chunks if c)


def load_scorer(path: Path):
    spec = importlib.util.spec_from_file_location('user_prompt_scorer',path)
    if spec is None or spec.loader is None:
        raise ValueError(f'Cannot load scorer: {path}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn = getattr(module,'evaluate',None)
    if not callable(fn):
        raise ValueError('Scorer file must define evaluate(prompt, bits)')
    return fn


def optimize(args):
    config = json.loads(Path(args.config).read_text(encoding='utf-8'))
    modules = config['modules']
    n = len(modules)
    if n == 0:
        raise ValueError('config needs at least one binary module')
    initial = tuple(int(x) for x in config.get('initial',[0]*n))
    if len(initial) != n or any(x not in (0,1) for x in initial):
        raise ValueError('initial state must be binary with n elements')
    real_scorer = load_scorer(Path(args.scorer))
    scorer = lambda bits: real_scorer(render_prompt(config,bits),bits)
    oracle = Oracle(n,scorer,args.budget,cost_weight=args.cost_weight)
    ALGORITHMS[args.algorithm](oracle,initial,random.Random(args.seed),k=args.k,lr=args.lr)
    out = Path(args.out)
    out.mkdir(parents=True,exist_ok=True)
    assert oracle.best_state is not None
    best_bits = oracle.best_state
    (out/'best_prompt.txt').write_text(render_prompt(config,best_bits),encoding='utf-8')
    _save_history(out/'evaluations.csv',oracle)
    result = {
        'algorithm':args.algorithm,'budget':args.budget,'scoring_calls':oracle.calls,
        'best_bits':list(best_bits),'best_modules':[
            m.get('name',str(i)) for i,(m,bit) in enumerate(zip(modules,best_bits)) if bit],
        'quality':oracle.cache[best_bits].quality,
        'cost':oracle.cache[best_bits].cost,
        'utility':oracle.best_utility,
        'cost_weight':args.cost_weight,
    }
    (out/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print(f'Best prompt: {(out/"best_prompt.txt").resolve()}')


def main():
    parser = argparse.ArgumentParser(description='Discrete black-box Prompt optimization lab')
    sub = parser.add_subparsers(dest='command',required=True)
    a = sub.add_parser('benchmark',help='Compare algorithms on known synthetic landscapes')
    a.add_argument('--n',type=int,default=8)
    a.add_argument('--budget',type=int,default=60)
    a.add_argument('--trials',type=int,default=20)
    a.add_argument('--k',type=int,default=2)
    a.add_argument('--lr',type=float,default=1.5)
    a.add_argument('--landscape-seed',type=int,default=26)
    a.add_argument('--algorithms',default='greedy,coordinate,joint,probgrad,anneal')
    a.add_argument('--out',default='benchmark_out')
    a.set_defaults(func=benchmark)
    b = sub.add_parser('optimize',help='Optimize actual editable prompt modules with user scorer')
    b.add_argument('--config', type=Path)
    scoring = b.add_mutually_exclusive_group(required=True)
    scoring.add_argument('--scorer', type=Path)
    scoring.add_argument('--demo', action='store_true', help='Use the bundled sample scorer and configuration')
    b.add_argument('--algorithm',choices=list(ALGORITHMS),default='joint')
    b.add_argument('--budget',type=int,default=40)
    b.add_argument('--k',type=int,default=2)
    b.add_argument('--lr',type=float,default=1.5)
    b.add_argument('--seed',type=int,default=42)
    b.add_argument('--cost-weight',type=float,default=0.0,
                   help='Utility = quality - cost_weight * cost; scorer must return cost')
    b.add_argument('--out',default='optimized_out')
    b.set_defaults(func=optimize)
    args = parser.parse_args()
    if args.command == 'optimize':
        if args.demo:
            package_dir = Path(__file__).resolve().parent
            args.scorer = package_dir / 'sample_scorer.py'
            if args.config is None:
                args.config = package_dir / 'prompt_config.json'
        elif args.config is None:
            b.error('--config is required with --scorer')
    if hasattr(args,'trials') and args.trials<1:
        parser.error('--trials must be >= 1')
    if args.budget < 1:
        parser.error('--budget must be >= 1')
    if args.k < 1:
        parser.error('--k must be >= 1')
    args.func(args)


if __name__=='__main__':
    main()
