"""Read-only Pencil audit. The caller transports the snapshot, never a .pen path."""

from itertools import combinations
import json
import math


def _object(fields, *optional):
    return {
        "type": "object", "properties": fields, "additionalProperties": False,
        "required": [key for key in fields if key not in optional],
    }


def _list(items, minimum=0):
    return {"type": "array", "items": items, "minItems": minimum}


_ID = {"type": "string", "pattern": r"\S", "minLength": 1}
_NAME = {"type": "string"}
_NODE = _object({"id": _ID, "name": _NAME}, "name")
_NUMBER = {"type": "number", "minimum": -1e100, "maximum": 1e100}
_SIZE = {**_NUMBER, "minimum": 0}
_FRAME = _object({
    "id": _ID, "name": _NAME, "x": _NUMBER, "y": _NUMBER,
    "width": _SIZE, "height": _SIZE,
}, "name")
_SNAPSHOT = _object({
    "page": _ID,
    "frames": _list(_FRAME, 1),
    "components": _list(_NODE),
    "instances": _list(_object({"id": _ID, "ref": _ID, "screen": _ID, "name": _NAME}, "name")),
    "clipping": _list(_object({"id": _ID, "screen": _ID, "problem": _ID})),
    "duplicates": _list(_list(_ID, 2)),
})
SCHEMA = _object({
    "page": _ID, "snapshot": _SNAPSHOT,
    "index": _list(_object({"id": _ID, "name": _NAME, "ref": _ID}, "name", "ref")),
    "changed": _list(_ID), "index_markdown": _ID,
}, "page", "snapshot", "index", "changed", "index_markdown")


# Get expands refs as ordinary frames, so collect the original links first.
# Intern ordered, position-independent subtree shapes in the editor. Only
# duplicate IDs leave Pencil, not the full tree or its text and image contents.
_PENCIL = """
const requested = __PAGE__;
const page = Pages().find(p => requested === null ? p.isActive : p.id === requested)?.id;
if (!page) throw new Error("Unknown page");
const components = [], frames = [], instances = [], clipping = [];
const links = new Map(), nodes = new Map();
Get((n,c) => {
  if (n.reusable || n.type === "variants") components.push({id:n.id, name:n.name});
  if (n.ref) links.set(n.id,n.ref);
});
Get(page,(n,c) => {
  if (!c.depth) return;
  const id = n.id, b = c.bounds, parent = nodes.get(c.parentCtx.node.id);
  if (c.depth === 1 && (!["frame","ref"].includes(n.type) || n.reusable || n.enabled === false)) return;
  if (c.depth > 1 && !parent) return;
  const screen = parent ? parent.screen : id;
  if (!parent) frames.push({id,name:n.name,x:b.x,y:b.y,width:b.width,height:b.height});
  const ref = n.ref || links.get(id) || links.get(id.split("/").pop());
  if (ref) instances.push({id,ref,screen,name:n.name});
  if (c.problems) clipping.push({id,screen,problem:c.problems});
  const shape = [n.type,b.width,b.height,n.layout,n.padding,n.gap,ref];
  const entry = {id,screen,shape,children:[],linked:!!ref || parent?.linked};
  nodes.set(id,entry);
  if (parent) parent.children.push([b.x,b.y,entry]);
},{resolveInstances:true});
const shapes = new Map(), groups = new Map();
for (const node of Array.from(nodes.values()).reverse()) {
  const keys = node.children.map(([x,y,child])=>[x,y,child.key]);
  const key = JSON.stringify([node.shape,keys]);
  if (!shapes.has(key)) shapes.set(key,shapes.size);
  node.key = shapes.get(key);
  if (node.linked || !keys.length || (keys.length===1 && !node.children[0][2].children.length)) continue;
  if (!groups.has(node.key)) groups.set(node.key,[]);
  groups.get(node.key).push(node.id);
}
const duplicates = Array.from(groups.values()).filter(g=>g.length>1).map(g=>g.reverse());
Print({page,frames,components,instances,clipping,duplicates});
""".strip()


