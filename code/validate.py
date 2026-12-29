"""Phase 1.1 step-0 input validation for Fed2RC server entry points.

Validation runs before any norm, median/MAD scoring, PSD/eigenvalue work,
joint statistics, LOCO scoring, or aggregation.  A malformed client is
rejected fail-closed (effective weight zero, no contribution to A or B)
with a structured, auditable record; it is never silently sanitised or
repaired into a plausible-looking client.

Client record format (existing experiment code): ``[A, B, n, counts]``
where ``A`` is ``(K, K)``, ``B`` is ``(K, C_expected)``, ``counts`` is
``(C_expected,)`` and ``n`` is the client's sample count.  A mapping with
keys ``A``, ``B``, ``n``, ``counts`` is also accepted.

Count checking here establishes *internal consistency* only
(``n == sum(counts)``).  It does not authenticate counts: authenticity
requires comparison against a trusted protocol-side source, which is the
caller's responsibility and is not claimed by this module.

Safe conversion: validation itself performs no conversion of client data.
After a client has passed validation, downstream code may convert a copy
of its (already numeric, finite, correctly shaped) arrays to float64;
``aggregate_validated`` does exactly that and nothing more.

Phase 1.1.1 hardening: masked arrays are rejected explicitly (masks are
never discarded or filled); weighted contributions and intermediate
aggregates are checked for finiteness so overflow cannot reach
``solve_pred``; and ``C_expected`` must come from trusted experiment
configuration / dataset metadata / protocol-side information -- it is
never inferred from untrusted client messages.

Phase 1.1.2 hardening: defence aggregation requires trusted
``C_expected`` (undefended baselines use a separately named API in
``run.py``); n/counts use exact integer arithmetic with a 2**53 safety
cap (no float64 funnel); weights are parsed strictly (no string/bool/
complex/object coercion); duplicate client IDs are rejected; clients
are snapshotted to plain-array copies at defence boundaries so the
exact validated data is what is scored/aggregated (TOCTOU / subclass
smuggling); precomputed feasibility/joint results carry a content
fingerprint binding and are recomputed when unbound or stale; and the
final solve guard requires the expected aggregate dimensions K and C.
Content binding protects against stale/mismatched reuse inside the
process; it is not authentication and cannot stop in-process code that
fabricates an attestation.
"""

import hashlib
from collections.abc import Mapping

import numpy as np

STAGE = "input_validation"
_MAX_EXACT = 2 ** 53  # integers above this are not safely float64-comparable


class NoValidClientsError(ValueError):
    """Controlled structured failure: no client may contribute."""

    def __init__(self, record):
        self.record = record
        super().__init__(record.get("reason", "no valid clients"))


class InvalidAggregateError(ValueError):
    """Controlled structured failure: aggregate must not reach solve_pred."""

    def __init__(self, record):
        self.record = record
        super().__init__(record.get("reason", "invalid aggregate"))


# --- content-bound precomputed results (Phase 1.1.2, priority 5) ---
class BoundList(list):
    """list carrying a content fingerprint of the data it describes."""


class BoundTuple(tuple):
    """tuple carrying a content fingerprint of the data it describes."""


class BoundDict(dict):
    """dict carrying a content fingerprint of the data it describes."""


def _bind(result, kind, fingerprint):
    if fingerprint is None:
        return result
    if isinstance(result, list) and not isinstance(result, BoundList):
        result = BoundList(result)
    elif isinstance(result, tuple) and not isinstance(result, BoundTuple):
        result = BoundTuple(result)
    elif isinstance(result, dict) and not isinstance(result, BoundDict):
        result = BoundDict(result)
    result._fed2rc_binding = (kind, fingerprint)
    return result


def binding_of(result):
    return getattr(result, "_fed2rc_binding", None)


def is_bound_to(result, kind, fingerprint):
    return fingerprint is not None and binding_of(result) == (kind, fingerprint)


def _record(client_id, accepted, reason_code, reason, metadata=None):
    return {
        "client_id": client_id,
        "accepted": bool(accepted),
        "stage": STAGE,
        "reason_code": reason_code,
        "reason": reason,
        "metadata": metadata or {},
    }


def _reject(client_id, code, reason, metadata=None):
    return _record(client_id, False, code, reason, metadata)


def _check_K_C(K, C_expected):
    if not isinstance(K, (int, np.integer)) or isinstance(K, bool) \
            or K <= 0 or int(K) > _MAX_EXACT:
        raise ValueError("K must be a positive integer (programmer error)")
    if C_expected is not None and (
        not isinstance(C_expected, (int, np.integer))
        or isinstance(C_expected, bool)
        or C_expected <= 0
        or int(C_expected) > _MAX_EXACT
    ):
        raise ValueError("C_expected must be a positive integer (programmer error)")


