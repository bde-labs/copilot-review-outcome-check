"""Validate a saved repository review outcome without network access."""
import json
import re
import sys

EVALUATED = 'total_comments_evaluated'
ADDRESSED = 'total_comments_addressed'
NO_HUMAN = 'total_merged_no_human_change_request_after_review'
MERGED = 'total_merged'
REVIEWED = 'total_merged_reviewed_by_copilot'
ARRAYS = (
    ('review_comments_by_severity', 'severity', {'high', 'medium', 'low'}),
    ('review_comments_by_review_tier', 'review_tier', {'lite', 'balanced', 'max'}),
    ('review_comments_by_comment_type', 'comment_type', None),
    ('review_comments_by_customization', 'customization', {'custom_instruction', 'skill', 'mcp_server', 'none'}),
)
OUTCOME_FIELDS = (EVALUATED, ADDRESSED) + tuple(a[0] for a in ARRAYS) + (NO_HUMAN,)


class DuplicateKey(Exception):
    pass


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKey
        result[key] = value
    return result


def _integer(token):
    if len(token.lstrip('-')) > 4300:
        raise ValueError('integer too long')
    return int(token)


def _constant(token):
    raise ValueError('invalid constant')


def _too_deep(text):
    depth = 0
    in_string = False
    escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in '[{':
            depth += 1
            if depth > 100:
                return True
        elif char in ']}':
            depth -= 1
    return False


def _duplicate_key(text):
    """Scan object keys even when a value later makes the JSON invalid."""
    stack = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == '"':
            try:
                value, end = json.decoder.scanstring(text, index + 1, True)
            except (ValueError, RecursionError):
                # Skip an invalid string so later object keys can still be checked.
                end = index + 1
                escaped = False
                while end < len(text):
                    current = text[end]
                    end += 1
                    if escaped:
                        escaped = False
                    elif current == '\\':
                        escaped = True
                    elif current == '"':
                        break
                index = end
                continue
            next_index = end
            while next_index < len(text) and text[next_index] in ' \t\r\n':
                next_index += 1
            if (stack and stack[-1][0] == '{' and stack[-1][2]
                    and next_index < len(text) and text[next_index] == ':'):
                keys = stack[-1][1]
                if value in keys:
                    return True
                keys.add(value)
                stack[-1][2] = False
            index = end
            continue
        if char in '{[':
            stack.append([char, set(), char == '{'])
        elif char in '}]':
            if stack:
                stack.pop()
        elif char == ',' and stack and stack[-1][0] == '{':
            stack[-1][2] = True
        index += 1
    return False


def _safe_path(path):
    try:
        path.encode('utf-8')
    except UnicodeEncodeError:
        return 'path'
    return 'path' if '\n' in path or '\r' in path else path


def _extra(obj, fields):
    extra = sorted(set(obj) - set(fields))
    if not extra:
        return None
    name = extra[0]
    return name if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name) else 'rejected'


def _count(value, label):
    if not isinstance(value, int) or isinstance(value, bool):
        return label + ' is not an integer'
    if value < 0:
        return label + ' negative'
    return None


def _array(value, name, dim, allowed, total_evaluated, total_addressed):
    if not isinstance(value, list):
        return name + ' is not an array'
    seen = set()
    duplicate = None
    evaluated_rows = 0
    addressed_rows = 0
    for index, row in enumerate(value):
        prefix = f'{name}[{index}]'
        if not isinstance(row, dict):
            return prefix + ' is not an object'
        fields = (dim, EVALUATED, ADDRESSED)
        for field in fields:
            if field not in row:
                return prefix + ' field missing: ' + field
        extra = _extra(row, fields)
        if extra is not None:
            return prefix + ' extra field: ' + extra
        token = row[dim]
        if not isinstance(token, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,63}', token):
            return f'{prefix} {dim} not allowed: rejected'
        if allowed is not None and token not in allowed:
            return f'{prefix} {dim} not allowed: {token}'
        for field in (EVALUATED, ADDRESSED):
            error = _count(row[field], prefix + ' ' + field)
            if error:
                return error
        if row[ADDRESSED] > row[EVALUATED]:
            return f'{prefix} {ADDRESSED} exceeds {EVALUATED}'
        if token in seen and duplicate is None:
            duplicate = token
        seen.add(token)
        evaluated_rows += row[EVALUATED]
        addressed_rows += row[ADDRESSED]
    if duplicate is not None:
        return f'{name} duplicate: {duplicate}'
    if dim in ('severity', 'review_tier'):
        if evaluated_rows > total_evaluated:
            return f'{name} evaluated exceeds {EVALUATED}'
        if addressed_rows > total_addressed:
            return f'{name} addressed exceeds {ADDRESSED}'
    return None


