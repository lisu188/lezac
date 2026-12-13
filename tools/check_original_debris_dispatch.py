"""Adapt the legacy debris contract without changing pinned fixture dependencies."""
from gameplay_source import gameplay_source_text
import sys

import check_original_debris_update as legacy
from source_guardrails import function_ranges, source_files

DECODE = 'const auto value = DebrisRecord::fromPacked(take(DebrisRecord::byteCount));'
ENCODE = 'appendDebrisRecordBytes(result, debrisQueue_.retainedSlot(slot));'
PHYSICS = ('                if (physicsDispatch) {\n'
    '                    if (!debrisQueue_.empty()) updateDebrisRecords();\n'
    '                    if (!collapseQueue_.empty()) updateCollapseRecords();\n'
    '                }')


def contract(source):
    first, last = function_ranges(source, ['debugOriginalDebrisUpdate'])['debugOriginalDebrisUpdate']
    body = '\n'.join(source.splitlines()[first - 1:last])
    statements = legacy.compact(body)
    if body.count(PHYSICS) != 1 or statements.count(legacy.compact(PHYSICS)) != 1:
        raise ValueError('coupled physics diagnostic consumer differs')
    # The original checker is pinned by the collapse actor capture. The second
    # update call now belongs to PHYSICS; only collapse still emits its word inline.
    for statement in (*legacy.CONTRACT, DECODE, ENCODE):
        expected = 2 if statement == 'updateDebrisRecords();' else 1
        if statements.count(legacy.compact(statement)) != expected:
            raise ValueError('production debris update consumer differs: ' + statement)


def self_check():
    source = gameplay_source_text(legacy.ROOT)
    contract(source)
    changes = (
        (PHYSICS, ''),
        ('if (!debrisQueue_.empty()) updateDebrisRecords();\n                    if (!collapseQueue_.empty()) updateCollapseRecords();',
         'if (!collapseQueue_.empty()) updateCollapseRecords();\n                    if (!debrisQueue_.empty()) updateDebrisRecords();'),
        ('if (!debrisQueue_.empty()) updateDebrisRecords();', 'updateDebrisRecords();'),
        ('if (!collapseQueue_.empty()) updateCollapseRecords();', 'updateCollapseRecords();'),
        (PHYSICS, PHYSICS + '\n' + PHYSICS),
        ('if (physicalDebrisUpdate || !collapseUpdate) updateDebrisRecords();',
         'if (physicalDebrisUpdate || !collapseUpdate) { updateDebrisRecords(); updateDebrisRecords(); }'))
    for old, new in changes:
        changed = source.replace(old, new)
        if changed == source:
            raise ValueError('debris dispatch source mutation did not apply')
        try:
            contract(changed)
        except ValueError:
            continue
        raise ValueError('debris dispatch accepted a source mutation')


def main():
    if '--self-check' in sys.argv:
        self_check()
    legacy.contract = contract
    legacy.main()
    if '--self-check' in sys.argv:
        print('original_debris_dispatch_contract=ok coupled_mutants=6 legacy_source_mutants=6 production_app=0')


if __name__ == '__main__':
    main()