def require_trusted_C(C_expected):
    """Return C_expected or fail closed.

    The expected class count is protocol-side information: it must be
    supplied by the caller from trusted experiment configuration,
    dataset metadata, or an authenticated protocol source.  It must
    never be inferred from untrusted client B/counts shapes (majority
    capture / single-client self-validation).  Pipelines with no
    trusted source must therefore raise here rather than guess.
    """
    _check_K_C(1, C_expected)
    if C_expected is None:
        raise ValueError(
            "C_expected is required from trusted experiment configuration / "
            "dataset metadata / protocol-side information; refusing to "
            "infer the class count from untrusted client messages "
            "(programmer/configuration error)")
    return int(C_expected)


def _is_masked(arr):
    return isinstance(arr, np.ma.MaskedArray)


def _masked_reject(client_id, name, arr):
    return _reject(
        client_id, "masked_array_" + name,
        "%s is a masked array; masked arrays are rejected and masks are "
        "never discarded or filled" % name,
        {"field": name, "actual_shape": list(arr.shape),
         "actual_dtype": str(arr.dtype),
         "masked_count": int(np.ma.count_masked(arr))},
    )


def snapshot_array(arr):
    """Plain-array defensive copy (subclass stripped).  The copy is the
    exact data subsequently validated/scored/aggregated."""
    return np.array(arr, copy=True, subok=False)


def _extract_fields(client):
    """Read each field exactly once.  Returns dict or None if the
    container itself is malformed.  Hostile list/mapping subclasses
    therefore cannot present different fields on a second read: every
    downstream use works on the snapshot taken here."""
    try:
        if isinstance(client, Mapping):
            fields = {}
            for k in ("A", "B", "n", "counts"):
                try:
                    fields[k] = client[k]
                except KeyError:
                    fields[k] = _MISSING
            return fields
        if isinstance(client, (list, tuple)):
            items = tuple(client)  # single iteration snapshot
            if len(items) != 4:
                return {"_length": len(items)}
            return dict(zip(("A", "B", "n", "counts"), items))
    except Exception:
        return None
    return None


class _Missing:
    pass


_MISSING = _Missing()


def snapshot_client(client):
    """Snapshot one client to a plain ``[A, B, n, counts]`` list with
    plain-array copies, or return the original object unchanged if it
    is not snapshot-able (validation will reject it fail-closed)."""
    fields = _extract_fields(client)
    if fields is None or "_length" in fields:
        return client
    out = []
    for name in ("A", "B"):
        v = fields[name]
        out.append(snapshot_array(v)
                   if isinstance(v, np.ndarray) and not _is_masked(v) else v)
    out.append(fields["n"])
    v = fields["counts"]
    out.append(snapshot_array(v)
               if isinstance(v, np.ndarray) and not _is_masked(v) else v)
    return out


def snapshot_federation(clients):
    if clients is None or isinstance(clients, (str, bytes, Mapping)):
        raise ValueError("clients must be a sequence of client records "
                         "(programmer error)")
    return [snapshot_client(c) for c in list(clients)]


def _fingerprint_arrays(pairs, extra=b""):
    h = hashlib.sha256()
    h.update(extra)
    for name, arr in pairs:
        h.update(name.encode())
        h.update(str(arr.shape).encode())
        h.update(arr.dtype.str.encode())
        h.update(np.ascontiguousarray(arr).tobytes())
    return h.hexdigest()


def client_fingerprint(client, K, C_expected):
    """Content fingerprint of the exact snapshot client, or None if the
    client is not a well-formed snapshot-able record."""
    snap = snapshot_client(client)
    if not isinstance(snap, list) or len(snap) != 4:
        return None
    A, B, n, counts = snap
    for arr in (A, B, counts):
        if not isinstance(arr, np.ndarray) or _is_masked(arr) \
                or arr.dtype.kind not in "fiu":
            return None
    if A.shape != (K, K) or B.shape != (K, C_expected) \
            or counts.shape != (C_expected,):
        return None
    return _fingerprint_arrays(
        [("A", A), ("B", B), ("counts", counts)],
        extra=("client|%r|%s|" % (n, type(n).__name__)).encode())


def arrays_fingerprint(A, B, counts, K, C_expected):
    for arr in (A, B, counts):
        if not isinstance(arr, np.ndarray) or _is_masked(arr) \
                or arr.dtype.kind not in "fiu":
            return None
    A, B, counts = snapshot_array(A), snapshot_array(B), snapshot_array(counts)
    if A.shape != (K, K) or B.shape != (K, C_expected) \
            or counts.shape != (C_expected,):
        return None
    return _fingerprint_arrays([("A", A), ("B", B), ("counts", counts)],
                               extra=b"arrays|")


def matrix_fingerprint(A, K):
    if not isinstance(A, np.ndarray) or _is_masked(A) \
            or A.dtype.kind not in "fiu":
        return None
    A = snapshot_array(A)
    if A.shape != (K, K):
        return None
    return _fingerprint_arrays([("A", A)], extra=b"matrix|")


def bind_client_result(result, client, K, C_expected):
    return _bind(result, "client", client_fingerprint(client, K, C_expected))


def bind_arrays_result(result, A, B, counts, K, C_expected):
    return _bind(result, "arrays",
                 arrays_fingerprint(A, B, counts, K, C_expected))


