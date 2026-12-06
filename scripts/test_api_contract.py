"""Regression checks for dependency-free API contract validation."""
import copy
import json
import unittest

from check_api_contract import ROOT, differences, routes


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actual = routes(ROOT)
        cls.spec = json.loads((ROOT / "config/openapi.json").read_text(encoding="utf-8-sig"))

    def test_current_contract_matches_all_routes_and_methods(self):
        self.assertEqual(differences(self.actual, self.spec), [])

    def test_missing_route_rejected(self):
        broken = copy.deepcopy(self.spec)
        path = "/auth/team-invitations"
        del broken["paths"][path]
        self.assertIn(f"Undocumented API route: {path}", differences(self.actual, broken))

    def test_stale_route_rejected(self):
        broken = copy.deepcopy(self.spec)
        broken["paths"]["/auth/stale"] = broken["paths"]["/auth/session"]
        self.assertIn("Documented but unregistered API route: /auth/stale", differences(self.actual, broken))

    def test_wrong_method_rejected(self):
        broken = copy.deepcopy(self.spec)
        item = broken["paths"]["/auth/invitation/accept"]
        item["get"] = item.pop("post")
        self.assertTrue(any("runtime methods" in e for e in differences(self.actual, broken)))

    def test_required_path_parameter_rejected_when_missing(self):
        broken = copy.deepcopy(self.spec)
        path = "/auth/team-invitations/{invite_id}/revoke"
        broken["paths"][path]["post"]["parameters"] = []
        self.assertIn(f"POST {path}: incorrect required path parameters", differences(self.actual, broken))

    def test_missing_responses_rejected(self):
        broken = copy.deepcopy(self.spec)
        broken["paths"]["/auth/invitation/start"]["post"]["responses"] = {}
        self.assertIn("POST /auth/invitation/start: no responses documented", differences(self.actual, broken))


if __name__ == "__main__":
    unittest.main()
