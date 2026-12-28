"""Read selected tables, including escaped pipes, excluding fenced examples."""


def records(markdown, required):
    from markdown_it import MarkdownIt

    row = headers = None
    for token in MarkdownIt().enable("table").parse(markdown):
        if token.type == "table_open":
            headers = None
        elif token.type == "tr_open":
            row = []
        elif token.type == "inline" and row is not None:
            row.append(token.content.strip().strip("`").strip())
        elif token.type == "tr_close":
            if headers is None:
                headers = [field.casefold() for field in row]
                if required <= set(headers) and len(set(headers)) != len(headers):
                    raise ValueError("Повтор колонки в таблице")
            elif required <= set(headers):
                yield dict(zip(headers, row))
            row = None
