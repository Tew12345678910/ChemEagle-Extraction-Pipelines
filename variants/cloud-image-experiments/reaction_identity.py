"""Preserve source row identities while tolerating appended yield annotations."""
import re
from efficient import ExtractionError


def restore_review_ids(draft, reviewed):
    expected = [str(row.get('reaction_id', '')) for row in draft['reactions']]
    actual = []
    for row in reviewed['reactions']:
        label = str(row.get('reaction_id', ''))
        if label not in expected:
            match = re.fullmatch(r'(.+?),\s*\d+(?:\.\d+)?\s*%', label)
            if match and match.group(1) in expected:
                label = match.group(1)
        actual.append(label)
    if len(set(expected)) != len(expected) or sorted(actual) != sorted(expected):
        raise ExtractionError('row_identity_changed')
    for row, label in zip(reviewed['reactions'], actual):
        row['reaction_id'] = label
    return reviewed
