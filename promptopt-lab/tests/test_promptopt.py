import math
import random
import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from promptopt import (Oracle,Score,greedy,coordinate,joint,probgrad,anneal,
                       make_landscape,render_prompt,exact_optimum)


class TestPromptOpt(unittest.TestCase):
    def test_initial_counts(self):
        oracle=Oracle(2,lambda m: .3,1)
        self.assertEqual(oracle.get((0,0)),.3)
        self.assertEqual(oracle.get((0,0)),.3)
        self.assertEqual(oracle.calls,1)

    def test_budget(self):
        from promptopt import BudgetExhausted
        o=Oracle(2,lambda m:.3,1)
        o.get((0,0))
        with self.assertRaises(BudgetExhausted): o.get((0,1))

    def test_synergy_local_optimum(self):
        def q(m):return .6-.05*(m[0]+m[1])+.4*m[0]*m[1]
        g=Oracle(2,q,4);greedy(g,(0,0),random.Random(1))
        self.assertEqual(g.best_state,(0,0))
        j=Oracle(2,q,4);joint(j,(0,0),random.Random(1),k=2)
        self.assertEqual(j.best_state,(1,1))
        self.assertAlmostEqual(j.best_utility,.9)

    def test_interaction(self):
        q=lambda m:.7-.05*m[0]-.04*m[1]+.34*m[0]*m[1]
        I=q((1,1))-q((1,0))-q((0,1))+q((0,0))
        self.assertAlmostEqual(I,.34)

    def test_multilinear_derivative(self):
        q=lambda m:.7-.05*m[0]-.04*m[1]+.34*m[0]*m[1]
        v=.47
        F=lambda u: (1-u)*(1-v)*q((0,0))+u*(1-v)*q((1,0))+(1-u)*v*q((0,1))+u*v*q((1,1))
        derivative=(F(.3+1e-6)-F(.3-1e-6))/(2e-6)
        self.assertAlmostEqual(derivative,-.05+.34*v,places=6)

    def test_algorithms_finite_budget(self):
        q=make_landscape('rugged',6)
        for fn in [greedy,coordinate,joint,probgrad,anneal]:
            o=Oracle(6,q,25)
            fn(o,(0,)*6,random.Random(0))
            self.assertLessEqual(o.calls,25)
            self.assertEqual(len(o.history),o.calls)
            self.assertEqual(o.best_utility,max(z['utility'] for z in o.history))
            self.assertTrue(all(a['best_utility']<=b['best_utility']+1e-10
                                for a,b in zip(o.history,o.history[1:])))

    def test_cost_tradeoff(self):
        def q(m):return Score(.8,100 if m[0]==0 else 70)
        o=Oracle(1,q,2,cost_weight=.001)
        o.get((0,));o.get((1,))
        self.assertEqual(o.best_state,(1,))

    def test_prompt_render(self):
        c={'base':'基础','modules':[{'text':'甲'},{'text':'乙'}]}
        self.assertEqual(render_prompt(c,(1,0)),'基础\n\n甲')

    def test_landscape_exact(self):
        for kind in ['additive','synergy','conflict','rugged']:
            q=make_landscape(kind,6)
            s,val=exact_optimum(6,q)
            self.assertEqual(len(s),6)
            self.assertTrue(0<=val<=1)

if __name__=='__main__':unittest.main()
