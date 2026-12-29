"""Fed2RC multivariate scope check. Frozen: protocol_multivariate_frozen.md

Importing this module downloads nothing and runs nothing. Downloads (individual .ts files from multivariate_urls.json,
CC-BY-4.0 Zenodo records; see protocol for attribution) happen only inside
main(), only for files missing or failing size/MD5 verification.

Usage (from inside code/): python run13_mv.py <shard> <nsh>
"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
           'NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import hashlib
import json
import resource
import sys
import time
import urllib.request

import numpy as np
from sklearn.metrics import accuracy_score, f1_score

try:
    # sktime transformations.rocket exports it;
    # parameters = (num_channels_per_combination, channel_indices,
    # dilations, num_features_per_dilation, biases)
    from sktime.transformations.rocket import MiniRocketMultivariate
except ImportError:  # layout fallback, same class
    from sktime.transformations.rocket._minirocket_multivariate import (
        MiniRocketMultivariate)

import run as R
import run4 as R4
import run5 as R5
import run6 as R6
import run8_joint as R8
import validate as VAL

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, 'mv_data')
URLS_PATH = os.path.join(BASE, 'multivariate_urls.json')
TOL_PATH = os.path.join(BASE, 'joint_tolerances_locked.json')
K = 924
N = 10
SEEDS = range(5)
DISTS = [('iid', None), ('noniid', 0.5)]  # dc = 0, 1
MIN_CLIENT = 5
CONDS = [('honest', 0.0), ('labelflip', 0.2), ('A_rank1', 0.2), ('scale', 0.2)]
METHODS = ['exact', 'combined', 'combined_joint', 'krum', 'dnc', 'oracle']

# dataset -> (train, channels, length, classes); frozen table, protocol file
EXPECTED = {
    'ArticularyWordRecognition': (275, 9, 144, 25),
    'Cricket': (108, 6, 1197, 12),
    'Epilepsy': (137, 3, 206, 4),
    'EthanolConcentration': (261, 3, 1751, 4),
    'FingerMovements': (316, 28, 50, 2),
    'HandMovementDirection': (160, 10, 400, 4),
    'Handwriting': (150, 3, 152, 26),
    'Libras': (180, 2, 45, 15),
    'LSST': (2459, 6, 36, 14),
    'NATOPS': (180, 24, 51, 6),
    'RacketSports': (151, 6, 30, 4),
    'SelfRegulationSCP1': (268, 6, 896, 2),
    'SelfRegulationSCP2': (200, 7, 1152, 2),
    'UWaveGestureLibrary': (120, 3, 315, 8),
}
DS = list(EXPECTED)


class DatasetError(Exception):
    """Verification/parse mismatch: stop this dataset, record, no repair."""


class DownloadError(Exception):
    """Transient fetch/verify failure: record, skip now, retry on rerun."""


def dump(obj, path):
    with open(path + '.tmp', 'w') as f:
        json.dump(obj, f)
    os.replace(path + '.tmp', path)


def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def ensure_file(entry):
    """Return local path, downloading only if missing/size/MD5 mismatch."""
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, entry['filename'])
    want_md5 = entry['checksum'].split(':', 1)[-1].lower()
    if os.path.exists(path) and os.path.getsize(path) == entry['size_bytes'] \
            and md5_of(path) == want_md5:
        return path
    tmp = path + '.tmp'
    try:
        req = urllib.request.Request(
            entry['url'], headers={'User-Agent': 'fed2rc-mv-check/1.0'})
        with urllib.request.urlopen(req, timeout=180) as resp, \
                open(tmp, 'wb') as out:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)
    except Exception as e:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise DownloadError(f"download {entry['filename']}: {e!r}")
    if os.path.getsize(tmp) != entry['size_bytes'] or md5_of(tmp) != want_md5:
        os.remove(tmp)
        raise DownloadError(f"size/MD5 mismatch after download: "
                            f"{entry['filename']}")
    os.replace(tmp, path)
    return path


def parse_ts(path):
    """Parse a multivariate .ts file -> (X float64 [n,ch,L], labels, header).

    Format: header tags until @data; each case is one line of
    channel series separated by ':', values comma-separated, last
    ':'-field is the class label. Missing codes ('?'/empty) become NaN
    here and are rejected by the finite check in load_dataset (clean
    subset: no imputation). Any structural surprise raises DatasetError.
    """
    with open(path, encoding='utf-8-sig') as f:
        lines = f.read().splitlines()
    header = {}
    data_start = None
    for i, line in enumerate(lines):
        s = line.strip()
        if not s or s.startswith('#'):
            continue
        if s.lower() == '@data':
            data_start = i + 1
            break
        if s.startswith('@'):
            parts = s[1:].split(None, 1)
            header[parts[0].lower()] = parts[1].strip() if len(parts) > 1 else ''
    if data_start is None:
        raise DatasetError(f'{os.path.basename(path)}: no @data section')
    if header.get('classlabel', '').lower().startswith('false'):
        raise DatasetError(f'{os.path.basename(path)}: @classlabel false')
    cases, labels = [], []
    n_ch = length = None
    for ln, line in enumerate(lines[data_start:], start=data_start + 1):
        s = line.strip()
        if not s or s.startswith('#'):
            continue
        fields = s.split(':')
        if len(fields) < 2:
            raise DatasetError(f'{os.path.basename(path)} line {ln}: '
                               f'no label field')
        label = fields[-1].strip().strip('\'"')
        if not label:
            raise DatasetError(f'{os.path.basename(path)} line {ln}: '
                               f'empty label')
        chans = []
        for ch in fields[:-1]:
            ch = ch.strip()
            if ch.endswith(','):
                ch = ch[:-1]
            vals = []
            for tok in ch.split(','):
                tok = tok.strip()
                if tok in ('?', ''):
                    vals.append(np.nan)
                else:
                    try:
                        vals.append(float(tok))
                    except ValueError:
                        raise DatasetError(
                            f'{os.path.basename(path)} line {ln}: '
                            f'non-numeric value {tok!r}')
            chans.append(vals)
        if n_ch is None:
            n_ch, length = len(chans), len(chans[0])
        if len(chans) != n_ch or any(len(c) != length for c in chans):
            raise DatasetError(
                f'{os.path.basename(path)} line {ln}: channels/length '
                f'({len(chans)}, {[len(c) for c in chans]}) != '
                f'({n_ch}, {length}); unequal-length not in protocol')
        cases.append(chans)
        labels.append(label)
    if not cases:
        raise DatasetError(f'{os.path.basename(path)}: no cases')
    return np.array(cases, dtype=float), labels, header


def load_dataset(name, urls):
    """Download-if-missing, parse, verify against the frozen table."""
    entry = urls[name]
    paths = {split: ensure_file(entry['files'][split])
             for split in ('TRAIN', 'TEST')}
    X, y_lab, hdr_tr = parse_ts(paths['TRAIN'])
    Xt, yt_lab, _ = parse_ts(paths['TEST'])
    n_tr, ch, length, n_cls = EXPECTED[name]
    problems = []
    if X.shape != (n_tr, ch, length):
        problems.append(f'train shape {X.shape} != {(n_tr, ch, length)}')
    if Xt.shape[1:] != (ch, length):
        problems.append(f'test channels/length {Xt.shape[1:]} != {(ch, length)}')
    classes = sorted(set(y_lab))
    if len(classes) != n_cls:
        problems.append(f'train classes {len(classes)} != {n_cls}')
    unseen = sorted(set(yt_lab) - set(classes))
    if unseen:
        problems.append(f'test labels unseen in train: {unseen}')
    if not (np.isfinite(X).all() and np.isfinite(Xt).all()):
        problems.append('non-finite/missing values present (clean subset '
                        'expected; no imputation in protocol)')
    sl = hdr_tr.get('serieslength', '')
    if sl.isdigit() and int(sl) != length:
        problems.append(f'@serieslength {sl} != {length}')
    if hdr_tr.get('univariate', '').lower() == 'true' and ch > 1:
        problems.append('@univariate true but channels > 1')
    if problems:
        raise DatasetError(f'{name}: ' + '; '.join(problems))
    mp = {c: i for i, c in enumerate(classes)}
    y = np.array([mp[c] for c in y_lab])
    yt = np.array([mp[c] for c in yt_lab])
    meta = dict(n_train=int(X.shape[0]), n_test=int(Xt.shape[0]),
                channels=ch, length=length, classes=classes,
                doi=entry.get('doi'), licence=entry.get('licence'))
    return X, y, Xt, yt, len(classes), meta


def _deep_equal(a, b):
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_deep_equal(x, y) for x, y in zip(a, b))
    try:
        return bool(np.array_equal(np.asarray(a), np.asarray(b)))
    except Exception:
        return bool(a == b)


def _to_numpy(Z):
    return Z.to_numpy() if hasattr(Z, 'to_numpy') else np.asarray(Z, dtype=float)


def features_mv(X, Xt, idx, seed):
    """MiniRocketMultivariate K=924, per-client fit, mean parameters[4].

    Smoke asserts (protocol): parameters[0:4] identical across clients,
    biases shape (924,), Z/Zt shapes (n,924), finite, within [0,1].
    AssertionError propagates and halts the run.
    """
    assert X.shape[2] >= 9, f'series length {X.shape[2]} < 9'
    model = MiniRocketMultivariate(num_kernels=K, random_state=seed)
    biases, ref_params = [], None
    for i in idx:
        model.fit(X[i])
        params = model.parameters
        assert len(params) == 5, f'parameters tuple length {len(params)} != 5'
        assert np.shape(params[4]) == (K,), \
            f'biases shape {np.shape(params[4])} != ({K},)'
        if ref_params is None:
            ref_params = params
        else:
            for j in range(4):
                assert _deep_equal(params[j], ref_params[j]), \
                    f'parameters[{j}] differs across clients (seed {seed})'
        biases.append(np.asarray(params[4], dtype=float).copy())
    model.parameters = tuple(ref_params[:4]) + (np.mean(biases, axis=0).astype(ref_params[4].dtype),)
    Z = _to_numpy(model.transform(X))
    Zt = _to_numpy(model.transform(Xt))
    assert Z.shape == (len(X), K), f'Z shape {Z.shape} != {(len(X), K)}'
    assert Zt.shape == (len(Xt), K), f'Zt shape {Zt.shape} != {(len(Xt), K)}'
    assert np.isfinite(Z).all() and np.isfinite(Zt).all(), 'non-finite Z'
    z_min = float(min(Z.min(), Zt.min()))
    z_max = float(max(Z.max(), Zt.max()))
    assert z_min >= -1e-12 and z_max <= 1 + 1e-12, \
        f'Z outside [0,1]: [{z_min}, {z_max}]'
    return Z, Zt, dict(z_min=z_min, z_max=z_max)


def main():
    if len(sys.argv) != 3:
        print('usage: python run13_mv.py <shard> <nsh>', file=sys.stderr)
        return 2
    shard, nsh = int(sys.argv[1]), int(sys.argv[2])
    t0 = time.time()
    with open(URLS_PATH) as f:
        urls = {d['dataset']: d for d in json.load(f)['datasets']}
    assert sorted(urls) == sorted(DS), 'multivariate_urls.json != frozen DS'
    with open(TOL_PATH) as f:
        tol = json.load(f)
    path = os.path.join(BASE, f'results13_mv_shard{shard}.json')
    if os.path.exists(path):
        state = json.load(open(path))
    else:
        state = dict(rows=[], failures=[], done_splits=[], done_datasets=[],
                     meta=dict(protocol='protocol_multivariate_frozen.md',
                               shard=shard, nsh=nsh, datasets=DS,
                               created_unix=time.time()))
    rows, failures = state['rows'], state['failures']
    done_splits = set(state['done_splits'])
    done_datasets = set(state['done_datasets'])
    print('resume rows', len(rows), 'failures', len(failures),
          'done_datasets', sorted(done_datasets), flush=True)

    def checkpoint():
        state['done_splits'] = sorted(done_splits)
        state['done_datasets'] = sorted(done_datasets)
        dump(state, path)

    for di, d in enumerate(DS):
        if di % nsh != shard or d in done_datasets:
            continue
        try:
            X, y, Xt, yt, C, dmeta = load_dataset(d, urls)
        except DownloadError as e:
            # recorded and skipped now; NOT marked done, rerun retries it
            failures.append(dict(type='download', ds=d, reason=str(e)))
            checkpoint()
            print('DOWNLOAD-FAIL', d, e, flush=True)
            continue
        except DatasetError as e:
            failures.append(dict(type='dataset', ds=d, reason=str(e)))
            done_datasets.add(d)
            checkpoint()
            print('DATASET-FAIL', d, e, flush=True)
            continue
        print('loaded', d, dmeta, flush=True)
        for seed in SEEDS:
            for dc, (dist, beta) in enumerate(DISTS):
                key = f'{d}|{seed}|{dist}'
                if key in done_splits:
                    continue
                try:
                    idx = R4.partition(y, N, beta,
                                       np.random.default_rng(5000 + seed * 10 + dc),
                                       MIN_CLIENT)
                except RuntimeError as e:
                    # pre-stated rule: record and skip this split only
                    failures.append(dict(type='partition', ds=d, seed=seed,
                                         dist=dist, beta=beta, reason=str(e)))
                    done_splits.add(key)
                    checkpoint()
                    print('PARTITION-FAIL', key, flush=True)
                    continue
                try:
                    Z, Zt, zmeta = features_mv(X, Xt, idx, seed)
                except AssertionError as e:
                    failures.append(dict(type='smoke', ds=d, seed=seed,
                                         dist=dist, reason=str(e)))
                    checkpoint()
                    raise  # smoke failure halts the whole run (protocol)
                base = R.stats(Z, y, idx, C)
                counts = np.stack([c[3] for c in base])  # clients x classes
                b_active = int(((counts >= 3).sum(axis=0) >= 5).sum())
                base_feas = [R5.feas_psd(c, C_expected=C) for c in base]  # C: trusted dataset metadata
                base_joint = [R8.joint_stats(c[0], c[1], c[3], C_expected=C) for c in base]
                for kind, frac in CONDS:
                    mal = []
                    if frac:
                        r = np.random.default_rng(6000 + seed * 100
                                                  + int(frac * 100) + N)
                        mal = sorted(r.choice(N, round(frac * N),
                                              replace=False).tolist())
                    feas, meta = list(base_feas), {}
                    if kind == 'honest':
                        cl = base
                    else:
                        r = np.random.default_rng(7000 + seed * 1000
                                                  + int(frac * 100) * 10
                                                  + R4.KC[kind])
                        cl, meta = R4.attack(base, mal, kind, Z, y, idx, C, r)
                        for i in mal:
                            feas[i] = R5.feas_psd(cl[i], C_expected=C)
                    jst = list(base_joint)
                    for i in mal:
                        assert np.array_equal(np.asarray(cl[i][3], float),
                                              np.asarray(base[i][3], float)) \
                            and cl[i][2] == base[i][2], (kind, d, seed, dist, i)
                        jst[i] = R8.joint_stats(cl[i][0], cl[i][1], base[i][3], C_expected=C)
                    jfl = [R8.flags(s, tol) for s in jst]
                    feas_j = [VAL.combine_bound_feas_joint(
                                  feas[i], jst[i], jfl[i], cl[i], base[i][3], K, C)
                              for i in range(N)]
                    meths = R4.get_methods(cl, mal, full=False, extra=False, C_expected=C)
                    meths.pop('ours', None)
                    for nm, fl in [('combined', feas),
                                   ('combined_joint', feas_j)]:
                        t = time.time()
                        w, rs, _, _ = R6.combined_w(cl, fl, C_expected=C)
                        meths[nm] = (R.agg(cl, w, C_expected=C), w, rs, time.time() - t)
                    for meth in METHODS:
                        (A, B), w, reasons, ta = meths[meth]
                        try:
                            pred = R4.solve_pred(A, B, Zt, C_expected=C)
                            _acc = float(accuracy_score(yt, pred))
                            _f1 = float(f1_score(yt, pred, average='macro',
                                                 zero_division=0)); _fail = None
                        except Exception as exc:
                            _acc = _f1 = None
                            _fail = (reasons.get('baseline_failure')
                                     if isinstance(reasons, dict) else None) \
                                or VAL.failure_record(exc)
                        _row = dict(
                            ds=d, seed=seed, dist=dist, N=N, cond=kind,
                            frac=frac, method=meth,
                            acc=_acc, f1=_f1,
                            mal=list(mal),
                            weights=np.asarray(w, float).tolist(),
                            reasons=reasons, meta=meta, t_agg=float(ta),
                            joint_flags=jfl if meth == 'combined_joint' else None,
                            b_active_classes=b_active, C=C,
                            client_sizes=[int(len(i)) for i in idx],
                            z_min=zmeta['z_min'], z_max=zmeta['z_max'])
                        if _fail: _row['failure'] = _fail
                        rows.append(_row)
                done_splits.add(key)
                checkpoint()
                print(d, seed, dist, 'rows', len(rows),
                      round(time.time() - t0), flush=True)
        done_datasets.add(d)
        checkpoint()
        print('checkpoint', d, len(rows), round(time.time() - t0), flush=True)
    dump(dict(peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              wall=time.time() - t0, shard=shard, rows=len(rows),
              failures=failures),
         os.path.join(BASE, f'mv_times_shard{shard}.json'))
    print('DONE', shard, len(rows), 'failures', len(failures),
          round(time.time() - t0), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
