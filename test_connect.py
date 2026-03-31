#!/usr/bin/env python3
"""Test ConnectResource in the Python SDK."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

passed = failed = 0
def check(name, condition):
    global passed, failed
    if condition:
        print(f"  ✓ {name}"); passed += 1
    else:
        print(f"  ✗ {name}"); failed += 1

print("=== Python SDK: ConnectResource ===")
from labelinn.client import LabelInn
from labelinn.resources import ConnectResource

client = LabelInn("sk_test_dummy_key_for_testing")

check("client.connect exists", hasattr(client, "connect"))
check("connect is ConnectResource", isinstance(client.connect, ConnectResource))
check("connect.ingest exists", callable(getattr(client.connect, "ingest", None)))
check("connect.test_parse exists", callable(getattr(client.connect, "test_parse", None)))
check("connect.create_source exists", callable(getattr(client.connect, "create_source", None)))
check("connect.list_sources exists", callable(getattr(client.connect, "list_sources", None)))
check("connect.get_source exists", callable(getattr(client.connect, "get_source", None)))
check("connect.update_source exists", callable(getattr(client.connect, "update_source", None)))
check("connect.delete_source exists", callable(getattr(client.connect, "delete_source", None)))
check("connect.list_records exists", callable(getattr(client.connect, "list_records", None)))
check("connect.get_schema exists", callable(getattr(client.connect, "get_schema", None)))
check("connect.get_mappings exists", callable(getattr(client.connect, "get_mappings", None)))
check("connect.update_mappings exists", callable(getattr(client.connect, "update_mappings", None)))
check("connect.print exists", callable(getattr(client.connect, "print", None)))

print("\n=== Existing Resources ===")
check("client.print exists", hasattr(client, "print"))
check("client.fleet exists", hasattr(client, "fleet"))
check("client.designs exists", hasattr(client, "designs"))
check("client.webhooks exists", hasattr(client, "webhooks"))

print("\n=== CLI Import ===")
try:
    from labelinn.cli import cmd_connect
    check("cmd_connect importable", callable(cmd_connect))
except Exception as e:
    check(f"cmd_connect importable ({e})", False)

print(f"\nRESULTS: {passed} passed, {failed} failed")
sys.exit(1 if failed > 0 else 0)
