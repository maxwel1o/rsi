"""Shared local evidence handling for driving acceptance comparisons."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from datetime import datetime, timezone


class AcceptanceError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise AcceptanceError(message)


def mapping(value, name):
    require(isinstance(value, dict), name + ':OBJECT_REQUIRED')
    return value


def fields(value, required, optional=(), name='object'):
    mapping(value, name)
    require(set(required) <= set(value), name + ':MISSING_FIELDS:' + ','.join(sorted(set(required) - set(value))))
    require(set(value) <= set(required) | set(optional), name + ':UNKNOWN_FIELDS:' + ','.join(sorted(set(value) - set(required) - set(optional))))


def text(value, name):
    require(isinstance(value, str) and bool(value.strip()), name + ':NONEMPTY_TEXT_REQUIRED')
    return value


def digest(value, name):
    require(isinstance(value, str) and re.fullmatch(r'[0-9a-fA-F]{64}', value) is not None, name + ':SHA256_REQUIRED')
    return value.lower()


def finite(value, name, nonnegative=False):
    require(isinstance(value, (int, float)) and not isinstance(value, bool), name + ':NUMBER_REQUIRED')
    try:
        result = float(value)
    except (ValueError, OverflowError) as error:
        raise AcceptanceError(name + ':NUMBER_OUT_OF_RANGE') from error
    require(math.isfinite(result), name + ':FINITE_NUMBER_REQUIRED')
    require(not nonnegative or result >= 0, name + ':NONNEGATIVE_REQUIRED')
    return result


def sample_ids(value, name):
    require(isinstance(value, list) and bool(value), name + ':NONEMPTY_SAMPLE_IDS_REQUIRED')
    for item in value:
        text(item, name + '.item')
    require(len(value) == len(set(value)), name + ':DUPLICATE_SAMPLE_ID')
    return value


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def strict_json(content):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'DUPLICATE_JSON_KEY:' + key)
            result[key] = value
        return result

    def constant(value):
        raise AcceptanceError('NONSTANDARD_JSON_NUMBER:' + value)

    def floating(value):
        result = float(value)
        require(math.isfinite(result), 'JSON_FLOAT_OUT_OF_RANGE:' + value)
        return result

    return json.loads(content, object_pairs_hook=pairs, parse_constant=constant, parse_float=floating)


def write_json(path, value):
    content = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(content)


class Evidence:
    def __init__(self):
        self.files = {}

    def pin(self, path, expected=None):
        path = Path(path).resolve(strict=True)
        require(path.is_file(), 'INPUT_FILE_REQUIRED:' + str(path))
        actual = sha256(path)
        if expected is not None:
            require(actual == digest(expected, 'input.sha256'), 'INPUT_HASH_MISMATCH:' + str(path))
        record = {'path': str(path), 'bytes': path.stat().st_size, 'sha256': actual}
        if str(path) in self.files:
            require(self.files[str(path)] == record, 'INPUT_CHANGED_DURING_COMPARISON:' + str(path))
        self.files[str(path)] = record
        return path

    def reference(self, ref, base):
        fields(ref, ['path', 'sha256'], ['bytes'], 'file-reference')
        name = text(ref['path'], 'file-reference.path')
        path = self.pin(Path(base) / name, ref['sha256'])
        if 'bytes' in ref:
            require(type(ref['bytes']) is int and ref['bytes'] >= 0, 'file-reference.bytes:INTEGER_REQUIRED')
            require(path.stat().st_size == ref['bytes'], 'INPUT_SIZE_MISMATCH:' + str(path))
        return path

    def read_json(self, path):
        path = self.pin(path)
        content = path.read_bytes()
        require(hashlib.sha256(content).hexdigest() == self.files[str(path)]['sha256'], 'INPUT_CHANGED_DURING_READ:' + str(path))
        return strict_json(content)

    def verify(self):
        for name, record in self.files.items():
            path = Path(name)
            require(path.is_file() and path.stat().st_size == record['bytes'] and sha256(path) == record['sha256'], 'INPUT_CHANGED_DURING_COMPARISON:' + name)


def run_cli(compare, result_schema, *, include_output=False, require_identity=True):
    parser = argparse.ArgumentParser(description=compare.__doc__)
    parser.add_argument('--request', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    if not output.parent.is_dir():
        parser.error('EXISTING_OUTPUT_PARENT_REQUIRED')
    try:
        output.mkdir(exist_ok=False)
    except FileExistsError:
        parser.error('OUTPUT_EXISTS_USE_NEW_RESULT_DIRECTORY')

    evidence = Evidence()
    result = {}
    identity = None
    request_hash = None
    try:
        request_path = Path(args.request).resolve(strict=True)
        request = evidence.read_json(request_path)
        mapping(request, 'request')
        if require_identity or request.get('identity') is not None:
            identity = mapping(request.get('identity'), 'identity')
            fields(identity, ['task_id', 'attempt_id', 'candidate_id'], name='identity')
            for key, value in identity.items():
                text(value, 'identity.' + key)
        text(request.get('criterion_source'), 'criterion_source')
        request_hash = evidence.files[str(request_path)]['sha256']
        (output / 'request.json').write_bytes(request_path.read_bytes())
        write_json(output / 'intent.json', {'request_sha256': request_hash, 'identity': identity, 'request_schema': request.get('schema'), 'scope': 'local comparison of supplied evidence only'})
        result = (compare(request, request_path.parent, evidence, output) if include_output
                  else compare(request, request_path.parent, evidence))
        mapping(result, 'comparison-result')
        text(result.get('status'), 'comparison-result.status')
        evidence.verify()
    except Exception as error:
        result = {'status': 'ERROR', 'error': type(error).__name__ + ': ' + str(error)}
    metadata = dict(schema=result_schema, identity=identity, request_sha256=request_hash,
                    checked_at=datetime.now(timezone.utc).isoformat(), inputs=list(evidence.files.values()),
                    scope='Supplied comparison boundary only; does not prove model/evaluator execution or full task acceptance')
    result.update(metadata)
    try:
        write_json(output / 'result.json', result)
    except (TypeError, ValueError) as error:
        # write_json serializes before opening the new file. Unsupported values
        # must not turn an unpersisted PASSED payload into a successful check.
        result = dict(metadata, status='ERROR', error=type(error).__name__ + ': RESULT_SERIALIZATION_FAILED')
        write_json(output / 'result.json', result)
    print(json.dumps({'status': result['status'], 'result': str(output / 'result.json')}, ensure_ascii=False))
    return {'PASSED': 0, 'MEASURED': 0, 'FAILED': 1, 'ERROR': 2, 'INCOMPARABLE': 3}.get(result['status'], 2)
