# 10-climbstat – sealed holdout and error bars for any eval

One stdlib Python file (`climbstat.py`, about 200 lines, no dependencies). It answers two questions every hill-climb or model comparison should answer before claiming a win:

1. **Was the result measured on cases the tuning never saw?** `seal` splits cases by a hash of each case id. Adding cases never moves old ones. `open` checks the sealed file's SHA-256, refuses a second read (exit 4), and logs every opening.
2. **Is the change bigger than the noise?** `ci` gives a bootstrap 95 % interval. `compare` runs a paired bootstrap over the same case ids and returns `gain`, `noise` or `loss`. The seed is fixed, so the same input always gives the same interval.

The rule comes from how public leaderboards keep trust: a model is scored the first time it meets the prompts, and scores carry ± intervals.

## Run

```bash
python3 -m unittest discover -s tests      # 9 tests
python3 examples/demo.py                    # synthetic 24-case demo
```

Demo output (synthetic data, seed 7):

```
A -> B: delta +0.042  95% CI [0.0, 0.125]  verdict noise   # one case fixed
A -> C: delta +0.250  95% CI [0.0833, 0.4167]  verdict gain # six cases fixed
```

On 24 cases, one case moves the score about 4 points. That looks like progress on a dashboard but sits inside the noise band.

## Use

```bash
python3 climbstat.py seal cases.jsonl --dir split/        # before the first baseline run
# ... climb on split/tune.jsonl only ...
python3 climbstat.py open split/ --reason "after.json"   # once, after the last step
python3 climbstat.py compare baseline_sealed.json after_sealed.json
```

A scores file is a JSON list of numbers, a list of `{"id": ..., "score": ...}`, `{"cases": [...]}`, or JSONL.

## Field note

Running it on a real tuned rule set (17 tagged faults, rules written alongside the cases) showed that the full climb was a real gain (+11.8 to +58.8 points), but every single step was inside the noise band, and the final 100 % was a tuning-set number. That is why the seal comes before the baseline, not after.

License: MIT (repo root).
