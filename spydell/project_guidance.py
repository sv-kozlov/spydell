"""Expose OpenSpec's effective project guidance without inventing authority."""


def collect(payload, operation):
    """Deduplicate identical values while retaining their effective source roles."""
    hits, issues, by_text = [], [], {}
    context = payload.get('context')
    guidance = payload.get('operationGuidance')
    if context is not None and not isinstance(context, str):
        issues.append('OpenSpec вернул некорректный context')
        context = None
    if guidance is not None and (not isinstance(guidance, list) or
                                 any(not isinstance(value, str) for value in guidance)):
        issues.append('OpenSpec вернул некорректный operationGuidance')
        guidance = []
    values = [('context', context)] if context else []
    values.extend(('operationGuidance', value) for value in (guidance or []) if value.strip())
    for role, text in values:
        if text in by_text:
            if role not in by_text[text]['roles']:
                by_text[text]['roles'].append(role)
            continue
        hit = {'path': f'openspec instructions {operation}', 'line': len(hits) + 1,
               'text': text, 'roles': [role], 'kind': 'rule', 'required': False}
        hits.append(hit)
        by_text[text] = hit
    return hits, issues