def bind_matrix_result(result, A, K):
    return _bind(result, "matrix", matrix_fingerprint(A, K))


def bind_eig_cache(cache, A, K):
    """Bind a cached eigh(A) to the exact matrix it was computed from."""
    if cache is None:
        return None
    return _bind(tuple(cache), "matrix", matrix_fingerprint(A, K))


def combine_bound_feas_joint(feas_entry, joint_entry, joint_flags, client,
                             counts_used, K, C_expected):
    """Build a feas+joint entry only if both precomputed results are
    bound to this exact client (joint: exact A/B and the counts it was
    computed with).  On any mismatch the entry carries an explicit
    ``unbound_precomputed_joint`` hard-rejection reason (fail-closed)
    instead of silently trusting stale flags or their absence."""
    reasons = list(feas_entry[0]) + list(joint_flags)
    psd_info = feas_entry[1]
    feas_ok = is_bound_to(feas_entry, "client",
                          client_fingerprint(client, K, C_expected))
    snap = snapshot_client(client)
    joint_ok = isinstance(snap, list) and len(snap) == 4 and is_bound_to(
        joint_entry, "arrays",
        arrays_fingerprint(snap[0], snap[1], counts_used, K, C_expected))
    if feas_ok and joint_ok:
        return bind_client_result((reasons, psd_info), client, K, C_expected)
    return (reasons + ["unbound_precomputed_joint"], psd_info)


def bind_feas_entry_from_parts(entry, client, K, C_expected):
    """Bind a feas entry assembled in-pipeline from parts that are
    themselves bound to this client: reasons bound to the client and
    psd_info either None (declared no-PSD-check simulation variant) or
    bound to the client's exact A.  Otherwise return it unbound, so
    the consumer recomputes it."""
    reasons, psd_info = entry[0], entry[1]
    snap = snapshot_client(client)
    if not is_bound_to(reasons, "client",
                       client_fingerprint(client, K, C_expected)):
        return entry
    if psd_info is not None:
        if not (isinstance(snap, list) and len(snap) == 4 and is_bound_to(
                psd_info, "matrix", matrix_fingerprint(snap[0], K))):
            return entry
    return bind_client_result((list(reasons), psd_info), client, K, C_expected)


def _unpack(client, client_id):
    """Step 1-2: container structure, field existence, array types.

    Fields are read exactly once and arrays are snapshotted to plain
    copies, so validation applies to the exact data a defence boundary
    subsequently uses.  Returns (fields_dict, None) or
    (None, rejection_record).
    """
    fields = _extract_fields(client)
    if fields is None:
        return None, _reject(
            client_id, "malformed_container",
            "client record must be a [A, B, n, counts] sequence or mapping",
            {"actual_type": type(client).__name__},
        )
    if "_length" in fields:
        return None, _reject(
            client_id, "malformed_container",
            "client record must have exactly 4 fields [A, B, n, counts]",
            {"expected_length": 4, "actual_length": fields["_length"]},
        )
    missing = [k for k in ("A", "B", "n", "counts") if fields[k] is _MISSING]
    if missing:
        return None, _reject(
            client_id, "missing_field",
            "client record is missing required field(s): %s" % ", ".join(missing),
            {"field": missing[0], "missing_fields": missing},
        )
    for name in ("A", "B", "counts"):
        if fields[name] is None:
            return None, _reject(
                client_id, "missing_field",
                "client field %s is missing (None)" % name, {"field": name},
            )
        if not isinstance(fields[name], np.ndarray):
            return None, _reject(
                client_id, "malformed_type",
                "client field %s must be a numeric numpy array" % name,
                {"field": name, "actual_type": type(fields[name]).__name__},
            )
        if _is_masked(fields[name]):
            return None, _masked_reject(client_id, name, fields[name])
        fields[name] = snapshot_array(fields[name])
    if fields["n"] is None:
        return None, _reject(
            client_id, "missing_field", "client field n is missing (None)",
            {"field": "n"},
        )
    return fields, None


def _exact_int_value(v):
    """Exact Python int for an int/float scalar, or None if it is not
    an exactly-representable integer within the 2**53 safety cap.
    Never funnels through float64 for integer inputs."""
    if isinstance(v, bool) or isinstance(v, np.bool_):
        return None
    if isinstance(v, (int, np.integer)):
        iv = int(v)
        return iv if abs(iv) <= _MAX_EXACT else None
    if isinstance(v, (float, np.floating)):
        fv = float(v)
        if not np.isfinite(fv) or fv != np.floor(fv) or abs(fv) > _MAX_EXACT:
            return None
        return int(fv)
    return None


