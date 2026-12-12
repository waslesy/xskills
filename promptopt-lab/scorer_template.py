"""Plug your real evaluation service in here; no scoring system is assumed."""

def evaluate(prompt: str, bits: tuple[int, ...]):
    # This function is called once for each new candidate, with a rendered prompt.
    # Return float quality in [0,1], OR {'quality': 0.85, 'cost': 750}.
    # 'cost' should be an actual measured token count if used for Token optimization.
    raise NotImplementedError('Connect your own scoring/evaluation function here')
