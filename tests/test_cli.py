import copy
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from copilot_review_outcome_check import cli

E, A, N, M, R = cli.EVALUATED, cli.ADDRESSED, cli.NO_HUMAN, cli.MERGED, cli.REVIEWED
S, T, C, U = [item[0] for item in cli.ARRAYS]
DELTA = '''total_comments_evaluated: 4
total_comments_addressed: 3
severity:
high 1 1
medium 2 2
low 1 0
review_tier:
max 4 3
comment_type:
bug 1 1
custom 2 1
security 1 1
customization:
custom_instruction 2 1
none 2 2
total_merged_no_human_change_request_after_review: 1
total_merged_reviewed_by_copilot: 2
total_merged: 2
'''
EPSILON = '''total_comments_evaluated: 0
total_comments_addressed: 0
severity:
review_tier:
comment_type:
customization:
total_merged_no_human_change_request_after_review: 0
total_merged_reviewed_by_copilot: 0
total_merged: 2
'''


ALPHA = b'{\n  "day": "2026-07-14",\n  "enterprise_id": "1001",\n  "organization_id": "2002",\n  "repo_id": 900000001,\n  "repo_owner_name": "octodemo-metrics",\n  "repo_name": "example-service-alpha",\n  "repo_visibility": "INTERNAL",\n  "pull_requests": {\n    "total_reviewed": 1,\n    "total_created": 1,\n    "total_created_by_copilot": 1,\n    "total_reviewed_by_copilot": 1,\n    "total_merged": 1,\n    "median_minutes_to_merge": 372.62,\n    "total_suggestions": 0,\n    "total_applied_suggestions": 0,\n    "total_merged_created_by_copilot": 1,\n    "median_minutes_to_merge_copilot_authored": 372.62,\n    "total_copilot_suggestions": 0,\n    "total_copilot_applied_suggestions": 0,\n    "total_merged_reviewed_by_copilot": 1,\n    "median_minutes_to_merge_copilot_reviewed": 372.62,\n    "copilot_suggestions_by_comment_type": []\n  },\n  "pull_request_review_times": [],\n  "copilot_code_review": {\n    "total_comments_evaluated": 0,\n    "total_comments_addressed": 0,\n    "review_comments_by_severity": [],\n    "review_comments_by_review_tier": [],\n    "review_comments_by_comment_type": [],\n    "review_comments_by_customization": [],\n    "total_merged_no_human_change_request_after_review": 1\n  }\n}'
GAMMA = b'{\n  "day": "2026-07-14",\n  "enterprise_id": "1001",\n  "organization_id": "2002",\n  "repo_id": 900000003,\n  "repo_owner_name": "octodemo-metrics",\n  "repo_name": "example-service-gamma",\n  "repo_visibility": "INTERNAL",\n  "pull_requests": {\n    "total_reviewed": 1,\n    "total_created": 0,\n    "total_created_by_copilot": 0,\n    "total_reviewed_by_copilot": 1,\n    "total_merged": 1,\n    "median_minutes_to_merge": 1020.53,\n    "total_suggestions": 0,\n    "total_applied_suggestions": 1,\n    "total_merged_created_by_copilot": 0,\n    "total_copilot_suggestions": 0,\n    "total_copilot_applied_suggestions": 1,\n    "total_merged_reviewed_by_copilot": 1,\n    "median_minutes_to_merge_copilot_reviewed": 1020.53,\n    "copilot_suggestions_by_comment_type": [\n      {\n        "comment_type": "spelling",\n        "total_copilot_suggestions": 0,\n        "total_copilot_applied_suggestions": 1\n      }\n    ]\n  },\n  "pull_request_review_times": [],\n  "copilot_code_review": {\n    "total_comments_evaluated": 3,\n    "total_comments_addressed": 2,\n    "review_comments_by_severity": [\n      {\n        "severity": "high",\n        "total_comments_evaluated": 1,\n        "total_comments_addressed": 1\n      },\n      {\n        "severity": "medium",\n        "total_comments_evaluated": 2,\n        "total_comments_addressed": 1\n      }\n    ],\n    "review_comments_by_review_tier": [\n      {\n        "review_tier": "balanced",\n        "total_comments_evaluated": 3,\n        "total_comments_addressed": 2\n      }\n    ],\n    "review_comments_by_comment_type": [\n      {\n        "comment_type": "bug",\n        "total_comments_evaluated": 2,\n        "total_comments_addressed": 1\n      },\n      {\n        "comment_type": "documentation",\n        "total_comments_evaluated": 1,\n        "total_comments_addressed": 1\n      }\n    ],\n    "review_comments_by_customization": [\n      {\n        "customization": "none",\n        "total_comments_evaluated": 2,\n        "total_comments_addressed": 1\n      },\n      {\n        "customization": "custom_instruction",\n        "total_comments_evaluated": 1,\n        "total_comments_addressed": 1\n      }\n    ],\n    "total_merged_no_human_change_request_after_review": 1\n  }\n}'