def _validate_fields(A, B, n, counts, K, C_expected, client_id, check_n):
    """Steps 3-9 in the specified order.  A/B/counts are plain snapshots."""
    # Steps 3-5: exact shapes.
    if A.shape != (K, K):
        return _reject(
            client_id, "malformed_shape_A",
            "A must have exact shape (%d, %d)" % (K, K),
            {"field": "A", "expected_shape": [K, K],
             "actual_shape": list(A.shape)},
        )
    if B.shape != (K, C_expected):
        return _reject(
            client_id, "malformed_shape_B",
            "B must have exact shape (%d, %d)" % (K, C_expected),
            {"field": "B", "expected_shape": [K, C_expected],
             "actual_shape": list(B.shape)},
        )
    if counts.shape != (C_expected,):
        return _reject(
            client_id, "malformed_shape_counts",
            "counts must have exact shape (%d,)" % C_expected,
            {"field": "counts", "expected_shape": [C_expected],
             "actual_shape": list(counts.shape)},
        )
    # Step 6: numeric dtype; reject object/string/complex/bool/datetime.
    for name, arr in (("A", A), ("B", B), ("counts", counts)):
        if arr.dtype.kind not in "fiu":
            return _reject(
                client_id, "malformed_dtype_" + name,
                "%s has unsupported dtype %s; a real numeric dtype is required"
                % (name, arr.dtype),
                {"field": name, "actual_dtype": str(arr.dtype)},
            )
    # Step 7: finite A and B.
    for name, arr in (("A", A), ("B", B)):
        if arr.dtype.kind == "f" and not np.isfinite(arr).all():
            return _reject(
                client_id, "nonfinite_" + name,
                "%s contains non-finite values (NaN or inf)" % name,
                {"field": name,
                 "nonfinite_count": int((~np.isfinite(arr)).sum())},
            )
    # Step 8: finite, non-negative, integer-valued counts, exact range.
    if counts.dtype.kind == "f" and not np.isfinite(counts).all():
        return _reject(
            client_id, "nonfinite_counts",
            "counts contains non-finite values (NaN or inf)",
            {"field": "counts",
             "nonfinite_count": int((~np.isfinite(counts)).sum())},
        )
    exact_counts = []
    for v in counts.tolist():  # exact Python int/float per element
        iv = _exact_int_value(v)
        if iv is None:
            if isinstance(v, float) and v == np.floor(v) and abs(v) <= _MAX_EXACT:
                code = "count_noninteger"
            elif isinstance(v, float) and v != np.floor(v):
                code = "count_noninteger"
            else:
                code = "count_out_of_range"
            return _reject(
                client_id, code,
                "counts must be integer-valued and within the exactly "
                "representable range (<= 2**53)",
                {"field": "counts"},
            )
        exact_counts.append(iv)
    if exact_counts and min(exact_counts) < 0:
        return _reject(
            client_id, "count_negative", "counts must be non-negative",
            {"field": "counts", "min_count": min(exact_counts)},
        )
    counts_sum = sum(exact_counts)  # exact Python integer arithmetic
    if counts_sum > _MAX_EXACT:
        return _reject(
            client_id, "count_out_of_range",
            "sum(counts) exceeds the exactly representable integer "
            "range (<= 2**53)",
            {"field": "counts", "counts_sum": counts_sum},
        )
    if check_n:
        if isinstance(n, bool) or isinstance(n, np.bool_) or not isinstance(
            n, (int, float, np.integer, np.floating)
        ):
            return _reject(
                client_id, "malformed_type",
                "n must be a numeric scalar",
                {"field": "n", "actual_type": type(n).__name__},
            )
        if isinstance(n, (float, np.floating)) and not np.isfinite(float(n)):
            return _reject(
                client_id, "nonfinite_n", "n is non-finite (NaN or inf)",
                {"field": "n"},
            )
        n_exact = _exact_int_value(n)
        if n_exact is None or n_exact <= 0:
            return _reject(
                client_id, "n_invalid",
                "n must be a positive integer within the exactly "
                "representable range (<= 2**53)",
                {"field": "n",
                 "actual_n": n_exact if n_exact is not None else str(n)},
            )
        # Step 9: internal count consistency (not count authentication).
        if n_exact != counts_sum:
            return _reject(
                client_id, "count_sum_mismatch",
                "internal count inconsistency: n=%d but sum(counts)=%d; "
                "this check establishes internal consistency only and "
                "does not authenticate the submitted counts"
                % (n_exact, counts_sum),
                {"field": "counts", "n": n_exact,
                 "counts_sum": counts_sum},
            )
    return _record(
        client_id, True, "ok", "client passed input validation",
        {"K": int(K), "C_expected": int(C_expected),
         "counts_sum": counts_sum, "n_checked": bool(check_n),
         "dtypes": {"A": str(A.dtype), "B": str(B.dtype),
                    "counts": str(counts.dtype)}},
    )


def validate_client(client, K, C_expected, client_id=None):
    """Validate one client record; never raises on malformed client input.

    Returns a structured record dict with client_id, accepted, stage,
    reason_code, reason and safe metadata (shapes/dtypes/scalars only,
    never array contents).
    """
    _check_K_C(K, C_expected)
    C_expected = require_trusted_C(C_expected)
    fields, err = _unpack(client, client_id)
    if err is not None:
        return err
    return _validate_fields(
        fields["A"], fields["B"], fields["n"], fields["counts"],
        K, C_expected, client_id, check_n=True,
    )


