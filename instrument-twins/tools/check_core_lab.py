"""Offline replay or one inspectable example. Uses only the standard library."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core_lab import CASES, PROFILES
from core_lab.bench import RECEIPT, encoded, run, trial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", help="Profile ID in core_lab/models.tsv")
    parser.add_argument("--case", choices=CASES)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if args.profile:
        if args.profile not in PROFILES:
            parser.error("Unknown profile")
        if args.seed is not None and not 0 <= args.seed < 2**31:
            parser.error("Expected a nonnegative 31-bit seed")
        result = trial(args.profile, args.case or "reference", args.seed or 0)
        print(encoded({"label": "SYNTHETIC", **result}).decode().rstrip())
        return
    if args.case or args.seed is not None:
        parser.error("Provide --profile for a single case")
    summary = run()
    if encoded(summary) != RECEIPT.read_bytes():
        raise SystemExit("Replayed results differ from the published receipt")
    print(encoded(summary).decode().rstrip())


if __name__ == "__main__":
    main()
