"""Scenarios: 1 concrete case of a task, made reproducibly from a seed.

A family generator is a plain function  gen(rng, index) -> (params, resolvable)
  rng        random.Random seeded with seed_for(env, split, family, index, salt)
  index      the episode number within the family
  params     JSON-safe dict, passed to twin.reset(params, twin_seed)
  resolvable True if the observations can settle the case, False if the right move is to hold
"""

import hashlib
import random
from dataclasses import dataclass, field

SPLITS = ("ordinary", "heldout")


def seed_for(env, split, family, index, salt=""):
    text = "%s|%s|%s|%s|%s" % (env, split, family, index, salt)
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], 16)


@dataclass
class Scenario:
    env: str
    split: str
    family: str
    index: int
    params: dict = field(default_factory=dict)
    resolvable: bool = True
    salt: str = ""
    seed: int = 0

    def twin_seed(self):
        """The seed the twin gets. Different from the generator's seed, so draws do not repeat."""
        return (self.seed + 1) % (2 ** 64)


def make_scenario(env, split, family, index, salt=""):
    """Build scenario (split, family, index) of an env instance."""
    if split not in SPLITS:
        raise ValueError("unknown split %r; splits are %s" % (split, ", ".join(SPLITS)))
    gens = env.families.get(split, {})
    if family not in gens:
        raise ValueError("env %r has no family %r in split %r" % (env.id, family, split))
    seed = seed_for(env.id, split, family, index, salt)
    made = gens[family](random.Random(seed), index)
    if not (isinstance(made, tuple) and len(made) == 2 and isinstance(made[0], dict)):
        raise TypeError("family %r must return (params: dict, resolvable: bool)" % family)
    params, resolvable = made
    return Scenario(env.id, split, family, int(index), dict(params), bool(resolvable), salt, seed)