def validate_arrays(A, B, counts, K, C_expected, n=None, client_id=None):
    """Validate A/B/counts arrays directly (e.g. joint-statistics entry).

    If ``n`` is None the n == sum(counts) consistency check is skipped
    (recorded as n_checked=False); counts supplied by the caller are
    taken as given and are not authenticated by this function.
    """
    _check_K_C(K, C_expected)
    C_expected = require_trusted_C(C_expected)
    fields, err = _unpack([A, B, 0 if n is None else n, counts], client_id)
    if err is not None:
        return err
    return _validate_fields(
        fields["A"], fields["B"], n, fields["counts"],
        K, C_expected, client_id, check_n=n is not None,
    )


def validate_matrix(A, K, client_id=None):
    """Validate a lone square matrix (e.g. PSD-check entry)."""
    _check_K_C(K, None)
    if A is None:
        return _reject(client_id, "missing_field",
                       "matrix A is missing (None)", {"field": "A"})
    if not isinstance(A, np.ndarray):
        return _reject(
            client_id, "malformed_type",
            "A must be a numeric numpy array",
            {"field": "A", "actual_type": type(A).__name__},
        )
    if _is_masked(A):
        return _masked_reject(client_id, "A", A)
    A = snapshot_array(A)
    if A.shape != (K, K):
        return _reject(
            client_id, "malformed_shape_A",
            "A must have exact shape (%d, %d)" % (K, K),
            {"field": "A", "expected_shape": [K, K],
             "actual_shape": list(A.shape)},
        )
    if A.dtype.kind not in "fiu":
        return _reject(
            client_id, "malformed_dtype_A",
            "A has unsupported dtype %s; a real numeric dtype is required"
            % A.dtype,
            {"field": "A", "actual_dtype": str(A.dtype)},
        )
    if A.dtype.kind == "f" and not np.isfinite(A).all():
        return _reject(
            client_id, "nonfinite_A",
            "A contains non-finite values (NaN or inf)",
            {"field": "A", "nonfinite_count": int((~np.isfinite(A)).sum())},
        )
    return _record(client_id, True, "ok", "matrix passed input validation",
                   {"K": int(K), "dtypes": {"A": str(A.dtype)}})


def validate_federation(clients, K, C_expected, client_ids=None):
    """Validate every client; returns one structured record per client.

    Client IDs must be unique and match the federation length, so audit
    records are unambiguous (Phase 1.1.2, priority 4); duplicates,
    unhashable IDs, or a length mismatch are a controlled ValueError.
    """
    _check_K_C(K, C_expected)
    C_expected = require_trusted_C(C_expected)
    clients = snapshot_federation(clients)
    if client_ids is None:
        client_ids = list(range(len(clients)))
    else:
        client_ids = list(client_ids)
        if len(client_ids) != len(clients):
            raise ValueError(
                "client_ids length %d does not match federation size %d; "
                "refusing ambiguous audit records"
                % (len(client_ids), len(clients)))
        seen = set()
        for cid in client_ids:
            try:
                hash(cid)
            except Exception:
                raise ValueError("client_id %r is unhashable; refusing "
                                 "ambiguous audit records" % (cid,))
            if cid in seen:
                raise ValueError(
                    "duplicate client_id %r; refusing ambiguous audit "
                    "records (assign stable unique client identity)" % (cid,))
            seen.add(cid)
    return [
        validate_client(c, K, C_expected, client_id=cid)
        for c, cid in zip(clients, client_ids)
    ]


def infer_C_expected(clients):
    """Removed in Phase 1.1.1: fail closed instead of inferring C.

    Inferring the class count from untrusted client messages allows
    majority capture and single-client self-validation.  Callers must
    pass C_expected from trusted experiment configuration / dataset
    metadata / protocol-side information (see require_trusted_C).
    """
    raise ValueError(
        "inferring C_expected from untrusted client messages is refused; "
        "supply C_expected from trusted experiment configuration / "
        "dataset metadata / protocol-side information")


def _weights_failure(reason, metadata=None):
    rec = _record(None, False, "invalid_weights", reason, metadata or {})
    return InvalidAggregateError(rec)


