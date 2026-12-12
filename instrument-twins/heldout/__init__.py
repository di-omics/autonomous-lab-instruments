"""Held-out failure families: heldout/K.py for the env with id K. See core/README.md, section 10.

envs/ is frozen once its scripted policies are committed; held-out families are written later,
here, by someone who did not write the policy, so the git history shows that no policy changed
after the held-out cases existed. Each module defines FAMILIES and MOTIVATION and may define
judge hooks (core/heldout.py lists them).

SYNTHETIC. Hardware validation: pending.
"""