def _validate(record):
    if not isinstance(record, dict):
        return 'not a repository record'
    if 'copilot_code_review' not in record:
        return 'copilot_code_review required'
    outcome = record['copilot_code_review']
    if not isinstance(outcome, dict):
        return 'copilot_code_review is not an object'
    for field in OUTCOME_FIELDS:
        if field not in outcome:
            return 'copilot_code_review field missing: ' + field
    extra = _extra(outcome, OUTCOME_FIELDS)
    if extra is not None:
        return 'copilot_code_review extra field: ' + extra
    for field in (EVALUATED, ADDRESSED):
        error = _count(outcome[field], field)
        if error:
            return error
    if outcome[ADDRESSED] > outcome[EVALUATED]:
        return f'{ADDRESSED} exceeds {EVALUATED}'
    for name, dim, allowed in ARRAYS:
        error = _array(outcome[name], name, dim, allowed, outcome[EVALUATED], outcome[ADDRESSED])
        if error:
            return error
    error = _count(outcome[NO_HUMAN], NO_HUMAN)
    if error:
        return error
    if 'pull_requests' not in record:
        return 'pull_requests required'
    pulls = record['pull_requests']
    if not isinstance(pulls, dict):
        return 'pull_requests is not an object'
    for field in (MERGED, REVIEWED):
        if field not in pulls:
            return 'pull_requests field missing: ' + field
    for field in (MERGED, REVIEWED):
        value = pulls[field]
        if not isinstance(value, int) or isinstance(value, bool):
            return 'pull_requests field not an integer: ' + field
        if value < 0:
            return 'pull_requests field negative: ' + field
    if pulls[REVIEWED] > pulls[MERGED]:
        return f'{REVIEWED} exceeds {MERGED}'
    if outcome[NO_HUMAN] > pulls[REVIEWED]:
        return f'{NO_HUMAN} exceeds {REVIEWED}'
    return None


def _output(record):
    outcome = record['copilot_code_review']
    pulls = record['pull_requests']
    lines = [f'{field}: {outcome[field]}' for field in (EVALUATED, ADDRESSED)]
    for name, dim, _ in ARRAYS:
        lines.append(dim + ':')
        for row in outcome[name]:
            lines.append(f'{row[dim]} {row[EVALUATED]} {row[ADDRESSED]}')
    lines.append(f'{NO_HUMAN}: {outcome[NO_HUMAN]}')
    lines.extend(f'{field}: {pulls[field]}' for field in (REVIEWED, MERGED))
    return '\n'.join(lines) + '\n'


def check_bytes(data, path):
    def failure(reason):
        return 1, '', f'{_safe_path(path)}: {reason}\n'

    if len(data) > 1000000:
        return failure('too large')
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        return failure('not utf-8')
    if _too_deep(text):
        return failure('not json')
    if _duplicate_key(text):
        return failure('duplicate key')
    try:
        record = json.loads(text, object_pairs_hook=_object, parse_int=_integer, parse_constant=_constant)
    except DuplicateKey:
        return failure('duplicate key')
    except (json.JSONDecodeError, ValueError, RecursionError):
        return failure('not json')
    error = _validate(record)
    if error:
        return failure(error)
    return 0, _output(record), ''


def main(argv=None):
    if argv is None:
        argv = sys.argv
    if len(argv) != 2:
        sys.stderr.write('usage: copilot-review-outcome-check FILE\n')
        return 2
    path = argv[1]
    try:
        with open(path, 'rb') as source:
            data = source.read(1000001)
    except (OSError, ValueError):
        sys.stderr.write(f'{_safe_path(path)}: cannot read\n')
        return 2
    code, stdout, stderr = check_bytes(data, path)
    sys.stdout.write(stdout)
    sys.stderr.write(stderr)
    return code