def parse_weights(weights, n_expected):
    """Strictly parse a weight vector (Phase 1.1.2, priority 3).

    Returns (float64 array, masked_mask_or_None).  Object/string/bool/
    complex weights, nested or wrong-length vectors, and integers or
    longdouble values beyond safe float64 representation are refused
    with a structured ``invalid_weights`` failure -- never silently
    coerced (``"1"`` does not become 1, ``True`` does not become 1,
    a complex imaginary part is never discarded).  NaN/Inf/negative
    entries parse but are zeroed by ``effective_weights`` (fail-closed
    per client); masked entries are zeroed, masks never filled.
    """
    masked = _is_masked(weights)
    mask = np.ma.getmaskarray(weights).ravel() if masked else None
    raw = weights.data if masked else weights
    if isinstance(raw, np.ndarray):
        if raw.ndim != 1 or len(raw) != n_expected:
            raise _weights_failure(
                "weights must be a 1-D vector of length %d" % n_expected,
                {"field": "weights", "actual_shape": list(raw.shape),
                 "expected_length": int(n_expected)})
        if raw.dtype.kind not in "fiu":
            raise _weights_failure(
                "weights have unsupported dtype %s; real numeric weights "
                "are required and are never coerced" % raw.dtype,
                {"field": "weights", "actual_dtype": str(raw.dtype)})
        snap = snapshot_array(raw)
        if snap.dtype.kind in "iu":
            for i, v in enumerate(snap.tolist()):
                if abs(int(v)) > _MAX_EXACT:
                    raise _weights_failure(
                        "weight exceeds the exactly representable range",
                        {"field": "weights", "index": i})
        elif snap.dtype.itemsize > 8:  # longdouble
            for i, v in enumerate(snap.tolist()):
                if np.isfinite(v) and abs(v) > np.finfo(np.float64).max:
                    raise _weights_failure(
                        "weight exceeds the float64 range; refusing "
                        "lossy conversion",
                        {"field": "weights", "index": i})
        with np.errstate(over="ignore", invalid="ignore"):
            return snap.astype(np.float64), mask
    if isinstance(raw, (list, tuple)):
        items = tuple(raw)
        if len(items) != n_expected:
            raise _weights_failure(
                "weights must be a 1-D vector of length %d" % n_expected,
                {"field": "weights", "actual_length": len(items),
                 "expected_length": int(n_expected)})
        out = np.empty(n_expected, dtype=np.float64)
        for i, v in enumerate(items):
            if isinstance(v, bool) or isinstance(v, np.bool_) or not isinstance(
                    v, (int, float, np.integer, np.floating)):
                raise _weights_failure(
                    "weight at index %d has unsupported type %s; weights "
                    "are never coerced" % (i, type(v).__name__),
                    {"field": "weights", "index": i,
                     "actual_type": type(v).__name__})
            if isinstance(v, (int, np.integer)) and abs(int(v)) > _MAX_EXACT:
                raise _weights_failure(
                    "weight exceeds the exactly representable range",
                    {"field": "weights", "index": i})
            fv = float(v)
            if np.isfinite(fv) and isinstance(v, np.floating) \
                    and abs(v) > np.finfo(np.float64).max:
                raise _weights_failure(
                    "weight exceeds the float64 range; refusing lossy "
                    "conversion", {"field": "weights", "index": i})
            out[i] = fv
        return out, mask
    raise _weights_failure(
        "weights must be a real numeric 1-D vector; unsupported type %s "
        "is never coerced" % type(raw).__name__,
        {"field": "weights", "actual_type": type(raw).__name__})


def parse_weight_scalar(w, client_id=None):
    """Strict single weight for checked aggregation contributions."""
    if np.ma.is_masked(w):
        raise _aggregate_failure(
            "masked_weight",
            "masked aggregation weight refused; masks are never "
            "discarded or filled", {"client_id": client_id})
    if isinstance(w, bool) or isinstance(w, np.bool_) or not isinstance(
            w, (int, float, np.integer, np.floating)):
        raise _weights_failure(
            "aggregation weight has unsupported type %s; weights are "
            "never coerced" % type(w).__name__,
            {"field": "weights", "client_id": client_id,
             "actual_type": type(w).__name__})
    if isinstance(w, (int, np.integer)) and abs(int(w)) > _MAX_EXACT:
        raise _weights_failure(
            "aggregation weight exceeds the exactly representable range",
            {"field": "weights", "client_id": client_id})
    if isinstance(w, np.floating) and np.isfinite(w) \
            and abs(w) > np.finfo(np.float64).max:
        raise _weights_failure(
            "aggregation weight exceeds the float64 range; refusing "
            "lossy conversion", {"field": "weights", "client_id": client_id})
    fv = float(w)
    if not np.isfinite(fv) or fv <= 0:
        raise _aggregate_failure(
            "invalid_weight",
            "aggregation contribution weight must be positive and finite",
            {"client_id": client_id})
    return fv


def effective_weights(weights, results):
    """Fail-closed weights: rejected clients (and non-finite, negative,
    or masked input weights) get effective weight exactly zero.

    Validation acceptance is an immutable eligibility constraint: no
    later scoring/fallback may restore a rejected client, and every
    final weight vector in the defence pipelines is passed through
    this masking (or an equivalent eligible-only construction).
    Malformed weight types/length raise structured ``invalid_weights``
    (see parse_weights) instead of being coerced.
    """
    w, mask = parse_weights(weights, len(results))
    out = np.zeros(len(results), dtype=float)
    for i, r in enumerate(results):
        if mask is not None and mask[i]:
            continue
        if r["accepted"] and np.isfinite(w[i]) and w[i] > 0:
            out[i] = w[i]
    return out


def _aggregate_failure(code, reason, metadata=None):
    rec = _record(None, False, code, reason, metadata or {})
    rec["stage"] = "aggregation"
    return InvalidAggregateError(rec)


