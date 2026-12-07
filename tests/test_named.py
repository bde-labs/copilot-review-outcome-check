import json
import unittest
from pathlib import Path

from tests.test_cli import Tests, base, row, E, A, N, M, R, S, T, C, U, DELTA, EPSILON
from copilot_review_outcome_check import cli


class NamedCases(Tests):
    def outcome_value(self, field, value, reason=None):
        record = base()
        record['copilot_code_review'][field] = value
        self.check(record, reason)

    def array_row(self, name, dim, value, reason=None, evaluated=0, addressed=0, total=0):
        record = base()
        record['copilot_code_review'][E] = total
        record['copilot_code_review'][name] = [row(dim, value, evaluated, addressed)]
        self.check(record, reason)

    def missing(self, field):
        record = base()
        del record['copilot_code_review'][field]
        self.check(record, 'copilot_code_review field missing: ' + field)

    def pull_value(self, field, value, reason):
        record = base()
        record['pull_requests'][field] = value
        self.check(record, reason)

    def sample(self, name, expected):
        path = 'samples/' + name + '.json'
        self.assertEqual(cli.check_bytes(Path(path).read_bytes(), path), expected)
        self.assertEqual(self.invoke([path]), expected)

    def test_no_args_exit_2(self):
        self.assertEqual(self.invoke([]), (2, '', 'usage: copilot-review-outcome-check FILE\n'))

    def test_extra_args_exit_2(self):
        self.assertEqual(self.invoke(['a', 'b']), (2, '', 'usage: copilot-review-outcome-check FILE\n'))

    def test_missing_path_exit_2(self):
        self.assertEqual(self.invoke(['missing-file']), (2, '', 'missing-file' + ': cannot read\n'))

    def test_directory_path_exit_2(self):
        self.assertEqual(self.invoke(['.']), (2, '', '.' + ': cannot read\n'))

    def test_help_argument_is_a_path(self):
        self.assertEqual(self.invoke(['--help']), (2, '', '--help' + ': cannot read\n'))

    def test_newline_path_slot(self):
        self.assertEqual(self.invoke(['x\ny']), (2, '', 'path' + ': cannot read\n'))
        self.assertEqual(cli.check_bytes(b'?', 'x\ny'), (1, '', 'path' + ': not json\n'))

    def test_cr_path_slot(self):
        self.assertEqual(self.invoke(['x\ry']), (2, '', 'path' + ': cannot read\n'))
        self.assertEqual(cli.check_bytes(b'?', 'x\ry'), (1, '', 'path' + ': not json\n'))

    def test_non_utf8_path_slot(self):
        self.assertEqual(self.invoke(['\udcff']), (2, '', 'path' + ': cannot read\n'))
        self.assertEqual(cli.check_bytes(b'?', '\udcff'), (1, '', 'path' + ': not json\n'))

    def test_file_over_1000000_bytes(self):
        self.raw(b' ' * 1000001, 'too large')

    def test_exact_1000000_bytes_is_parsed(self):
        self.raw(b' ' * 1000000, 'not json')

    def test_not_utf8(self):
        self.raw(b'\xff', 'not utf-8')

    def test_depth_101_is_not_json(self):
        self.raw(b'[' * 101 + b']' * 101, 'not json')

    def test_brackets_inside_string_do_not_add_depth(self):
        self.raw(b'"' + b'[' * 200 + b'"', 'not a repository record')

    def test_depth_100_array_is_not_a_repository_record(self):
        self.raw(b'[' * 100 + b']' * 100, 'not a repository record')

    def test_duplicate_key_top_level(self):
        self.raw(b'{"x":1,"x":2}', 'duplicate key')

    def test_duplicate_key_in_ignored_object(self):
        self.raw(b'{"ignored":{"x":1,"x":2}}', 'duplicate key')

    def test_duplicate_key_before_invalid_constant(self):
        self.raw(b'{"x":NaN,"x":1}', 'duplicate key')

    def test_duplicate_key_before_invalid_number(self):
        self.raw(b'{"x":01,"x":1}', 'duplicate key')

    def test_duplicate_key_after_invalid_string(self):
        self.raw(b'{"bad":"\\q","x":1,"x":2}', 'duplicate key')

    def test_escaped_duplicate_key_before_invalid_constant(self):
        self.raw(b'{"x":NaN,"\\u0078":1}', 'duplicate key')

    def test_nan_is_not_json(self):
        self.raw(b'NaN', 'not json')

    def test_infinity_is_not_json(self):
        self.raw(b'Infinity', 'not json')

    def test_negative_infinity_is_not_json(self):
        self.raw(b'-Infinity', 'not json')

    def test_leading_zero_is_not_json(self):
        self.raw(b'01', 'not json')

    def test_bom_is_not_json(self):
        self.raw(b'\xef\xbb\xbf{}', 'not json')

    def test_4301_digits_is_not_json(self):
        self.raw(b'1' * 4301, 'not json')

    def test_minus_4301_digits_is_not_json(self):
        self.raw(b'-' + b'1' * 4301, 'not json')

    def test_dev_zero_stops_at_1000001_bytes(self):
        self.assertEqual(self.invoke(['/dev/zero']), (1, '', '/dev/zero: too large\n'))

    def test_top_level_array(self):
        self.raw(b'[]', 'not a repository record')

    def test_top_level_null(self):
        self.raw(b'null', 'not a repository record')

    def test_top_level_true(self):
        self.raw(b'true', 'not a repository record')

    def test_top_level_string(self):
        self.raw(b'"text"', 'not a repository record')

    def test_top_level_number(self):
        self.raw(b'4', 'not a repository record')

    def test_outcome_required(self):
        self.check({}, 'copilot_code_review required')

    def test_outcome_null(self):
        self.check({'copilot_code_review': None}, 'copilot_code_review is not an object')

    def test_outcome_array(self):
        self.check({'copilot_code_review': []}, 'copilot_code_review is not an object')

    def test_missing_total_comments_evaluated(self):
        self.missing(E)

    def test_missing_total_comments_addressed(self):
        self.missing(A)

    def test_missing_review_comments_by_severity(self):
        self.missing(S)

    def test_missing_review_comments_by_review_tier(self):
        self.missing(T)

    def test_missing_review_comments_by_comment_type(self):
        self.missing(C)

    def test_missing_review_comments_by_customization(self):
        self.missing(U)

    def test_missing_no_human(self):
        self.missing(N)

    def test_two_missing_reports_table_order_first(self):
        record = base()
        del record['copilot_code_review'][E]
        del record['copilot_code_review'][A]
        self.check(record, 'copilot_code_review field missing: ' + E)

    def test_missing_reported_before_extra(self):
        record = base()
        del record['copilot_code_review'][E]
        record['copilot_code_review']['extra'] = 1
        self.check(record, 'copilot_code_review field missing: ' + E)

    def test_extra_outcome_field_echoed(self):
        record = base()
        record['copilot_code_review'].update({'extra': 1})
        self.check(record, 'copilot_code_review extra field: extra')

    def test_two_extras_reports_sorted_first(self):
        record = base()
        record['copilot_code_review'].update({'z': 1, 'a': 1})
        self.check(record, 'copilot_code_review extra field: a')

    def test_extra_outcome_field_rejected(self):
        record = base()
        record['copilot_code_review'].update({'bad\n': 1})
        self.check(record, 'copilot_code_review extra field: rejected')

    def test_bool_total_comments_evaluated(self):
        self.outcome_value(E, True, E + ' is not an integer')

    def test_float_total_comments_evaluated(self):
        self.outcome_value(E, 1.0, E + ' is not an integer')

    def test_string_total_comments_evaluated(self):
        self.outcome_value(E, '1', E + ' is not an integer')

    def test_null_total_comments_evaluated(self):
        self.outcome_value(E, None, E + ' is not an integer')

    def test_exponent_total_comments_evaluated(self):
        self.outcome_value(E, 1e2, E + ' is not an integer')

    def test_negative_total_comments_evaluated(self):
        self.outcome_value(E, -1, E + ' negative')

    def test_bool_total_comments_addressed(self):
        self.outcome_value(A, True, A + ' is not an integer')

    def test_negative_total_comments_addressed(self):
        self.outcome_value(A, -1, A + ' negative')

    def test_bool_reported_before_later_negative(self):
        record = base()
        record['copilot_code_review'].update({E: True, A: -1})
        self.check(record, E + ' is not an integer')

    def test_addressed_exceeds_evaluated(self):
        record = base()
        record['copilot_code_review'].update({E: 1, A: 2})
        self.check(record, A + ' exceeds ' + E)

    def test_minus_zero_prints_zero(self):
        data = json.dumps(base()).replace('\"total_comments_evaluated\": 0', '\"total_comments_evaluated\": -0').encode()
        self.assertIn('total_comments_evaluated: 0\n', cli.check_bytes(data, 'input')[1])

    def test_40_digit_count_ok(self):
        record = base()
        record['copilot_code_review'][E] = int('9' * 40)
        self.check(record)

    def test_4300_digit_count_ok(self):
        record = base()
        record['copilot_code_review'][E] = int('9' * 4300)
        self.check(record)

    def test_severity_not_array(self):
        self.outcome_value(S, 'x', S + ' is not an array')

    def test_review_tier_not_array(self):
        self.outcome_value(T, 'x', T + ' is not an array')

    def test_comment_type_not_array(self):
        self.outcome_value(C, 'x', C + ' is not an array')

    def test_customization_not_array(self):
        self.outcome_value(U, 'x', U + ' is not an array')

    def test_severity_entry_not_object(self):
        self.outcome_value(S, [None], S + '[0] is not an object')

    def test_second_entry_not_object(self):
        self.outcome_value(S, [row('severity', 'high'), None], S + '[1] is not an object')

    def test_severity_missing_severity(self):
        item = row('severity', 'high')
        del item['severity']
        self.outcome_value(S, [item], S + '[0] field missing: ' + 'severity')

    def test_severity_missing_evaluated(self):
        item = row('severity', 'high')
        del item[E]
        self.outcome_value(S, [item], S + '[0] field missing: ' + E)

    def test_severity_missing_addressed(self):
        item = row('severity', 'high')
        del item[A]
        self.outcome_value(S, [item], S + '[0] field missing: ' + A)

    def test_entry_missing_before_extra(self):
        item = {E: 0, A: 0, 'extra': 1}
        self.outcome_value(S, [item], S + '[0] field missing: severity')

    def test_severity_extra_echoed(self):
        item = row('severity', 'high')
        item['extra'] = 1
        self.outcome_value(S, [item], S + '[0] extra field: extra')

    def test_severity_extra_rejected(self):
        item = row('severity', 'high')
        item['bad key'] = 1
        self.outcome_value(S, [item], S + '[0] extra field: rejected')

    def test_comment_type_extra_rejected(self):
        item = row('comment_type', 'bug')
        item['bad key'] = 1
        self.outcome_value(C, [item], C + '[0] extra field: rejected')

    def test_severity_critical(self):
        self.array_row(S, 'severity', 'critical', S + '[0] severity not allowed: critical')

    def test_severity_upper_rejected(self):
        self.array_row(S, 'severity', 'HIGH', S + '[0] severity not allowed: rejected')

    def test_severity_space_rejected(self):
        self.array_row(S, 'severity', 'high value', S + '[0] severity not allowed: rejected')

    def test_review_tier_ultra(self):
        self.array_row(T, 'review_tier', 'ultra', T + '[0] review_tier not allowed: ultra')

    def test_comment_type_bad_rejected(self):
        self.array_row(C, 'comment_type', 'bad value', C + '[0] comment_type not allowed: rejected')

    def test_customization_plugin_rejected(self):
        self.array_row(U, 'customization', 'plugin', U + '[0] customization not allowed: plugin')

    def test_customization_space_rejected(self):
        self.array_row(U, 'customization', 'bad value', U + '[0] customization not allowed: rejected')

    def test_severity_count_bool(self):
        self.array_row(S, 'severity', 'high', S + '[0] ' + E + ' is not an integer', evaluated=True)

    def test_severity_count_negative(self):
        self.array_row(S, 'severity', 'high', S + '[0] ' + E + ' negative', evaluated=-1)

    def test_severity_row_addressed_exceeds(self):
        self.array_row(S, 'severity', 'high', S + '[0] ' + A + ' exceeds ' + E, addressed=1)

    def test_severity_duplicate(self):
        item = row('severity', 'high')
        self.outcome_value(S, [item, item.copy()], S + ' duplicate: high')

    def test_review_tier_duplicate(self):
        item = row('review_tier', 'lite')
        self.outcome_value(T, [item, item.copy()], T + ' duplicate: lite')

    def test_comment_type_duplicate(self):
        item = row('comment_type', 'bug')
        self.outcome_value(C, [item, item.copy()], C + ' duplicate: bug')

    def test_customization_duplicate(self):
        item = row('customization', 'none')
        self.outcome_value(U, [item, item.copy()], U + ' duplicate: none')

    def test_duplicate_wins_over_sum(self):
        item = row('severity', 'high', 2)
        self.outcome_value(S, [item, item.copy()], S + ' duplicate: high')

    def test_severity_sum_exceeds(self):
        self.array_row(S, 'severity', 'high', S + ' evaluated exceeds ' + E, evaluated=2, total=1)

    def test_review_tier_sum_exceeds(self):
        self.array_row(T, 'review_tier', 'lite', T + ' evaluated exceeds ' + E, evaluated=2, total=1)

    def test_severity_sum_less_passes(self):
        self.array_row(S, 'severity', 'high', evaluated=1, total=2)

    def test_severity_sum_equal_passes(self):
        self.array_row(S, 'severity', 'high', evaluated=1, total=1)

    def test_comment_type_code_style_passes(self):
        self.array_row(C, 'comment_type', 'code_style')

    def test_comment_type_sum_may_exceed(self):
        self.array_row(C, 'comment_type', 'bug', evaluated=2, total=1)

    def test_customization_sum_may_exceed(self):
        self.array_row(U, 'customization', 'skill', evaluated=2, total=1)

    def test_customization_each_allowed_value_passes(self):
        for value in ('custom_instruction', 'skill', 'mcp_server', 'none'):
            self.array_row(U, 'customization', value)

    def test_zero_evaluated_row_passes(self):
        self.array_row(S, 'severity', 'high')

    def test_empty_arrays_pass(self):
        self.check(base())

    def test_no_human_bool(self):
        self.outcome_value(N, True, N + ' is not an integer')

    def test_no_human_negative(self):
        self.outcome_value(N, -1, N + ' negative')

    def test_pull_requests_required(self):
        record = base()
        del record['pull_requests']
        self.check(record, 'pull_requests required')

    def test_pull_requests_null(self):
        record = base()
        record['pull_requests'] = None
        self.check(record, 'pull_requests is not an object')

    def test_pull_requests_array(self):
        record = base()
        record['pull_requests'] = []
        self.check(record, 'pull_requests is not an object')

    def test_missing_total_merged(self):
        record = base()
        del record['pull_requests'][M]
        self.check(record, 'pull_requests field missing: ' + M)

    def test_missing_total_merged_reviewed_by_copilot(self):
        record = base()
        del record['pull_requests'][R]
        self.check(record, 'pull_requests field missing: ' + R)

    def test_total_merged_bool(self):
        self.pull_value(M, True, 'pull_requests field not an integer: ' + M)

    def test_total_merged_float(self):
        self.pull_value(M, 1.0, 'pull_requests field not an integer: ' + M)

    def test_total_merged_string(self):
        self.pull_value(M, '1', 'pull_requests field not an integer: ' + M)

    def test_reviewed_bool(self):
        self.pull_value(R, True, 'pull_requests field not an integer: ' + R)

    def test_total_merged_negative(self):
        self.pull_value(M, -1, 'pull_requests field negative: ' + M)

    def test_negative_wins_over_later_exceeds(self):
        record = base()
        record['pull_requests'] = {M: -1, R: 1}
        self.check(record, 'pull_requests field negative: ' + M)

    def test_reviewed_exceeds_merged(self):
        record = base()
        record['pull_requests'] = {M: 0, R: 1}
        self.check(record, R + ' exceeds ' + M)

    def test_equal_merge_bounds_pass(self):
        record = base()
        record['pull_requests'] = {M: 1, R: 1}
        record['copilot_code_review'][N] = 1
        self.check(record)

    def test_no_human_exceeds_reviewed(self):
        self.outcome_value(N, 1, N + ' exceeds ' + R)

    def test_applied_suggestions_may_exceed_generated(self):
        record = base()
        record['pull_requests'].update({'total_suggestions': 0, 'total_applied_suggestions': 1, 'total_copilot_suggestions': 0, 'total_copilot_applied_suggestions': 1})
        self.check(record)

    def test_float_median_ignored(self):
        record = base()
        record['pull_requests']['median_minutes_to_merge'] = 1.5
        self.check(record)

    def test_top_level_ids_not_printed(self):
        record = base()
        record.update({'organization_id': 'secret', 'repo_name': 'private'})
        result = self.check(record)
        self.assertNotIn('secret', result[1] + result[2])
        self.assertNotIn('private', result[1] + result[2])

    def test_whitespace_around_json_ok(self):
        result = cli.check_bytes(b' \n' + json.dumps(base()).encode() + b' \n', 'input')
        self.assertEqual(result[0], 0)

    def test_final_newline_on_success(self):
        self.assertTrue(self.check(base())[1].endswith('\n'))

    def test_samples_delta_exit_0(self):
        self.sample('delta', (0, DELTA, ''))

    def test_samples_epsilon_exit_0(self):
        self.sample('epsilon', (0, EPSILON, ''))

    def test_samples_addressed_exceeds_exit_1(self):
        path = 'samples/addressed-exceeds.json'
        self.sample('addressed-exceeds', (1, '', path + ': ' + A + ' exceeds ' + E + '\n'))
