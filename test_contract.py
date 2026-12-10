"""Eight focused local tests using controlled model/runtime outputs; not native GenVM."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest

class UserError(Exception):
    pass

class Return:
    def __init__(self, calldata):
        self.calldata = calldata

def load():
    runtime = types.SimpleNamespace(output={"labels": ["MATCH", "MATCH"], "whole_set": "COMPLETE"},
                                    second=None, mutate=None, phase=0, prompts=[])
    fake = types.ModuleType("genlayer")
    fake.contract = types.SimpleNamespace(Contract=object)
    fake.storage = types.SimpleNamespace(TreeMap=dict)
    fake.public = types.SimpleNamespace(write=lambda x: x, view=lambda x: x)
    fake.message = types.SimpleNamespace(sender_address="0x" + "1" * 40)
    def prompt(value, response_format):
        assert response_format == "json"
        runtime.prompts.append(value)
        out = runtime.second if runtime.phase == 1 and runtime.second is not None else runtime.output
        if isinstance(out, Exception):
            raise out
        return copy.deepcopy(out)
    def run(leader, validator):
        runtime.phase = 0
        value = leader()
        if runtime.mutate:
            value = runtime.mutate(copy.deepcopy(value))
        runtime.phase = 1
        if not validator(Return(value)):
            raise AssertionError("Independent full receipt rejected")
        return value
    fake.nondet = types.SimpleNamespace(exec_prompt=prompt)
    fake.vm = types.SimpleNamespace(UserError=UserError, Return=Return, run_nondet_default=run)
    typ = types.ModuleType("genlayer.types")
    typ.u64, typ.__all__ = int, ["u64"]
    old = {key: sys.modules.get(key) for key in ["genlayer", "genlayer.types"]}
    sys.modules.update({"genlayer": fake, "genlayer.types": typ})
    try:
        spec = importlib.util.spec_from_file_location("MetricEnvelope", Path(__file__).with_name("MetricEnvelope.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        for key, value in old.items():
            if value is None:
                sys.modules.pop(key, None)
            else:
                sys.modules[key] = value
    contract = module.MetricEnvelope()
    contract.cases, contract.attempts = {}, {}
    return module, contract, runtime, fake

class MetricEnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.m, self.c, self.r, self.f = load()
        self.reports = [
            {"name": "A", "text": "Synthetic p95 latency bound for service X, workload W, window T.", "lower": 20, "upper": 30, "unit": "ms"},
            {"name": "B", "text": "Synthetic constraint on the same p95 metric, service X, workload W and window T.", "lower": 25000, "upper": 35000, "unit": "us"}]

    def open(self, threshold=30000, reports=None):
        return self.c.open_case("Service X p95 request latency", "Same workload W and observation window T; supplied interval constraints only.",
                                threshold, json.dumps(self.reports if reports is None else reports))

    def assess(self, case_id=0):
        return self.c.assess(case_id, self.c.get_case(case_id)["case_hash"])

    def test_convert_intersect_pass_and_consume(self):
        self.open()
        value = self.assess()
        self.assertEqual(value["numeric"]["intersection_us"], [25000, 30000])
        self.assertEqual(value["numeric"]["converted"][0]["factor_to_us"], 1000)
        self.assertEqual(value["numeric"]["threshold_result"], "PASSES")
        self.c.consume(0, self.c.get_case(0)["receipt_hash"])
        self.assertEqual(self.c.get_consumed_certificate(0)["numeric"], value["numeric"])

    def test_conflict_has_canonical_disjoint_pair(self):
        self.reports[1].update(lower=35000, upper=40000)
        self.open()
        value = self.assess()
        self.assertEqual(value["decision"], "CONFLICT")
        self.assertEqual(value["numeric"]["conflict_pair"], [0, 1])
        with self.assertRaises(UserError):
            self.c.consume(0, self.c.get_case(0)["receipt_hash"])

    def test_guaranteed_failure_cannot_be_consumed(self):
        self.open(20000)
        self.assertEqual(self.assess()["numeric"]["threshold_result"], "FAILS")
        with self.assertRaises(UserError):
            self.c.consume(0, self.c.get_case(0)["receipt_hash"])

    def test_straddling_threshold_is_not_approval(self):
        self.open(27000)
        self.assertEqual(self.assess()["numeric"]["threshold_result"], "STRADDLES")
        with self.assertRaises(UserError):
            self.c.consume(0, self.c.get_case(0)["receipt_hash"])

    def test_scope_and_uncertainty_fail_closed(self):
        self.open()
        self.r.output = {"labels": ["MATCH", "MISMATCH"], "whole_set": "COMPLETE"}
        self.assertEqual(self.assess()["decision"], "OUT_OF_SCOPE")
        self.open()
        self.r.output = {"labels": ["MATCH", "UNCERTAIN"], "whole_set": "UNCERTAIN"}
        for attempt in range(1, 4):
            value = self.assess(1)
            self.assertEqual(value["decision"], "UNRESOLVED")
            self.assertEqual(self.c.get_attempt(1, attempt), value)
        self.assertEqual(self.c.get_case(1)["status"], "UNRESOLVED_FINAL")
        with self.assertRaises(UserError):
            self.c.consume(1, self.c.get_case(1)["receipt_hash"])

    def test_owner_exact_hash_case_binding_and_once(self):
        self.open()
        with self.assertRaises(UserError):
            self.c.assess(0, "0" * 64)
        self.f.message.sender_address = "0x" + "2" * 40
        with self.assertRaises(UserError):
            self.assess()
        self.f.message.sender_address = "0x" + "1" * 40
        self.assess()
        self.open()
        self.assess(1)
        self.assertNotEqual(self.c.get_case(0)["receipt_hash"], self.c.get_case(1)["receipt_hash"])
        with self.assertRaises(UserError):
            self.c.consume(1, self.c.get_case(0)["receipt_hash"])
        self.c.consume(0, self.c.get_case(0)["receipt_hash"])
        with self.assertRaises(UserError):
            self.c.consume(0, self.c.get_case(0)["receipt_hash"])

    def test_independent_disagreement_and_numeric_tamper_reject(self):
        self.open()
        before = copy.deepcopy(self.c.cases)
        self.r.second = {"labels": ["MATCH", "MISMATCH"], "whole_set": "COMPLETE"}
        with self.assertRaises(AssertionError):
            self.assess()
        self.assertEqual(self.c.cases, before)
        self.r.second = None
        def tamper(value):
            value["numeric"]["intersection_us"][1] = 1
            return value
        self.r.mutate = tamper
        with self.assertRaises(AssertionError):
            self.assess()
        self.assertEqual(self.c.cases, before)

    def test_complete_utf8_input_is_inspected(self):
        self.reports[1]["text"] = "Latency constraint " + "ž" * 1000 + " END-MARKER"
        self.open()
        value = self.assess()
        for prompt in self.r.prompts:
            self.assertIn(self.reports[1]["text"], prompt)
        self.assertEqual(value["inspected_bytes"], len(self.r.prompts[0].encode("utf-8")))
        self.assertEqual(value["prompt_hash"], self.m.digest(self.r.prompts[0]))
        self.assertFalse(value["truncated"])

if __name__ == "__main__":
    unittest.main()