def _checked_sum_core(contributions, float64, expected_shapes):
    A_agg = B_agg = None
    for client_id, w, A, B in contributions:
        w = parse_weight_scalar(w, client_id=client_id)
        snaps = []
        for name, arr in (("A", A), ("B", B)):
            if _is_masked(arr):
                raise _aggregate_failure(
                    "masked_array_" + name,
                    "masked aggregate contribution %s refused; masks are "
                    "never discarded or filled" % name,
                    {"client_id": client_id, "field": name,
                     "masked_count": int(np.ma.count_masked(arr))})
            if not isinstance(arr, np.ndarray) or arr.dtype.kind not in "fiu":
                raise _aggregate_failure(
                    "invalid_aggregate",
                    "aggregate contribution %s is not a real numeric "
                    "array; refusing to aggregate" % name,
                    {"client_id": client_id, "field": name})
            snaps.append(snapshot_array(arr))
        A, B = snaps
        if expected_shapes is not None:
            exp_A, exp_B = expected_shapes
            if A.shape != exp_A or B.shape != exp_B:
                raise _aggregate_failure(
                    "invalid_aggregate",
                    "aggregate contribution shapes do not match the "
                    "expected K/C dimensions; refusing to aggregate",
                    {"client_id": client_id,
                     "A_shape": list(A.shape), "B_shape": list(B.shape),
                     "expected_A_shape": list(exp_A),
                     "expected_B_shape": list(exp_B)})
        contribs = []
        for name, arr in (("A", A), ("B", B)):
            with np.errstate(over="ignore", invalid="ignore"):
                converted = (np.asarray(arr, dtype=np.float64)
                             if float64 else arr)
                contrib = w * converted
            if contrib.dtype.kind == "f" and not np.isfinite(contrib).all():
                input_finite = (arr.dtype.kind != "f"
                                or bool(np.isfinite(arr).all()))
                code = ("aggregation_overflow" if input_finite
                        else "invalid_aggregate")
                raise _aggregate_failure(
                    code,
                    "weighted %s contribution is non-finite (%s); "
                    "aggregation refused before solve_pred"
                    % (name, "overflow from finite inputs" if input_finite
                       else "non-finite input"),
                    {"client_id": client_id, "field": name})
            contribs.append(contrib)
        if A_agg is None:
            A_agg = np.zeros_like(contribs[0])
            B_agg = np.zeros_like(contribs[1])
        elif contribs[0].shape != A_agg.shape or contribs[1].shape != B_agg.shape:
            raise _aggregate_failure(
                "invalid_aggregate",
                "aggregate contribution shapes are incompatible; "
                "refusing to aggregate",
                {"client_id": client_id,
                 "A_shape": list(contribs[0].shape),
                 "B_shape": list(contribs[1].shape)})
        with np.errstate(over="ignore", invalid="ignore"):
            A_agg = A_agg + contribs[0]
            B_agg = B_agg + contribs[1]
        for name, agg in (("A", A_agg), ("B", B_agg)):
            if agg.dtype.kind == "f" and not np.isfinite(agg).all():
                raise _aggregate_failure(
                    "aggregation_overflow",
                    "intermediate %s aggregate overflowed to non-finite "
                    "values; aggregation refused before solve_pred" % name,
                    {"client_id": client_id, "field": name})
    return A_agg, B_agg


def checked_weighted_sum(contributions, K_expected=None, C_expected=None,
                         float64=False):
    """Defence weighted A/B sum with masked/overflow checks at every step.

    Trusted ``K_expected``/``C_expected`` are mandatory (Phase 1.1.2,
    priority 1): there is no defence aggregation path that silently
    skips final dimension validation.  ``contributions`` is an iterable
    of (client_id, weight, A, B) for clients already selected to
    contribute (weight > 0); each contribution is snapshotted to a
    plain array, shape-checked against (K,K)/(K,C), and each weighted
    contribution and intermediate aggregate is checked for finiteness,
    so finite inputs that overflow during aggregation are detected
    here -- before any aggregate can reach solve_pred -- and reported
    as a controlled structured failure.  Clean-data arithmetic order
    and values are unchanged (zero-initialised accumulation in client
    order, as with the previous sum()).
    """
    _check_K_C(K_expected if K_expected is not None else 0, C_expected)
    C_expected = require_trusted_C(C_expected)
    return _checked_sum_core(
        contributions, float64,
        expected_shapes=((int(K_expected), int(K_expected)),
                         (int(K_expected), C_expected)))


def _checked_weighted_sum_undefended_baseline(contributions):
    """UNDEFENDED baseline aggregation only (exact/clipping/krum/oracle
    by design, excluded from defence claims).  No trusted-C validation
    or eligibility masking is claimed here; masked/non-finite/overflow
    contributions are still refused structurally.  Defence code must
    use checked_weighted_sum / aggregate_validated instead."""
    return _checked_sum_core(contributions, False, expected_shapes=None)


