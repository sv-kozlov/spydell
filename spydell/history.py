"""One portable event per file. Git navigation is always optional."""

from . import events, transaction, workspace
from .git_documents import resolve
from .state import StateError, _git, _repository

from .event_store import BASE, local, read_tree, records


def record(project, fields):
    root = project.planning
    event = events.validate(fields)
    name = events.location(event)
    text = events.encode(event)
    with transaction.writing(root):
        scope = workspace.checkout(root, revision=True)
        before = local(root)
        existing = records(before)
        key = event["id"]
        if key in existing:
            if event != existing[key]:
                raise StateError("Конфликт ID события. Исходная запись сохранена")
            return dict(event=event, path=name, created=False)
        if scope and scope.get("head"):
            published = records(read_tree(root, scope["head"]))
            if key in published and published[key] != event:
                raise StateError("ID уже опубликован с другим содержимым")
        folder = (root / name).parent
        for directory in (folder.parent, folder):
            if directory.resolve() != directory or (directory / ".git").exists():
                raise StateError("Недоступен каталог события")
            directory.mkdir(exist_ok=True)
        if local(root) != before or workspace.checkout(root, revision=True) != scope:
            raise StateError("Журнал или рабочая копия изменились")
        transaction.commit(root, [(name, None, text)], expected_checkout=scope)
    return dict(event=event, path=name, created=True)


def _matches(row, options):
    for key in ("id", "kind", "initiative", "slice"):
        if key in options and row.get(key) != options[key]:
            return False
    return any(all(ref.get(field) == options[key] for key, field in
                   (("change", "change"), ("subject", "id"), ("type", "kind"), ("repo", "repo"))
                   if key in options) for ref in row["refs"])


def _query(project, action, options):
    from .event_git import navigation, mutations
    root = project.planning
    ref = options.get("ref")
    sha = None
    issues = []
    if ref:
        sha = resolve(root, ref)
        source = read_tree(root, sha)
        head = source
        tracked = set(source)
    else:
        head = {}
        tracked = set()
        try:
            scope = workspace.checkout(root, revision=True)
        except StateError:
            scope = None
            issues.append(dict(code="git_unavailable"))
        if scope:
            workspace.guard(root, preview=True)
            sha = scope["head"]
        source = local(root)
        if scope:
            try:
                tracked = set(_git(root, "ls-files", "-z", "--", BASE).split("\0"))
                if sha:
                    head = read_tree(root, sha)
            except StateError:
                sha = None
                issues.append(dict(code="git_unavailable"))
            if workspace.checkout(root, revision=True) != scope:
                raise StateError("Рабочая копия изменилась во время чтения журнала")
    data = records(source)
    selected = {k: v for k, v in data.items() if _matches(v, options)}
    if action == "show" and not selected:
        raise StateError("Событие не найдено")
    total = len(selected)
    limit, offset = options.get("limit", 20), options.get("offset", 0)
    if not 1 <= limit <= 100 or offset < 0:
        raise StateError("Укажите limit от 1 до 100 и неотрицательный offset")
    ordered = sorted(selected.items(), key=lambda pair: (pair[1]["occurred_at"], pair[0]), reverse=True)
    if action == "list":
        selected = dict(ordered[offset:offset+limit])
    if action == "check":
        ordered = []
    else:
        ordered = [(k, v) for k, v in ordered if k in selected]
    rows = []
    for key, item in ordered:
        path = events.location(item)
        state = ("revision" if ref else "export" if not _repository(root) else
                 "tracked" if head.get(path) == source[path] else "local" if path in tracked else "untracked")
        rows.append(dict(event=item, path=path, state=state))
    if action == "check":
        issues.extend(events.issues(data))
        if sha:
            issues.extend(mutations(head, source, "working"))
            parents = _git(root, "rev-list", "--parents", "-1", sha).split()[1:]
            for parent in parents:
                issues.extend(mutations(read_tree(root, parent), head, parent))
            if _git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
                issues.append(dict(code="shallow"))
        else:
            issues.append(dict(code="no_revision"))
    result = dict(events=rows, issues=issues, complete=not issues, revision=sha or None)
    result.update(total=total, next_offset=offset+limit if action=="list" and offset+limit < total else None)
    if options.get("navigate"):
        sources = {"planning": (root, ref or "HEAD")}
        if project.root != root and "code_ref" in options:
            sources["code"] = (project.root, options["code_ref"])
        for alias, pair in options.get("repositories", {}).items():
            if alias in ("planning", "code"):
                raise StateError("Зарезервированный псевдоним репозитория")
            sources[events.valid(alias)] = pair
        result["navigation"] = navigation(sources, selected, data, planning_sha=sha)
    return result


def run(project, action, **options):
    if project.store:
        raise StateError("Для журнала укажите рабочую копию через planning-root")
    if (options.get("repositories") or options.get("code_ref")) and not options.get("navigate"):
        raise StateError("Для поиска по репозиториям нужен --navigate")
    if action == "new":
        return dict(id=events.new_id())
    if action == "trailers":
        ids = options.get("ids")
        if not ids:
            raise StateError("Укажите ID событий")
        return dict(lines=["Spydell: " + events.valid(key, events.UUID) for key in dict.fromkeys(ids)])
    if action == "preview":
        event = events.prepare(options.get("event"))
        if _repository(project.planning):
            workspace.guard(project.planning, preview=True)
        prior = records(local(project.planning, event["initiative"]))
        similar = [key for key, row in prior.items() if row["kind"] == event["kind"]
                   and any(ref in row["refs"] for ref in event["refs"])]
        result = dict(event=event, path=events.location(event), created=False,
                      existing=len(prior), similar=similar[:5], similar_count=len(similar),
                      advice="Check existing sources first. Record only a new reason or consequence."
                      if similar or not event.get("reason") else "Review sources before recording.")
    elif action == "record":
        result = record(project, options["event"])
    elif action == "merge":
        from .event_git import merge
        if not options.get("right"):
            raise StateError("Укажите right")
        result = merge(project.planning, options.get("left", "HEAD"), options["right"])
    elif action in ("list", "show", "check"):
        if action == "show":
            events.valid(options.get("id"), events.UUID)
        if action == "check" and options.keys() - {"ref", "navigate", "repositories", "code_ref"}:
            raise StateError("Проверка охватывает весь журнал")
        result = _query(project, action, options)
    else:
        raise StateError("Неизвестная команда истории")
    return dict(result, authorized=False)
