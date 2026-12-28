#!/usr/bin/env python3
"""Compare complete named NPZ arrays under a fixed, evidence-bound plan."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

# Isolated Python omits the script directory from the module search path.
if __name__ == '__main__' and not __package__ and (sys.flags.isolated or getattr(sys.flags, 'safe_path', False)):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

if __package__:
    from .acceptance_common import digest, fields, finite, mapping, require, run_cli, sample_ids, text
    from .array_views import verify as verify_views
else:
    from acceptance_common import digest, fields, finite, mapping, require, run_cli, sample_ids, text
    from array_views import verify as verify_views


def read_bundle(ref, base, evidence):
    manifest_path = evidence.reference(ref, base)
    value = evidence.read_json(manifest_path)
    fields(value, ['schema', 'boundary', 'sample_ids', 'context', 'npz', 'layouts'], ['provenance'], 'array-bundle')
    require(value['schema'] == 'driving-array-bundle/v1', 'ARRAY_BUNDLE_SCHEMA_UNSUPPORTED')
    text(value['boundary'], 'boundary')
    sample_ids(value['sample_ids'], 'bundle.sample_ids')
    context = mapping(value['context'], 'bundle.context')
    for key in ['model_id', 'model_variant']:
        text(context.get(key), 'bundle.context.' + key)
    for key in ['weights_sha256', 'input_fingerprint']:
        context[key] = digest(context.get(key), 'bundle.context.' + key)
    layouts = mapping(value['layouts'], 'bundle.layouts')
    for name, layout in layouts.items():
        text(name, 'array-name'); text(layout, 'array-layout')
    payload = evidence.reference(value['npz'], manifest_path.parent)
    return value, payload


def policy(value, name):
    mapping(value, 'array-policy.' + name)
    kind = value.get('kind')
    require(kind in ['continuous', 'discrete'], 'ARRAY_KIND_UNSUPPORTED:' + name)
    optional = ['dtype_policy', 'dtype_rationale', 'nonfinite_policy', 'nonfinite_rationale', 'allow_empty', 'empty_rationale']
    fields(value, ['kind', 'rtol', 'atol'] if kind == 'continuous' else ['kind'], optional, 'array-policy.' + name)
    result = dict(value)
    if kind == 'continuous':
        result['rtol'] = finite(value['rtol'], name + '.rtol', True)
        result['atol'] = finite(value['atol'], name + '.atol', True)
    result.setdefault('dtype_policy', 'same')
    require(result['dtype_policy'] in ['same', 'floating'], 'DTYPE_POLICY_UNSUPPORTED:' + name)
    if result['dtype_policy'] == 'floating':
        text(result.get('dtype_rationale'), name + '.dtype_rationale')
    result.setdefault('nonfinite_policy', 'reject')
    require(result['nonfinite_policy'] in ['reject', 'matching_inf'], 'NONFINITE_POLICY_UNSUPPORTED:' + name)
    if result['nonfinite_policy'] == 'matching_inf':
        text(result.get('nonfinite_rationale'), name + '.nonfinite_rationale')
    result.setdefault('allow_empty', False)
    require(type(result['allow_empty']) is bool, 'ALLOW_EMPTY_BOOLEAN_REQUIRED:' + name)
    if result['allow_empty']:
        text(result.get('empty_rationale'), name + '.empty_rationale')
    return result


def scalar(value):
    value = value.item() if hasattr(value, 'item') else value
    if isinstance(value, float) and not math.isfinite(value):
        return 'NaN' if math.isnan(value) else ('+Inf' if value > 0 else '-Inf')
    if isinstance(value, int) and abs(value) > 2**53:
        return str(value)
    return value


def compare_array(name, current, reference, current_layout, reference_layout, rule):
    row = {'name': name, 'current_shape': list(current.shape), 'reference_shape': list(reference.shape),
           'current_dtype': str(current.dtype), 'reference_dtype': str(reference.dtype),
           'current_layout': current_layout, 'reference_layout': reference_layout, 'policy': rule,
           'total_elements': int(current.size)}
    for condition, reason in [(current.shape == reference.shape, 'SHAPE_MISMATCH'),
                              (current_layout == reference_layout, 'LAYOUT_MISMATCH'),
                              (current.dtype == reference.dtype or rule['dtype_policy'] == 'floating', 'DTYPE_MISMATCH')]:
        if not condition:
            return dict(row, status='FAILED', reason=reason)
    require(current.dtype.kind in 'biuf' and reference.dtype.kind in 'biuf', 'NUMERIC_ARRAY_REQUIRED:' + name)
    require(current.dtype.itemsize <= 8 and reference.dtype.itemsize <= 8, 'ARRAY_DTYPE_WIDER_THAN_COMPARISON_SUPPORT:' + name)
    if rule['dtype_policy'] == 'floating':
        require(current.dtype.kind == reference.dtype.kind == 'f', 'FLOATING_CAST_REQUIRES_FLOAT_ARRAYS:' + name)
    if rule['kind'] == 'continuous':
        require(current.dtype.kind == reference.dtype.kind == 'f', 'CONTINUOUS_REQUIRES_FLOAT_ARRAYS:' + name)
    if current.size == 0:
        if rule['allow_empty']:
            return dict(row, status='PASSED', mismatch_count=0, empty_explicitly_allowed=True,
                        finite_pairs=0, first_mismatches=[], max_abs_error=None, max_relative_error=None)
        return dict(row, status='FAILED', reason='EMPTY_ARRAY_REQUIRES_EXPLICIT_POLICY')

    # Original shape/layout/dtype were checked above. Flattening here only chunks
    # corresponding coordinates for arithmetic; it does not permit reshape.
    a = current.ravel(order='C')
    b = reference.ravel(order='C')
    mismatch_count = 0
    finite_pairs = 0
    current_nan = reference_nan = current_inf = reference_inf = 0
    max_abs_error = 0.0 if rule['kind'] == 'continuous' else None
    max_relative_error = 0.0 if rule['kind'] == 'continuous' else None
    relative_error_overflow = False
    zero_reference_error_count = 0
    examples = []
    for start in range(0, current.size, 65536):
        aa, bb = a[start:start + 65536], b[start:start + 65536]
        fa, fb = np.isfinite(aa), np.isfinite(bb)
        na, nb = np.isnan(aa), np.isnan(bb)
        ia, ib = np.isinf(aa), np.isinf(bb)
        current_nan += int(na.sum()); reference_nan += int(nb.sum())
        current_inf += int(ia.sum()); reference_inf += int(ib.sum())
        both_finite = fa & fb
        finite_pairs += int(both_finite.sum())
        bad = na | nb
        if rule['nonfinite_policy'] == 'matching_inf':
            bad |= (ia != ib) | (ia & ib & (aa != bb))
        else:
            bad |= ia | ib
        if rule['kind'] == 'discrete':
            bad |= both_finite & (aa != bb)
        elif both_finite.any():
            xa = aa[both_finite].astype(np.float64)
            xb = bb[both_finite].astype(np.float64)
            with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
                error = np.abs(xa - xb)
                allowance = rule['atol'] + rule['rtol'] * np.abs(xb)
            require(np.isfinite(error).all() and np.isfinite(allowance).all(), 'COMPARISON_ARITHMETIC_OUT_OF_RANGE:' + name)
            max_abs_error = max(max_abs_error, float(error.max()))
            positive = np.abs(xb) > 0
            if positive.any():
                with np.errstate(over='ignore', divide='ignore'):
                    relative = error[positive] / np.abs(xb[positive])
                if not np.isfinite(relative).all():
                    relative_error_overflow = True
                else:
                    max_relative_error = max(max_relative_error, float(relative.max()))
            zero_reference_error_count += int(((xb == 0) & (error > 0)).sum())
            bad[both_finite] |= error > allowance
        mismatch_count += int(bad.sum())
        if len(examples) < 10:
            for offset in np.flatnonzero(bad)[:10 - len(examples)]:
                flat_index = start + int(offset)
                examples.append({'index': [int(n) for n in np.unravel_index(flat_index, current.shape)],
                                 'current': scalar(aa[offset]), 'reference': scalar(bb[offset])})
    if relative_error_overflow or zero_reference_error_count:
        max_relative_error = None
    if rule['kind'] == 'continuous' and finite_pairs == 0:
        max_abs_error = max_relative_error = None
    return dict(row, status='FAILED' if mismatch_count else 'PASSED', mismatch_count=mismatch_count,
                finite_pairs=finite_pairs, current_nan=current_nan, reference_nan=reference_nan,
                current_inf=current_inf, reference_inf=reference_inf, first_mismatches=examples,
                max_abs_error=max_abs_error, max_relative_error=max_relative_error,
                relative_error_overflow=relative_error_overflow, zero_reference_error_count=zero_reference_error_count)


def compare(request, base, evidence):
    """Compare evidence-bound arrays without reshape, omissions or default tolerances."""
    fields(request, ['schema', 'identity', 'criterion_source', 'current', 'reference', 'arrays'], ['field_map'], name='array-request')
    require(request['schema'] == 'driving-array-comparison/v1', 'ARRAY_REQUEST_SCHEMA_UNSUPPORTED')
    policies = mapping(request['arrays'], 'arrays')
    require(bool(policies), 'NONEMPTY_ARRAY_POLICIES_REQUIRED')
    rules = {text(name, 'array-name'): policy(rule, name) for name, rule in policies.items()}
    current, current_path = read_bundle(request['current'], base, evidence)
    reference, reference_path = read_bundle(request['reference'], base, evidence)
    differences = []
    for field in ['boundary', 'sample_ids']:
        if current[field] != reference[field]:
            differences.append({'field': field, 'current': current[field], 'reference': reference[field]})
    for field in ['model_id', 'model_variant', 'weights_sha256', 'input_fingerprint']:
        if current['context'][field] != reference['context'][field]:
            differences.append({'field': field, 'current': current['context'][field], 'reference': reference['context'][field]})
    if differences:
        return {'status': 'INCOMPARABLE', 'differences': differences, 'arrays': [], 'numerical_arrays_compared': 0}

    with np.load(current_path, allow_pickle=False) as a, np.load(reference_path, allow_pickle=False) as b:
        require(len(a.files) == len(set(a.files)) and len(b.files) == len(set(b.files)), 'DUPLICATE_ARRAY_NAMES')
        require(bool(a.files) and bool(b.files), 'NONEMPTY_ARRAY_BUNDLE_REQUIRED')
        names_a, names_b = set(a.files), set(b.files)
        if names_a != names_b:
            return {'status': 'FAILED', 'reason': 'OUTPUT_NAMES_MISMATCH', 'current_names': sorted(names_a), 'reference_names': sorted(names_b), 'arrays': []}
        require(set(current['layouts']) == names_a and set(reference['layouts']) == names_b, 'LAYOUTS_MUST_COVER_EXACT_OUTPUT_NAMES')
        compared = names_a
        field_views = None
        if 'field_map' in request:
            spec_path = evidence.reference(request['field_map'], base)
            spec = evidence.read_json(spec_path)
            left, right = verify_views({name:a[name] for name in a.files}, spec), verify_views({name:b[name] for name in b.files}, spec)
            compared = set(left['comparison_arrays'])
            require(compared == set(right['comparison_arrays']), 'FIELD_MAP_SOURCE_NAMES_CHANGED')
            require(all(current['layouts'][name] == reference['layouts'][name]
                        for name in left['diagnostic_arrays']), 'FIELD_MAP_RAW_LAYOUT_CHANGED')
            field_views = dict(field_map=evidence.files[str(spec_path)], current=left, reference=right)
        require(set(rules) == compared, 'POLICIES_MUST_COVER_EXACT_OUTPUT_NAMES')
        rows = [compare_array(name, a[name], b[name], current['layouts'][name], reference['layouts'][name], rules[name]) for name in sorted(compared)]
    return {'status': 'PASSED' if all(row['status'] == 'PASSED' for row in rows) else 'FAILED',
            'boundary': current['boundary'], 'sample_ids': current['sample_ids'], 'context': current['context'],
            'arrays': rows, 'arrays_examined': len(rows), **({'field_views':field_views} if field_views is not None else {}),
            'numerical_arrays_compared': sum(row.get('total_elements', 0) > 0 and 'mismatch_count' in row for row in rows)}


if __name__ == '__main__':
    sys.exit(run_cli(compare, 'driving-array-comparison-result/v1'))