def _by_id(records):
    result = {}
    for item in records:
        if item["id"] in result:
            raise ValueError(f"Duplicate ID: {item['id']}")
        result[item["id"]] = item
    return result


def _overlaps(frames):
    def extent(a, b, axis, size):
        return min(a[axis] + a[size], b[axis] + b[size]) - max(a[axis], b[axis])

    for left, right in combinations(frames, 2):
        width = extent(left, right, "x", "width")
        height = extent(left, right, "y", "height")
        if width > 0 and height > 0:
            yield {"ids": [left["id"], right["id"]], "width": width, "height": height}


def run(args: dict) -> dict:
    """Prepare an execute snippet or check a complete single-page snapshot."""
    from jsonschema import Draft202012Validator

    error = next(Draft202012Validator(SCHEMA).iter_errors(args), None)
    if error:
        raise ValueError(f"{error.json_path}: {error.message}")
    if "snapshot" not in args:
        if args.keys() - {"page"}:
            raise ValueError("Provide snapshot to check index or changed components")
        script = _PENCIL.replace("__PAGE__", json.dumps(args.get("page")))
        return {"mode": "prepare", "complete": True, "input": script}

    snapshot = args["snapshot"]
    if args.get("page", snapshot["page"]) != snapshot["page"]:
        raise ValueError("Snapshot page mismatch")
    frames = _by_id(snapshot["frames"])
    components = _by_id(snapshot["components"])
    instances = _by_id(snapshot["instances"])
    if components.keys() & (frames.keys() | instances.keys()):
        raise ValueError("Component and consumer IDs must be distinct")
    for key in frames.keys() & instances.keys():
        if instances[key]["screen"] != key:
            raise ValueError(f"Instance screen mismatch: {key}")
    for frame in frames.values():
        for key in ("x", "y", "width", "height"):
            if not math.isfinite(frame[key]):
                raise ValueError(f"Invalid frame {frame['id']}.{key}")
    for record in [*instances.values(), *snapshot["clipping"]]:
        if record["screen"] not in frames:
            raise ValueError(f"Unknown screen: {record['screen']}")

    consumers = {key: set() for key in components}
    unresolved = []
    for item in instances.values():
        if item["ref"] not in components:
            unresolved.append(item)
        consumers.setdefault(item["ref"], set()).add(item["screen"])
    affected = {}
    for key in args.get("changed", []):
        if key not in consumers:
            raise ValueError(f"Unknown component: {key}")
        affected[key] = sorted(consumers[key])

    stale = []
    if "index_markdown" in args:
        from .workflow_tables import records

        if "index" in args:
            raise ValueError("Provide index or index_markdown")
        indexed = _by_id({"id": row["original"]} for row in
                         records(args["index_markdown"], {"name", "original"}))
        if not indexed:
            raise ValueError("Missing component table with Name and Original")
    else:
        indexed = _by_id(args.get("index", []))
    for key, expected in indexed.items():
        current = frames.get(key) or components.get(key) or instances.get(key)
        if current is None:
            stale.append({"id": key, "reason": "missing"})
            continue
        for field in ("name", "ref"):
            actual = (instances.get(key, {}) if field == "ref" else current).get(field)
            if field in expected and expected[field] != actual:
                stale.append({"id": key, "field": field, "expected": expected[field], "actual": actual})

    overlaps = list(_overlaps(frames.values()))
    return {
        "mode": "audit", "page": snapshot["page"],
        "complete": not (overlaps or unresolved or stale or snapshot["clipping"]),
        "counts": {"frames": len(frames), "components": len(components),
                   "instances": len(instances), "index": len(indexed)},
        "overlaps": overlaps, "clipping": snapshot["clipping"], "unresolved": unresolved,
        "stale": stale, "affected": affected, "duplicates": snapshot["duplicates"],
    }
