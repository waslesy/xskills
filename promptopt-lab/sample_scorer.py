"""Demonstration only: scores are fabricated for interface testing.

Replace this file with your verified scoring system when testing real prompts.
Return a quality value in [0,1], optionally with a *measured* token cost:

    def evaluate(prompt: str, bits: tuple[int, ...]):
        quality = your_evaluator(prompt)
        cost = your_tokenizer(prompt)
        return {'quality': quality, 'cost': cost}
"""

def evaluate(prompt: str, bits: tuple[int, ...]):
    # Purely synthetic quality; not based on any LLM or human assessment.
    m = bits
    quality = (0.57 + 0.055*m[0] - 0.02*m[1] + 0.035*m[2]
               + 0.03*m[3] - 0.015*m[4] + 0.025*m[5]
               + 0.12*m[0]*m[2] - 0.08*m[1]*m[4])
    # Character count is NOT a token count. Cost is left unspecified.
    return {'quality': max(0, min(1, quality))}
