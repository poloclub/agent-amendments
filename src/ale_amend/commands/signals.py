"""Extract per-run signal tables from run directories (Hydra: conf/signals.yaml)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from . import hydra_entry


def extract(cfg) -> dict:
    from hydra.utils import instantiate

    from ..signals import Attempt, SignalStore

    attempts = sorted({a.path: a for root in cfg.roots for a in Attempt.find(Path(root))}.values(),
                      key=lambda a: str(a.path))
    store = SignalStore(Path(cfg.out))
    counts = {}
    for spec in cfg.signals.extractors:
        ex = instantiate(spec, **({"manifest_dir": cfg.out} if spec._target_.endswith("ProvenanceSignal") else {}))
        rows = ex.rows(attempts)
        path = store.write(ex, rows)
        counts[ex.name] = len(rows)
        print(f"{ex.name:16s} {len(rows):5d} rows -> {path}")
        if ex.name == "compaction":
            causes = Counter(r.get("cause") for r in rows if r.get("cause"))
            print("                 causes (timeouts and zeros):", dict(sorted(causes.items())))
            if cfg.review_sample:
                from ..signals.compaction import review_sample
                sample = review_sample(rows, per_cause=int(cfg.review_sample))

                class _Review(type(ex)):
                    name = "compaction_review"
                    fields = (*type(ex).fields, "hand_verdict", "hand_note")
                store.write(_Review(), sample)
    print(f"{len(attempts)} attempts")
    return counts


def main(argv: list[str]) -> int:
    return hydra_entry("signals", extract, argv)
