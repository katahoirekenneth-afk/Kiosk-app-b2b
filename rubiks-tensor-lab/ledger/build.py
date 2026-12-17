"""Build the C(n,k)·k! ledger: an append-only hash chain of exact facts.

Each block is canonical JSON (keys sorted, no spaces, UTF-8). Its hash is the
SHA-256 of that JSON without the "hash" field, and "prev" is the hash of the
block before it, so changing any fact breaks every hash after it.
Run: python3 ledger/build.py   (writes ckk-ledger.jsonl and ckk-ledger.json)
"""
import hashlib, json, math, os
from decimal import Decimal, getcontext
from fractions import Fraction

getcontext().prec = 80
AS_OF = "2026-12-17"
HERE = os.path.dirname(os.path.abspath(__file__))

def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def sha(o):
    return hashlib.sha256(canon(o).encode("utf-8")).hexdigest()

def sig(x, d=12):
    """Exact decimal to d significant digits, as a string (for Fraction or Decimal)."""
    if isinstance(x, Fraction):
        x = Decimal(x.numerator) / Decimal(x.denominator)
    return format(x, f".{d - 1}e")

def frac(fr):
    return str(fr.numerator) if fr.denominator == 1 else f"{fr.numerator}/{fr.denominator}"

# Model inputs (website and sheet defaults): n enterprises, entrants, local share now and at target,
# and k* = ceil(PMT of capital / margin per client) from the Poisson tab (Poisson!G10:G14).
N = 200
MARKETS = [
    ("Banks and credit unions", 1, 30, 60, 52, "Poisson!A10:N10"),
    ("Logistics and communication firms", 2, 35, 65, 13, "Poisson!A11:N11"),
    ("Insurance companies", 1, 25, 60, 57, "Poisson!A12:N12"),
    ("Media outlets", 2, 40, 70, 16, "Poisson!A13:N13"),
    ("Lawyers and legal firms", 2, 30, 60, 16, "Poisson!A14:N14"),
]

def market_facts(name, ent, now, tgt, k, src):
    p = Fraction(tgt - now, 100 * ent)
    lam = N * p
    c = math.comb(N, k)
    kf = math.factorial(k)
    perm = math.factorial(N) // math.factorial(N - k)
    binom = Fraction(c) * p**k * (1 - p) ** (N - k)
    lamd = Decimal(lam.numerator) / Decimal(lam.denominator)
    pois = lamd**k * (-lamd).exp() / Decimal(kf)
    return {
        "type": "ckk",
        "as_of": AS_OF,
        "market": name,
        "source": {"sheet": src, "website": "#poisTab"},
        "inputs": {"n": N, "entrants": ent, "local_share_now_pct": now, "target_share_pct": tgt,
                   "p": frac(p), "lambda": frac(lam), "k": k},
        "facts": {
            "C(n,k)": str(c),
            "k!": str(kf),
            "C(n,k)*k!": str(c * kf),
            "n!/(n-k)!": str(perm),
            "C(n,k)*k! == n!/(n-k)!": c * kf == perm,
            "binomial P(X=k)": sig(binom),
            "poisson P(X=k)": sig(pois),
            "nPk/n^k": sig(Fraction(perm, N**k)),
        },
    }

def build():
    blocks = []
    genesis = {"type": "genesis", "as_of": AS_OF,
               "statement": "Append-only ledger of exact C(n,k)·k! = n!/(n−k)! facts behind the Rubik's Tensor Lab B2B entry model. "
                            "hash = SHA-256 of the block's canonical JSON (keys sorted, separators ',' and ':', UTF-8) without the hash field; "
                            "prev = hash of the previous block. Integers are exact decimal strings; probabilities are exact values rounded to 12 significant digits.",
               "verify": "python3 ledger/verify.py"}
    prev = "0" * 64
    for i, b in enumerate([genesis] + [market_facts(*m) for m in MARKETS]):
        b = {"index": i, **b, "prev": prev}
        b["hash"] = sha({k: v for k, v in b.items() if k != "hash"})
        prev = b["hash"]
        blocks.append(b)
    return blocks

if __name__ == "__main__":
    chain = build()
    with open(os.path.join(HERE, "ckk-ledger.jsonl"), "w", encoding="utf-8") as f:
        for b in chain:
            f.write(canon(b) + "\n")
    with open(os.path.join(HERE, "ckk-ledger.json"), "w", encoding="utf-8") as f:
        json.dump({"name": "C(n,k)·k! ledger", "head": chain[-1]["hash"], "length": len(chain), "blocks": chain}, f, ensure_ascii=False, indent=1)
    print("head", chain[-1]["hash"], "blocks", len(chain))
