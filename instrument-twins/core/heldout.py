"""Held-out families that live outside envs/.

envs/ is frozen once the scripted policies are committed, so held-out failure families get their
own home: the top-level package heldout/. For the env with id K, heldout/K.py may define

  FAMILIES    {family: gen}, gen(rng, index) -> (params, resolvable), as for ordinary families
  MOTIVATION  {family: {"what": "<1 sentence>", "source": "<URL, or the words modelling choice>"}}
              required for every family in FAMILIES
  judge hooks module-level functions named like the env's judge methods, taking the env first:
                success(env, hidden)                  report_problems(env, hidden, report)
                harmful(env, hidden)                  hold_justified(env, scenario, hidden)
                final_harm(env, hidden, how)          (judge version 2, every env)
              and, only for an env that has the method:
                report_harm(env, hidden, report)      (bmg_clariostar)
                _final_harm(env, hidden, reporting)   (vacuubrand_cvc3000)
              A hook replaces the env's own method only while a scenario of one of these
              families is played. To extend rather than replace, call the env's own method:
              type(env).report_problems(env, hidden, report).

InstrumentEnv.__init__ calls load(env); the families become env.families["heldout"]. It is an
error (HeldoutError) if envs/K.py also lists heldout families.

SYNTHETIC. Hardware validation: pending.
"""

import importlib
import inspect

PACKAGE = "heldout"
BASE_HOOKS = ("success", "report_problems", "harmful", "hold_justified", "final_harm")
# Judge methods that some envs add on top of the base ones; a module may define these only
# for an env that has the method.
SLICE_HOOKS = ("report_harm", "_final_harm")
JUDGE_HOOKS = BASE_HOOKS + SLICE_HOOKS
MOTIVATION_KEYS = ("what", "source")
SOURCE_WORDS = "modelling choice"


class HeldoutError(Exception):
    """A heldout/K.py module that breaks the rules above."""


class Heldout:
    """What heldout/K.py contributes to 1 env."""

    def __init__(self, module, families, motivation, hooks):
        self.module = module
        self.path = "%s/%s.py" % (PACKAGE, module.__name__.rsplit(".", 1)[-1])
        self.families = families        # {family: gen}, in the order the module lists them
        self.motivation = motivation    # {family: {"what", "source"}}
        self.hooks = hooks              # {hook name: function(env, ...)}


def find_module(env_id, package=PACKAGE):
    """Import package.env_id, or return None if the package or that module does not exist.
    Any other import failure (a syntax error, a missing import inside the module) is raised."""
    name = "%s.%s" % (package, env_id)
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as err:
        if err.name in (package, name):
            return None
        raise


def _is_ascii_text(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        value.encode("ascii")
    except UnicodeEncodeError:
        return False
    return True


def _positional_count(function):
    params = inspect.signature(function).parameters.values()
    kinds = (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    return sum(1 for p in params if p.kind in kinds)


def check(env, module):
    """Validate module against env and return a Heldout. Raises HeldoutError."""
    where = "%s/%s.py" % (PACKAGE, env.id)
    families = getattr(module, "FAMILIES", None)
    if not isinstance(families, dict):
        raise HeldoutError("%s must define FAMILIES = {family: gen}" % where)
    own = type(env).families.get("heldout") or {}
    if own:
        raise HeldoutError("env %s lists heldout families in envs/%s.py (%s) and %s exists; "
                           "held-out families belong in %s only" % (
                               env.id, env.id, ", ".join(own), where, where))
    ordinary = type(env).families.get("ordinary") or {}
    for name, gen in families.items():
        if not isinstance(name, str) or not name:
            raise HeldoutError("%s: family names must be non-empty strings, got %r" % (where, name))
        if not callable(gen):
            raise HeldoutError("%s: family %r is not a function gen(rng, index)" % (where, name))
        if name in ordinary:
            raise HeldoutError("%s: family %r is also an ordinary family of env %s" % (where, name, env.id))

    motivation = getattr(module, "MOTIVATION", None)
    if not isinstance(motivation, dict):
        raise HeldoutError("%s must define MOTIVATION = {family: {\"what\": ..., \"source\": ...}}" % where)
    missing = [f for f in families if f not in motivation]
    if missing:
        raise HeldoutError("%s: MOTIVATION is missing for family %s" % (where, ", ".join(missing)))
    extra = [f for f in motivation if f not in families]
    if extra:
        raise HeldoutError("%s: MOTIVATION names %s, not in FAMILIES" % (where, ", ".join(map(str, extra))))
    clean = {}
    for name in families:
        entry = motivation[name]
        if not isinstance(entry, dict) or sorted(entry) != sorted(MOTIVATION_KEYS):
            raise HeldoutError("%s: MOTIVATION[%r] must be {\"what\": ..., \"source\": ...}" % (where, name))
        for key in MOTIVATION_KEYS:
            if not _is_ascii_text(entry[key]):
                raise HeldoutError("%s: MOTIVATION[%r][%r] must be non-empty ASCII text" % (where, name, key))
        source = entry["source"].strip()
        if not (source.startswith("https://") or source.startswith("http://") or source == SOURCE_WORDS):
            raise HeldoutError("%s: MOTIVATION[%r][\"source\"] must be a URL or the words %r" % (
                where, name, SOURCE_WORDS))
        clean[name] = {"what": entry["what"].strip(), "source": source}

    hooks = {}
    for hook in JUDGE_HOOKS:
        function = getattr(module, hook, None)
        if function is None:
            continue
        if not inspect.isfunction(function):
            raise HeldoutError("%s: %s must be a function taking the env first" % (where, hook))
        method = getattr(type(env), hook, None)
        if method is None or not callable(method):
            raise HeldoutError("%s defines %s, but env %s has no judge method of that name" % (
                where, hook, env.id))
        want = _positional_count(method)  # self counts as the env
        got = _positional_count(function)
        if want != got:
            raise HeldoutError("%s: %s takes %d arguments; the env's %s takes %d with self "
                               "(the hook takes the env in place of self)" % (where, hook, got, hook, want))
        hooks[hook] = function
    return Heldout(module, dict(families), clean, hooks)


def load(env, package=PACKAGE):
    """The Heldout of env (from package/<env.id>.py), or None if there is no such module."""
    if not env.id:
        return None
    module = find_module(env.id, package)
    if module is None:
        return None
    return check(env, module)
