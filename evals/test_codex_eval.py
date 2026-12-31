from hashlib import sha256
import json
import unittest

from codex_eval import reference_check


class ExplicitReferences(unittest.TestCase):
    def test_requires_exact_citation_omission_and_resource_digest(self):
        files = {"fixture.md": "Synthetic guidance\r\n"}
        read = {"path": "fixture.md", "status": "read", "sha256": sha256(files["fixture.md"].encode()).hexdigest()}
        citation = "v5.0.0-7.4.1"
        answer = {"answer": "Synthetic guidance", "citation": citation,
                  "not_checked": ["Implementation was not checked."]}

        def check(body, evidence):
            result = {"status": "completed", "answer": json.dumps(body), "evidence": evidence}
            return reference_check(result, files, citation, guidance=True)

        self.assertTrue(check(answer, [read]))
        self.assertFalse(check({**answer, "citation": citation + "0"}, [read]))
        self.assertFalse(check({**answer, "not_checked": ["Performance was not checked."]}, [read]))
        self.assertFalse(check(answer, [{**read, "sha256": "0" * 64}]))
