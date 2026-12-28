"""Pure existing formal-run metadata checks; no execution, files or backend.

Authoritative source. Run Skill carries an identical standalone copy; the
portable package builder rejects drift. Error codes retain Runtime semantics.
Design: docs/design/03-design-driving-inference-adaptation.md.
"""
import json


def require(value, code):
    if not value:
        raise ValueError(code)


def text(value, limit=4096):
    return type(value) is str and 0 < len(value) <= limit and not any(ord(c) < 32 for c in value)


def validate_run_metadata(layouts, samples):
    valid_samples = (type(samples) is list and 0 < len(samples) <= 512
        and all(text(sample, 256) for sample in samples) and len(samples) == len(set(samples)))
    require(type(layouts) is dict and 0 < len(layouts) <= 128
            and all(text(name, 256) and text(layout, 256) for name, layout in layouts.items())
            and valid_samples, 'DRIVING_RUN_OUTPUT_SCOPE_INVALID')


def build_run_scope(checks, sample_ids=None):
    """Preserve the frozen ordering of the run and of each named array separately."""
    error = 'RUN_CONTRACT_FROZEN_SCOPE_CONFLICT'
    layouts, members = {}, {}
    for rule in checks:
        value = rule['comparison']
        name, layout, ids = value['array'], value['layout'], value['sample_ids']
        validate_run_metadata({name: layout}, ids)
        require(name not in layouts or (layouts[name] == layout and members[name] == ids), error)
        layouts[name], members[name] = layout, list(ids)
    common = next(iter(members.values()), None)
    if all(ids == common for ids in members.values()):
        validate_run_metadata(layouts, common)
        require(sample_ids is None or sample_ids == common, error)
        return dict(layouts=layouts, sample_ids=common)
    # No implicit union order, filename convention, or subset of an unfrozen population.
    require(type(sample_ids) is list, error)
    validate_run_metadata(layouts, sample_ids)
    require(set(sample_ids) == {sample for ids in members.values() for sample in ids}, error)
    return dict(layouts=layouts, sample_ids=list(sample_ids), array_sample_ids=members)


def plan_run_scope(plan, sample_ids=None, *, constrained):
    """Every array comparison reads the same formal archive, on every axis."""
    numeric = plan['numeric']['checks']
    # Preserve the numeric coverage requirement even when another axis has extra fields.
    expected = build_run_scope(numeric, sample_ids)
    if not constrained:
        return expected
    extra = [rule for axis, group in plan.items() if axis != 'numeric'
             for rule in group['checks'] if 'comparison' in rule]
    return build_run_scope(numeric + extra, sample_ids) if extra else expected


def frozen_scope(bound):
    if __package__:
        from .driving_criteria_plan import CONTRACT, effective_plan
    else:
        from driving_criteria_plan import CONTRACT, effective_plan
    plan = effective_plan(bound)
    inputs = bound['inputs']
    ids = None
    constrained = inputs.get('execution_constraints_contract') == 1
    if constrained and inputs.get('criteria_collaboration_contract') == CONTRACT:
        ids = inputs['criteria_freeze']['scope'].get('sample_ids')
    return plan_run_scope(plan, ids, constrained=constrained)


def check_run_scope(bound, handoff):
    """Validate all sample claims before using an individual array's scope."""
    expected = frozen_scope(bound)
    error = 'DRIVING_RUN_OUTPUT_SCOPE_CHANGED'
    validate_run_metadata(handoff['layouts'], handoff['sample_ids'])
    require(handoff['sample_ids'] == expected['sample_ids'], error)
    if 'array_sample_ids' in expected:
        require(handoff.get('array_sample_ids') == expected['array_sample_ids']
                and handoff['layouts'] == expected['layouts'], error)
    else:
        require('array_sample_ids' not in handoff and all(handoff['layouts'].get(k) == v
                for k, v in expected['layouts'].items()), error)


def check_output_scope(check, handoff):
    frozen = check['comparison']
    name = frozen['array']
    samples = handoff['sample_ids']
    if 'array_sample_ids' in handoff:
        members = handoff['array_sample_ids']
        require(type(members) is dict and name in members, 'DRIVING_RUN_OUTPUT_SCOPE_CHANGED')
        samples = members[name]
    require(handoff['layouts'].get(name) == frozen['layout']
            and samples == frozen['sample_ids'], 'DRIVING_RUN_OUTPUT_SCOPE_CHANGED')


def timing_samples(raw):
    timing = json.loads(raw)
    durations = timing.get('durations_ns') if type(timing) is dict else None
    require(type(durations) is list and durations and all(type(n) is int and n > 0 for n in durations)
            and timing.get('measured_requests') == len(durations)
            and timing.get('synchronize_before_and_after') is True
            and text(timing.get('measurement_boundary')), 'DRIVING_RUN_TIMING_INCOMPLETE')
    return durations


def forward_devices(forward):
    require(forward.get('schema') == 'driving-forward-evidence/v1' and forward.get('status') == 'COMPLETED'
            and forward.get('invoked') is True and forward.get('callable_type') and forward.get('scope'),
            'DRIVING_FORWARD_NOT_COMPLETED')
    tensors = forward.get('tensor_observations', {})
    boundary = tensors.get('inputs', []) + tensors.get('outputs', [])
    parameters = tensors.get('parameters', [])
    is_npu = lambda row: type(row) is dict and str(row.get('device', '')).split(':', 1)[0] == 'npu'
    require(boundary and any(is_npu(row) for row in boundary)
            and (not parameters or any(is_npu(row) for row in parameters)), 'DRIVING_NPU_MODEL_BOUNDARY_REQUIRED')
    return sorted({row['device'] for row in boundary + parameters if is_npu(row)})
