# Theory note: duplicate-last Merkle padding, authenticated leaf count,
# committed records are feature rows (2026-12-28)

## Duplicate-last padding root ambiguity
The PBSS/SAC Merkle tree (`confirmatory.py:merkle`) pads an odd level
by duplicating the last node: `b = cur[i+1] if i+1 < len(cur) else a`.
Therefore the root alone does NOT authenticate the leaf count:
root([a,b,c]) = H( H(a,b), H(c,c) ) = root([a,b,c,c]).
In general a batch of n leaves and the batch with its last leaf
duplicated (n+1 leaves, when n is odd at the relevant level) can
share a root. Any claim of the form "the root commits to exactly
these n records" is false for this tree unless n is authenticated
separately. The root commits to the leaf sequence only up to this
duplicate-last ambiguity.

## Authenticated leaf/batch count is load-bearing (design check)
SAC closes this because the leaf count is inside the signed object,
not inferred from the root:
- Signed manifest contains `n = int(len(yi))` (leaf/batch count) and
  exact `class_counts`, covered by the source Ed25519 signature
  (`pilot.py` Source.sign_manifest).
- Verification rejects unless submitted statistics n and class counts
  exactly equal the signed manifest (`count_mismatch`), the manifest
  root equals the audit root recomputed over exactly the committed
  records, and PBSS recompute matches Stats(committed records)
  (tol 1e-8).
- Completeness is therefore: exactly the signed n feature rows, with
  exactly the signed class counts, no omission (attack f), no
  duplication/count inflation (attack d), no duplicate-last leaf
  appended to exploit padding ambiguity (it would change n/counts
  and the recomputed statistics, and cannot be re-signed without the
  source key).
Exact wording for paper: "The Merkle root is never used as a count
commitment. Batch completeness rests on the source-signed leaf count
n and class counts in the manifest, checked exactly against the
submitted statistics and the auditor recomputation over the committed
records; the duplicate-last padding ambiguity of the root is thereby
immaterial." Removing n/class_counts from the signed manifest, or
checking them only approximately, would reopen omission/duplication
even with valid signatures. This check is load-bearing, not cosmetic.

## Committed records are feature rows
Committed records are feature rows Zi (K=924 float64 MiniRocket-style
PPV features in this pilot; sktime MiniRocket features in PBSS
confirmatory), with label and record index, salted:
leaf = H(salt || record_id || label || canonical float64 feature row).
They are not raw time series. Consequences, exact wording:
- SAC attests origin/completeness of the feature rows the source
  signed. If the trusted collector observes raw records, the feature
  transform must run inside the trust boundary (or be a deterministic,
  schema-hashed transform the auditor reapplies to source-signed raw
  records); otherwise a client could poison upstream of feature
  extraction and have the poisoned feature rows honestly signed.
- schema_hash in cert/manifest must pin the feature transform
  (kernel set/seed, K, dtype, canonicalisation); a transform change
  is a new schema, not a silent upgrade.
- Privacy analysis is about feature rows: PPV features leak less than
  raw series but are not anonymous; salted leaves and exact class
  counts remain as stated in PILOT_REPORT.md.
