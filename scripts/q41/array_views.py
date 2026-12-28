#!/usr/bin/env python3
"""Materialize or verify complete field views while retaining original arrays.

Design: docs/design/03-design-driving-inference-acceptance.md.
No dtype conversion, unit conversion, tolerance selection or model execution.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

# Isolated Python omits the script directory from the module search path.
if __name__ == '__main__' and not __package__ and (sys.flags.isolated or getattr(sys.flags, 'safe_path', False)):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

if __package__:
    from .acceptance_common import fields, mapping, require, run_cli, sha256, text
else:
    from acceptance_common import fields, mapping, require, run_cli, sha256, text


def declarations(spec):
    fields(spec, ['schema', 'basis', 'arrays', 'passthrough'], name='field-map')
    require(spec['schema'] == 'driving-array-field-map/v1', 'FIELD_MAP_SCHEMA_INVALID')
    text(spec['basis'], 'field-map.basis')
    split = mapping(spec['arrays'], 'field-map.arrays')
    keep = spec['passthrough']
    require(type(keep) is list and len(keep) == len(set(keep)), 'FIELD_MAP_PASSTHROUGH_INVALID')
    for name in keep:
        text(name, 'field-map.passthrough')
    require(not (set(split) & set(keep)) and bool(split or keep), 'FIELD_MAP_NAME_COLLISION')
    names = set(split) | set(keep)
    views = set()
    for name, rule in split.items():
        text(name, 'field-map.array')
        fields(rule, ['axis', 'groups'], name='field-map.array.' + name)
        require(type(rule['axis']) is int and rule['axis'] >= 0, 'FIELD_MAP_AXIS_INVALID')
        groups = rule['groups']
        require(type(groups) is list and bool(groups), 'FIELD_MAP_GROUPS_INVALID')
        for group in groups:
            fields(group, ['name', 'indices'], name='field-map.group')
            view = text(group['name'], 'field-map.group.name')
            require(view not in names | views, 'FIELD_MAP_NAME_COLLISION')
            indices = group['indices']
            require(type(indices) is list and indices and all(type(i) is int and i >= 0 for i in indices),
                    'FIELD_MAP_INDICES_INVALID')
            views.add(view)
    return split, set(keep), views


def _array(value):
    require(isinstance(value, np.ndarray) and value.dtype.kind in 'biuf' and value.size > 0,
            'FIELD_MAP_NONEMPTY_NUMERIC_ARRAY_REQUIRED')


def _derived(arrays, split):
    derived = {}
    for name, rule in split.items():
        original = arrays[name]
        axis = rule['axis']
        require(axis < original.ndim, 'FIELD_MAP_AXIS_INVALID')
        indices = [i for group in rule['groups'] for i in group['indices']]
        require(sorted(indices) == list(range(original.shape[axis])), 'FIELD_MAP_INCOMPLETE_OR_OVERLAPPING')
        for group in rule['groups']:
            # np.take normalizes nonnative byte order on some NumPy versions;
            # indexed assignment into same-dtype storage retains original bits.
            selector = [slice(None)] * original.ndim
            selector[axis] = group['indices']
            value = original[tuple(selector)]
            target = np.empty(value.shape, dtype=original.dtype)
            target[...] = value
            derived[group['name']] = target
    return derived


def project(arrays, spec):
    """Return raw plus all declared views; caller owns task-local output files."""
    split, keep, _ = declarations(spec)
    require(set(arrays) == set(split) | keep, 'FIELD_MAP_SOURCE_NAMES_CHANGED')
    for value in arrays.values():
        _array(value)
    result = {name: value.copy() for name, value in arrays.items()}
    result.update(_derived(arrays, split))
    return result


def verify(arrays, spec):
    """Check a retained-raw NPZ including every required view, byte for byte."""
    split, keep, views = declarations(spec)
    require(set(arrays) == set(split) | keep | views, 'FIELD_MAP_SOURCE_NAMES_CHANGED')
    for value in arrays.values():
        _array(value)
    original = {name: arrays[name] for name in set(split) | keep}
    for name, expected in _derived(original, split).items():
        actual = arrays[name]
        require(actual.dtype.str == expected.dtype.str, 'FIELD_VIEW_DTYPE_CHANGED')
        require(actual.shape == expected.shape, 'FIELD_VIEW_SHAPE_CHANGED')
        require(actual.tobytes(order='C') == expected.tobytes(order='C'), 'FIELD_VIEW_BYTES_CHANGED')
    return dict(status='PASSED', diagnostic_arrays=sorted(split), comparison_arrays=sorted(keep | views),
                original_array_count=len(split) + len(keep), view_count=len(views),
                field_count=sum(arrays[name].shape[rule['axis']] for name, rule in split.items()))


def read_arrays(path):
    with np.load(path, allow_pickle=False) as bundle:
        require(len(bundle.files) == len(set(bundle.files)), 'DUPLICATE_ARRAY_NAMES')
        return {name: bundle[name] for name in bundle.files}


def process(request, base, evidence, output):
    fields(request, ['schema', 'identity', 'criterion_source', 'mode', 'arrays', 'field_map'], name='array-views-request')
    require(request['schema'] == 'driving-array-views/v1', 'ARRAY_VIEWS_SCHEMA_INVALID')
    require(request['mode'] in ('prepare', 'verify'), 'ARRAY_VIEWS_MODE_INVALID')
    source = evidence.reference(request['arrays'], base)
    map_path = evidence.reference(request['field_map'], base)
    spec = evidence.read_json(map_path)
    original = read_arrays(source)
    projected = project(original, spec) if request['mode'] == 'prepare' else original
    result = verify(projected, spec)
    if request['mode'] == 'prepare':
        destination = output / 'arrays.npz'
        with destination.open('xb') as stream:
            np.savez(stream, **projected)
        result['arrays'] = dict(path=str(destination), bytes=destination.stat().st_size, sha256=sha256(destination))
    result.update(mode=request['mode'], source=evidence.files[str(source)], field_map=evidence.files[str(map_path)],
                  model_executed=False, execution_proof_created=False)
    return result


if __name__ == '__main__':
    sys.exit(run_cli(process, 'driving-array-views-result/v1', include_output=True))