def base():
    return {'copilot_code_review': {E: 0, A: 0, S: [], T: [], C: [], U: [], N: 0},
            'pull_requests': {M: 2, R: 0}}


def row(dim, value, evaluated=0, addressed=0):
    return {dim: value, E: evaluated, A: addressed}


class Tests(unittest.TestCase):
    def check(self, record, reason=None):
        result = cli.check_bytes(json.dumps(record).encode(), 'input')
        if reason is None:
            self.assertEqual(result[0], 0, result)
            self.assertEqual(result[2], '')
        else:
            self.assertEqual(result, (1, '', 'input: ' + reason + '\n'))
        return result

    def raw(self, data, reason):
        self.assertEqual(cli.check_bytes(data, 'input'), (1, '', 'input: ' + reason + '\n'))

    def invoke(self, args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            result = cli.main(['cmd'] + args)
        return result, out.getvalue(), err.getvalue()

    def test_invocations(self):
        for args in ([], ['a', 'b']):
            self.assertEqual(self.invoke(args), (2, '', 'usage: copilot-review-outcome-check FILE\n'))
        for path, slot in [('missing-file', 'missing-file'), ('.', '.'), ('--help', '--help'), ('x\ny', 'path'), ('x\ry', 'path'), ('\udcff', 'path')]:
            self.assertEqual(self.invoke([path]), (2, '', slot + ': cannot read\n'))
        self.assertEqual(self.invoke(['/dev/zero']), (1, '', '/dev/zero: too large\n'))

    def test_limits_and_parsing(self):
        self.raw(b' ' * 1000001, 'too large')
        self.raw(b' ' * 1000000, 'not json')
        self.raw(b'\xff', 'not utf-8')
        self.raw(b'[' * 101 + b']' * 101, 'not json')
        self.raw(b'[' * 100 + b']' * 100, 'not a repository record')
        self.raw(b'"' + b'[' * 200 + b'"', 'not a repository record')
        for data in (b'{"x":1,"x":2}', b'{"ignored":{"x":1,"x":2}}'):
            self.raw(data, 'duplicate key')
        for data in (b'NaN', b'Infinity', b'-Infinity', b'01', b'\xef\xbb\xbf{}', b'1' * 4301, b'-' + b'1' * 4301):
            self.raw(data, 'not json')
        for data in (b'[]', b'null', b'true', b'"text"', b'4'):
            self.raw(data, 'not a repository record')

    def test_outcome_structure(self):
        self.check({}, 'copilot_code_review required')
        for value in (None, []):
            self.check({'copilot_code_review': value}, 'copilot_code_review is not an object')
        for field in cli.OUTCOME_FIELDS:
            record = base()
            del record['copilot_code_review'][field]
            self.check(record, 'copilot_code_review field missing: ' + field)
        record = base(); outcome = record['copilot_code_review']
        del outcome[E]; del outcome[A]; outcome['extra'] = 1
        self.check(record, 'copilot_code_review field missing: ' + E)
        outcome[E] = 0; outcome[A] = 0; outcome['a'] = 1
        self.check(record, 'copilot_code_review extra field: a')
        del outcome['a']; del outcome['extra']; outcome['bad\n'] = 1
        self.check(record, 'copilot_code_review extra field: rejected')

    def test_outcome_counts(self):
        for field in (E, A):
            for value in (True, 1.0, '1', None, 1e2):
                record = base(); record['copilot_code_review'][field] = value
                self.check(record, field + ' is not an integer')
            record = base(); record['copilot_code_review'][field] = -1
            self.check(record, field + ' negative')
        record = base(); record['copilot_code_review'].update({E: True, A: -1})
        self.check(record, E + ' is not an integer')
        record['copilot_code_review'].update({E: 1, A: 2})
        self.check(record, A + ' exceeds ' + E)
        for digits in (40, 4300):
            record = base(); record['copilot_code_review'][E] = int('9' * digits)
            self.check(record)
        raw = json.dumps(base()).replace('"total_comments_evaluated": 0', '"total_comments_evaluated": -0').encode()
        self.assertIn('total_comments_evaluated: 0\n', cli.check_bytes(raw, 'input')[1])

    def test_arrays(self):
        for name, dim, allowed in cli.ARRAYS:
            record = base(); outcome = record['copilot_code_review']; outcome[name] = 'x'
            self.check(record, name + ' is not an array')
            outcome[name] = [row(dim, 'none' if dim == 'customization' else ('high' if dim == 'severity' else ('lite' if dim == 'review_tier' else 'code_style'))), None]
            self.check(record, name + '[1] is not an object')
            outcome[name] = [None]; self.check(record, name + '[0] is not an object')
            for field in (dim, E, A):
                item = row(dim, 'high'); del item[field]; item['extra'] = 0
                outcome[name] = [item]
                self.check(record, f'{name}[0] field missing: {field}')
            item = row(dim, 'high'); item['extra'] = 0; outcome[name] = [item]
            self.check(record, name + '[0] extra field: extra')
            del item['extra']; item['bad key'] = 0
            self.check(record, name + '[0] extra field: rejected')
            del item['bad key']
            for token in ('UPPER', 'bad value', None):
                item[dim] = token
                self.check(record, f'{name}[0] {dim} not allowed: rejected')
            valid = {'severity': 'high', 'review_tier': 'balanced', 'comment_type': 'code_style', 'customization': 'none'}[dim]
            item[dim] = valid
            for value, suffix in ((True, 'is not an integer'), (-1, 'negative')):
                item[E] = value
                self.check(record, f'{name}[0] {E} {suffix}')
            item[E] = 0; item[A] = 1
            self.check(record, f'{name}[0] {A} exceeds {E}')
            item[A] = 0; outcome[name] = [item, copy.deepcopy(item)]
            self.check(record, f'{name} duplicate: {valid}')
            outcome[name] = [item]; self.check(record)
            if allowed is not None:
                item[dim] = 'plugin'
                self.check(record, f'{name}[0] {dim} not allowed: plugin')

    def test_array_sums_and_duplicate_precedence(self):
        for name, dim, valid in ((S, 'severity', 'high'), (T, 'review_tier', 'lite'), (C, 'comment_type', 'bug'), (U, 'customization', 'skill')):
            record = base(); outcome = record['copilot_code_review']; outcome[E] = 1
            outcome[name] = [row(dim, valid, 2)]
            self.check(record, f'{name} evaluated exceeds {E}' if name in (S, T) else None)
            outcome[name].append(row(dim, valid, 2))
            self.check(record, f'{name} duplicate: {valid}')
            outcome[name] = [row(dim, valid, 1)]; self.check(record)
            outcome[E] = 2; self.check(record)
            outcome[A] = 1; outcome[name] = [row(dim, valid, 2, 2)]
            self.check(record, f'{name} addressed exceeds {A}' if name in (S, T) else None)
            outcome[A] = 2; self.check(record)
        delta_bad = json.loads(Path('samples/delta.json').read_text(encoding='utf-8'))
        delta_bad['copilot_code_review'][A] = 0
        self.check(delta_bad, f'{S} addressed exceeds {A}')
        delta_bad['copilot_code_review'][S] = []
        self.check(delta_bad, f'{T} addressed exceeds {A}')
        for value in ('custom_instruction', 'skill', 'mcp_server', 'none'):
            record = base(); record['copilot_code_review'][U] = [row('customization', value)]
            self.check(record)

    def test_merge_bounds(self):
        record = base(); outcome = record['copilot_code_review']
        for value, reason in ((True, 'is not an integer'), (-1, 'negative')):
            outcome[N] = value; self.check(record, N + ' ' + reason)
        outcome[N] = 0; del record['pull_requests']; self.check(record, 'pull_requests required')
        for value in (None, []):
            record['pull_requests'] = value; self.check(record, 'pull_requests is not an object')
        for field in (M, R):
            record['pull_requests'] = {M: 0, R: 0}; del record['pull_requests'][field]
            self.check(record, 'pull_requests field missing: ' + field)
        for field in (M, R):
            for value in (True, 1.0, '1'):
                record['pull_requests'] = {M: 0, R: 0}; record['pull_requests'][field] = value
                self.check(record, 'pull_requests field not an integer: ' + field)
            record['pull_requests'] = {M: 0, R: 0}; record['pull_requests'][field] = -1
            self.check(record, 'pull_requests field negative: ' + field)
        record['pull_requests'] = {M: -1, R: 1}; self.check(record, 'pull_requests field negative: ' + M)
        record['pull_requests'] = {M: 0, R: 1}; self.check(record, R + ' exceeds ' + M)
        record['pull_requests'] = {M: 1, R: 1}; outcome[N] = 2; self.check(record, N + ' exceeds ' + R)
        outcome[N] = 1; self.check(record)

    def test_samples(self):
        for name, expected in (('delta', DELTA), ('epsilon', EPSILON)):
            path = 'samples/' + name + '.json'
            data = Path(path).read_bytes()
            self.assertEqual(cli.check_bytes(data, path), (0, expected, ''))
            self.assertEqual(self.invoke([path]), (0, expected, ''))
        path = 'samples/addressed-exceeds.json'
        expected = (1, '', path + ': ' + A + ' exceeds ' + E + '\n')
        self.assertEqual(cli.check_bytes(Path(path).read_bytes(), path), expected)
        self.assertEqual(self.invoke([path]), expected)

    def test_ignored_fields_and_whitespace(self):
        record = base(); record.update({'organization_id': 'secret', 'repo_name': 'private'})
        record['pull_requests'].update({'total_suggestions': 0, 'total_applied_suggestions': 1, 'median_minutes_to_merge': 1.5})
        result = cli.check_bytes(b' \n' + json.dumps(record).encode() + b' \n', 'input')
        self.assertEqual(result[0], 0); self.assertTrue(result[1].endswith('\n'))
        self.assertNotIn('secret', result[1] + result[2]); self.assertNotIn('private', result[1] + result[2])

    def test_read_limit(self):
        source = io.BytesIO(b'0' * 1000002)
        with patch('builtins.open', return_value=source):
            self.assertEqual(self.invoke(['fake']), (1, '', 'fake: too large\n'))

    def test_alpha_passes(self):
        code, stdout, stderr = cli.check_bytes(ALPHA, 'input')
        self.assertEqual(code, 0)
        self.assertEqual(stderr, '')
        self.assertTrue(stdout.endswith('total_merged_no_human_change_request_after_review: 1\ntotal_merged_reviewed_by_copilot: 1\ntotal_merged: 1\n'))

    def test_gamma_passes(self):
        code, stdout, stderr = cli.check_bytes(GAMMA, 'input')
        self.assertEqual(code, 0)
        self.assertEqual(stderr, '')
        self.assertIn('severity:\nhigh 1 1\nmedium 2 1\nreview_tier:', stdout)

    def test_cli_on_samples_writes_no_files(self):
        before = set(Path('.').rglob('*'))
        for name in ('delta', 'epsilon', 'addressed-exceeds'):
            self.invoke(['samples/' + name + '.json'])
        self.assertEqual(before, set(Path('.').rglob('*')))

    def test_path_sanitization(self):
        for path in ('x\ny', 'x\ry', '\udcff'):
            self.assertEqual(cli.check_bytes(b'?', path), (1, '', 'path: not json\n'))

    def test_pyproject_restricts_package_discovery(self):
        pyproject = Path(__file__).resolve().parent.parent / 'pyproject.toml'
        text = pyproject.read_text(encoding='utf-8')
        self.assertIn('[tool.setuptools.packages.find]', text)
        self.assertIn('include = ["copilot_review_outcome_check*"]', text)
        try:
            from setuptools.config.pyprojecttoml import apply_configuration
            from setuptools.dist import Distribution
        except ImportError:
            return
        dist = Distribution({'name': 'copilot-review-outcome-check'})
        old_cwd = Path.cwd()
        try:
            import os
            os.chdir(pyproject.parent)
            apply_configuration(dist, pyproject)
            self.assertEqual(dist.packages, ['copilot_review_outcome_check'])
        finally:
            os.chdir(old_cwd)


if __name__ == '__main__':
    unittest.main()