def aggregate_validated(clients, weights, K, C_expected, client_ids=None):
    """Validate, then aggregate only accepted clients with weight > 0.

    Clients are snapshotted first, so the exact validated data is
    aggregated.  Returns a structured dict.  On success: status="ok"
    with float64 A/B aggregates (post-validation conversion of copies
    only), effective weights and per-client validation records.  If no
    client may contribute: status="all_rejected", A=B=None.  If finite
    inputs overflow during weighted aggregation:
    status="aggregation_overflow", A=B=None.  Malformed weights:
    status="invalid_weights", A=B=None.  No aggregate is produced for
    solve_pred in any failure case.
    """
    clients = snapshot_federation(clients)
    results = validate_federation(clients, K, C_expected, client_ids)
    try:
        eff = effective_weights(weights, results)
    except InvalidAggregateError as exc:
        return {
            "status": exc.record["reason_code"],
            "accepted": False,
            "stage": exc.record["stage"],
            "reason_code": exc.record["reason_code"],
            "reason": exc.record["reason"],
            "failure": exc.record,
            "A": None,
            "B": None,
            "weights": np.zeros(len(clients), dtype=float),
            "validation": results,
        }
    if not (eff > 0).any():
        return {
            "status": "all_rejected",
            "accepted": False,
            "stage": STAGE,
            "reason_code": "no_valid_clients",
            "reason": "no valid client remains; aggregation refused "
                      "(fail-closed, no aggregate produced)",
            "A": None,
            "B": None,
            "weights": eff,
            "validation": results,
        }
    try:
        A, B = checked_weighted_sum(
            [(results[i]["client_id"], eff[i], clients[i][0], clients[i][1])
             for i in range(len(clients)) if eff[i] > 0],
            K_expected=K, C_expected=C_expected, float64=True)
    except InvalidAggregateError as exc:
        return {
            "status": exc.record["reason_code"],
            "accepted": False,
            "stage": exc.record["stage"],
            "reason_code": exc.record["reason_code"],
            "reason": exc.record["reason"],
            "failure": exc.record,
            "A": None,
            "B": None,
            "weights": eff,
            "validation": results,
        }
    return {
        "status": "ok",
        "accepted": True,
        "stage": STAGE,
        "reason_code": "ok",
        "reason": "aggregated accepted clients only",
        "A": A,
        "B": B,
        "weights": eff,
        "validation": results,
    }


def require_valid_aggregate(A, B, K_expected=None, C_expected=None):
    """Final solve guard: refuse non-array, masked, wrong-dimension or
    non-finite aggregates with a controlled structured failure.

    Expected dimensions are mandatory (Phase 1.1.2, priority 8):
    ``A`` must be exactly (K_expected, K_expected) and ``B`` exactly
    (K_expected, C_expected), with C_expected from trusted
    configuration/metadata.  Empty or wrong-K/C aggregates are refused
    here, not left to crash or silently solve downstream.
    """
    _check_K_C(K_expected if K_expected is not None else 0, C_expected)
    C_expected = require_trusted_C(C_expected)
    K_expected = int(K_expected)
    snaps = {}
    for name, arr in (("A", A), ("B", B)):
        if _is_masked(arr):
            raise InvalidAggregateError(_reject(
                None, "masked_array_" + name,
                "aggregate %s is a masked array; refusing to solve "
                "(masks are never discarded or filled)" % name,
                {"field": name,
                 "masked_count": int(np.ma.count_masked(arr))}))
        if not isinstance(arr, np.ndarray) or arr.dtype.kind not in "fiu":
            raise InvalidAggregateError(_reject(
                None, "invalid_aggregate",
                "aggregate %s is not a real numeric array; refusing to solve"
                % name, {"field": name}))
        snaps[name] = snapshot_array(arr)
    A, B = snaps["A"], snaps["B"]
    if A.shape != (K_expected, K_expected) or B.shape != (K_expected, C_expected):
        raise InvalidAggregateError(_reject(
            None, "invalid_aggregate_dimensions",
            "aggregate dimensions do not match the expected K/C; "
            "refusing to solve",
            {"A_shape": list(A.shape), "B_shape": list(B.shape),
             "expected_A_shape": [K_expected, K_expected],
             "expected_B_shape": [K_expected, C_expected]}))
    for name, arr in (("A", A), ("B", B)):
        if arr.dtype.kind == "f" and not np.isfinite(arr).all():
            raise InvalidAggregateError(_reject(
                None, "invalid_aggregate",
                "aggregate %s contains non-finite values; refusing to solve"
                % name, {"field": name}))
    return True


def failure_record(exc):
    """Structured, JSON-safe summary of a failure for accurate
    per-method reporting (baseline failures are never misreported as
    defence failures and never abort defence evaluation)."""
    rec = getattr(exc, "record", None)
    if isinstance(rec, dict):
        return {"reason_code": rec.get("reason_code"),
                "stage": rec.get("stage"),
                "reason": rec.get("reason"),
                "error_type": type(exc).__name__}
    return {"reason_code": "unstructured_failure",
            "stage": None,
            "reason": "%s: %s" % (type(exc).__name__, exc),
            "error_type": type(exc).__name__}
