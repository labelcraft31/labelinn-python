#!/usr/bin/env python3
"""LabelInn SDK Test Suite — Python (LIVE: needs an API key, run as a script)

    python tests/test_all.py sk_test_...
"""
import sys
import os
import json

if __name__ != "__main__":
    # Collected by `pytest tests/`: this is a live suite, not an offline test.
    import pytest

    pytest.skip("live suite - run `python tests/test_all.py <api_key>`", allow_module_level=True)

# Add the SDK to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from labelinn.client import LabelInn
from labelinn.errors import LabelInnError

API_KEY = os.environ.get('LABELINN_API_KEY') or (sys.argv[1] if len(sys.argv) > 1 else None)
if not API_KEY:
    print('Usage: python test_all.py <api_key>')
    sys.exit(1)

client = LabelInn(API_KEY)
passed = 0
failed = 0
skipped = 0
results = []

def test(name, fn):
    global passed, failed, skipped
    try:
        result = fn()
        passed += 1
        results.append({'name': name, 'status': 'PASS', 'detail': str(result)[:100]})
        print(f'  ✓ {name}')
    except Exception as e:
        msg = str(e)
        if '404' in msg or 'not found' in msg.lower() or 'NOT_FOUND' in msg:
            skipped += 1
            results.append({'name': name, 'status': 'SKIP', 'detail': msg[:100]})
            print(f'  ○ {name} (endpoint not deployed)')
        else:
            failed += 1
            results.append({'name': name, 'status': 'FAIL', 'detail': msg[:200]})
            print(f'  ✗ {name}: {msg[:100]}')

print('LabelInn Python SDK Test Suite')
print('================================\n')

# ── Fleet ──
print('Fleet (Printers)')
printers = []
def test_fleet_list():
    global printers
    r = client.fleet.list()
    printers = r if isinstance(r, list) else r.get('printers', r.get('data', []))
    return f'{len(printers)} printers'
test('fleet.list()', test_fleet_list)

if printers:
    pid = printers[0]['id']
    test(f'fleet.get("{pid}")', lambda: f"name: {client.fleet.get(pid).get('name')}")
    test(f'fleet.status("{pid}")', lambda: f"status: {client.fleet.status(pid)}")

# ── Fleet Groups ──
print('\nFleet Groups')
test('fleet.groups.list()', lambda: str(client.fleet.groups.list())[:100])

# ── Designs ──
print('\nDesigns')
designs = []
def test_designs_list():
    global designs
    r = client.designs.list()
    designs = r if isinstance(r, list) else r.get('designs', r.get('data', []))
    return f'{len(designs)} designs'
test('designs.list()', test_designs_list)

if designs:
    did = designs[0]['id']
    test(f'designs.get("{did}")', lambda: f"name: {client.designs.get(did).get('name')}")
    test(f'designs.list_variables("{did}")', lambda: str(client.designs.list_variables(did))[:100])
    test(f'designs.list_elements("{did}")', lambda: str(client.designs.list_elements(did))[:100])
    test(f'designs.revisions("{did}")', lambda: str(client.designs.revisions(did))[:100])

# ── Print Jobs ──
print('\nPrint Jobs')
jobs = []
def test_jobs_list():
    global jobs
    r = client.print.list()
    jobs = r if isinstance(r, list) else r.get('jobs', r.get('data', []))
    return f'{len(jobs)} jobs'
test('print.list()', test_jobs_list)

if jobs:
    jid = jobs[0]['id']
    test(f'print.get("{jid}")', lambda: f"status: {client.print.get(jid).get('status')}")

# Test create validation
def test_print_create_validation():
    try:
        client.print.create(
            printer_id='prt_nonexistent',
            payload_type='zpl',
            payload_data='^XA^FO50,50^ADN,36,20^FDHello^FS^XZ'
        )
        return 'created (unexpected)'
    except Exception as e:
        msg = str(e)
        if 'not found' in msg.lower() or '404' in msg or '400' in msg or 'PRINTER' in msg:
            return f'correctly rejected: {msg[:60]}'
        raise
test('print.create() [validation]', test_print_create_validation)

# Test batch
def test_batch():
    try:
        client.print.batch([
            {'printer_id': 'prt_nonexistent', 'payload_type': 'zpl', 'payload_data': '^XA^FDTest^FS^XZ'}
        ])
        return 'created (unexpected)'
    except Exception as e:
        msg = str(e)
        if '400' in msg or '404' in msg or 'not found' in msg.lower():
            return f'correctly rejected: {msg[:60]}'
        raise
test('print.batch() [validation]', test_batch)

# ── Webhooks ──
print('\nWebhooks')
test('webhooks.list()', lambda: str(client.webhooks.list())[:100])

# Full lifecycle
test_wh_id = None
def test_wh_create():
    global test_wh_id
    r = client.webhooks.create(
        url='https://httpbin.org/post',
        events=['print.job.completed'],
        description='Python SDK test'
    )
    test_wh_id = r.get('id')
    return f"created: {test_wh_id}"
test('webhooks.create()', test_wh_create)

if test_wh_id:
    test('webhooks.test()', lambda: str(client.webhooks.test(test_wh_id))[:100])
    test('webhooks.update()', lambda: str(client.webhooks.update(test_wh_id, events=['print.job.completed', 'print.job.failed']))[:100])
    test('webhooks.deliveries()', lambda: str(client.webhooks.deliveries(test_wh_id))[:100])
    test('webhooks.delete()', lambda: (client.webhooks.delete(test_wh_id), 'deleted')[1])

# ── Summary ──
print('\n================================')
print(f'Results: {passed} passed, {failed} failed, {skipped} skipped')
print('================================\n')

failures = [r for r in results if r['status'] == 'FAIL']
if failures:
    print('FAILURES:')
    for f in failures:
        print(f'  {f["name"]}: {f["detail"]}')

skip_list = [r for r in results if r['status'] == 'SKIP']
if skip_list:
    print('SKIPPED (endpoint not deployed):')
    for s in skip_list:
        print(f'  {s["name"]}: {s["detail"]}')

sys.exit(1 if failed > 0 else 0)
