"""Verify the C(n,k)·k! ledger: recompute every hash and every exact fact.
Run: python3 ledger/verify.py [path to ckk-ledger.jsonl or ckk-ledger.json]   Exit code 0 means every check passed."""
import hashlib, json, math, sys
from decimal import Decimal, getcontext
from fractions import Fraction

getcontext().prec = 80
canon = lambda o: json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
path = sys.argv[1] if len(sys.argv) > 1 else __file__.rsplit("/", 1)[0] + "/ckk-ledger.jsonl"
raw = open(path, encoding="utf-8").read()
try:
    blocks = json.loads(raw)["blocks"]  # ckk-ledger.json
except ValueError:
    blocks = [json.loads(l) for l in raw.splitlines() if l.strip()]  # ckk-ledger.jsonl
bad, prev = 0, "0" * 64
def check(ok, msg):
    global bad
    if not ok:
        bad += 1
    print(("ok   " if ok else "FAIL ") + msg)
for i, b in enumerate(blocks):
    body = {k: v for k, v in b.items() if k != "hash"}
    check(b["index"] == i, f"block {i}: index")
    check(b["prev"] == prev, f"block {i}: prev links to block {i - 1}")
    check(hashlib.sha256(canon(body).encode()).hexdigest() == b["hash"], f"block {i}: hash {b['hash'][:16]}…")
    prev = b["hash"]
    if b["type"] != "ckk":
        continue
    n, k, p = b["inputs"]["n"], b["inputs"]["k"], Fraction(b["inputs"]["p"])
    f = b["facts"]; c, kf = math.comb(n, k), math.factorial(k); perm = math.perm(n, k)
    check(f["C(n,k)"] == str(c) and f["k!"] == str(kf), f"block {i}: C({n},{k}) and {k}! exact")
    check(f["C(n,k)*k!"] == str(c * kf) == f["n!/(n-k)!"] == str(perm), f"block {i}: C·k! = n!/(n−k)! = {str(perm)[:12]}… ({len(str(perm))} digits)")
    check(Fraction(b["inputs"]["lambda"]) == n * p, f"block {i}: λ = n·p")
    binom = Fraction(c) * p**k * (1 - p) ** (n - k)
    check(abs(Decimal(f["binomial P(X=k)"]) - Decimal(binom.numerator) / Decimal(binom.denominator)) <= Decimal(f["binomial P(X=k)"]) * Decimal("1e-11"), f"block {i}: binomial P(X={k}) = {f['binomial P(X=k)']}")
    lam = Decimal(n * p.numerator) / Decimal(p.denominator)
    pois = lam**k * (-lam).exp() / Decimal(kf)
    check(abs(Decimal(f["poisson P(X=k)"]) - pois) <= pois * Decimal("1e-11"), f"block {i}: Poisson P(X={k}) = {f['poisson P(X=k)']}")
print(f"\n{len(blocks)} blocks, head {prev}\n" + ("ALL CHECKS PASSED" if not bad else f"{bad} CHECK(S) FAILED"))
sys.exit(1 if bad else 0)
