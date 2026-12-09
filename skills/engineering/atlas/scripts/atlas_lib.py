"""atlas.json・layout.json・notice.json の読み込み、検査、赤（まとまっていないもの）の計算。

生成（build.py）と検査（check.py）が同じ計算を使う。標準ライブラリのみ。
"""
import json
import math
import sys
from pathlib import Path

VERSION = 1
TABS = ("types", "data", "ext")
MODULE = "module"  # 型を持たないファイルを 1 つの型として扱うときの kind

# 項目の定義。値は (必須のキー, 任意のキー)。ここに無いキーは誤りにする。
SCHEMA = {
    "atlas": ({"version", "repo", "commit", "scope", "types", "data", "ext"}, set()),
    "scope": ({"roots"}, {"excluded", "note"}),
    "types": ({"nodes", "refs", "boundaries"}, {"patterns"}),
    "node": ({"id", "name", "kind", "place"}, {"in"}),
    "ref": ({"id", "from", "to", "kind", "places"}, set()),
    "boundary": ({"id", "name", "shape", "via", "inside", "same_side", "allowed", "hides", "shows"}, set()),
    "side": (set(), {"types", "dirs"}),
    "pattern": ({"id", "kind", "roles"}, {"boundary"}),
    "data": ({"stores", "relations", "access"}, set()),
    "store": ({"id", "name", "kind", "fields", "window"}, {"type"}),
    "field": ({"name", "type"}, {"key"}),
    "relation": ({"id", "from", "to", "kind", "from_card", "to_card"}, {"label"}),
    "end": ({"store", "field"}, set()),
    "access": ({"id", "type", "store", "mode", "places"}, set()),
    "ext": ({"things", "touches"}, set()),
    "thing": ({"id", "name", "dir"}, {"note"}),
    "touch": ({"id", "type", "thing", "verb", "places"}, set()),
    "place": ({"file", "lines"}, set()),
    "layout": ({"version", "types", "data", "ext"}, set()),
    "layout_types": ({"boxes"}, {"groups", "order"}),
    "layout_tab": ({"boxes"}, set()),
    "group": ({"name", "members"}, set()),
    "notice_file": ({"version", "notices"}, set()),
    "notice": ({"id", "tab", "targets", "fact"}, {"places", "unverified"}),
}
# 値の型。ここに無い項目は文字列。"strs" は文字列の一覧、"items" はオブジェクトの一覧。
TYPES = {
    "atlas": {"version": "int", "scope": "dict", "types": "dict", "data": "dict", "ext": "dict"},
    "scope": {"roots": "strs", "excluded": "strs"},
    "types": {"nodes": "items", "refs": "items", "boundaries": "items", "patterns": "items"},
    "node": {"place": "dict"},
    "ref": {"places": "items"},
    "boundary": {"via": "strs", "allowed": "strs", "inside": "dict", "same_side": "dict"},
    "side": {"types": "strs", "dirs": "strs"},
    "pattern": {"roles": "dict"},
    "data": {"stores": "items", "relations": "items", "access": "items"},
    "store": {"fields": "items", "window": "strs"},
    "field": {"key": "bool"},
    "relation": {"from": "dict", "to": "dict"},
    "access": {"places": "items"},
    "ext": {"things": "items", "touches": "items"},
    "touch": {"places": "items"},
    "place": {"lines": "ints"},
    "layout": {"version": "int", "types": "dict", "data": "dict", "ext": "dict"},
    "layout_types": {"boxes": "dict", "groups": "items", "order": "strs"},
    "layout_tab": {"boxes": "dict"},
    "group": {"members": "strs"},
    "notice_file": {"version": "int", "notices": "items"},
    "notice": {"id": "id", "targets": "strs", "places": "items"},
}
TYPE_CHECKS = {
    "str": (lambda v: isinstance(v, str), "文字列"),
    "int": (lambda v: isinstance(v, int) and not isinstance(v, bool), "整数"),
    "bool": (lambda v: isinstance(v, bool), "true か false"),
    "dict": (lambda v: isinstance(v, dict), "オブジェクト"),
    "strs": (lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v), "文字列の一覧"),
    "ints": (lambda v: isinstance(v, list) and bool(v) and all(isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in v),
             "1 以上の整数の一覧"),
    "items": (lambda v: isinstance(v, list) and all(isinstance(x, dict) for x in v), "オブジェクトの一覧"),
    "id": (lambda v: isinstance(v, (int, str)) and not isinstance(v, bool), "番号か文字列"),
}
ENUMS = {
    "ref.kind": {"use", "implement"},
    "relation.kind": {"contain", "ref", "fk"},
    "card": {"one", "many"},
    "access.mode": {"read", "write"},
    "thing.dir": {"in", "out"},
}

# GoF の 23 種。値は (役, 型紙, 置き方, 最低条件)。役の名前は、GoF の本の参加者の名前を 1 語にしたもの。
# 型紙: front_back（前と奥）、rail（横木と実装）、hub（中心と放射）、chain（連なり）。
# 置き方: front（前・横木・中心・連なり）、back（奥・実装・周り）、above（上）、below（下）、side（横）に置く役。
#   front2 / back2 は、横木を 2 つ横に並べる種類の、右の横木と実装。連なりは front に書いた役の順に並ぶ。
# 最低条件: (種類, 役の一覧 A, 役の一覧 B)。
#   implement: A のどれかが B のどれかを実装する / ref: 参照する（種類を問わない）
#   ref_each: A のどれかが、B のそれぞれを参照する / either: A と B のあいだに、どちら向きかの参照がある
#   one: A に書いた型が、ちょうど 1 つ
PATTERNS = {
    "abstract-factory": (("AbstractFactory", "ConcreteFactory", "AbstractProduct", "ConcreteProduct", "Client"), "rail",
                         {"front": ("AbstractFactory",), "back": ("ConcreteFactory",), "below": ("ConcreteProduct", "AbstractProduct"),
                          "above": ("Client",)},
                         (("implement", ("ConcreteFactory",), ("AbstractFactory",)), ("ref", ("ConcreteFactory",), ("ConcreteProduct",)))),
    "builder": (("Builder", "ConcreteBuilder", "Director", "Product"), "rail",
                {"front": ("Builder",), "back": ("ConcreteBuilder",), "above": ("Director",), "below": ("Product",)},
                (("ref", ("Director",), ("Builder",)),)),
    "factory-method": (("Creator", "ConcreteCreator", "Product", "ConcreteProduct"), "rail",
                       {"front": ("Creator",), "back": ("ConcreteCreator",), "side": ("Product", "ConcreteProduct")},
                       (("implement", ("ConcreteCreator",), ("Creator",)),)),
    "prototype": (("Prototype", "ConcretePrototype", "Client"), "rail",
                  {"front": ("Prototype",), "back": ("ConcretePrototype",), "above": ("Client",)},
                  (("implement", ("ConcretePrototype",), ("Prototype",)),)),
    "singleton": (("Singleton",), "hub", {"front": ("Singleton",)}, (("one", ("Singleton",), ()),)),
    "adapter": (("Target", "Adapter", "Adaptee", "Client"), "front_back",
                {"front": ("Adapter",), "back": ("Adaptee",), "above": ("Target", "Client")},
                (("ref", ("Adapter",), ("Adaptee",)),)),
    "bridge": (("Abstraction", "RefinedAbstraction", "Implementor", "ConcreteImplementor"), "rail",
               {"front": ("Abstraction",), "back": ("RefinedAbstraction",), "front2": ("Implementor",), "back2": ("ConcreteImplementor",)},
               (("ref", ("Abstraction",), ("Implementor",)), ("implement", ("ConcreteImplementor",), ("Implementor",)))),
    "composite": (("Component", "Leaf", "Composite", "Client"), "rail",
                  {"front": ("Component",), "back": ("Leaf", "Composite"), "above": ("Client",)},
                  (("implement", ("Composite",), ("Component",)),)),
    "decorator": (("Component", "ConcreteComponent", "Decorator", "ConcreteDecorator"), "chain",
                  {"front": ("ConcreteDecorator", "Decorator", "Component", "ConcreteComponent")},
                  (("implement", ("Decorator",), ("Component",)),)),
    "facade": (("Facade", "Subsystem"), "front_back", {"front": ("Facade",), "back": ("Subsystem",)},
               (("ref", ("Facade",), ("Subsystem",)),)),
    "flyweight": (("Flyweight", "ConcreteFlyweight", "UnsharedConcreteFlyweight", "FlyweightFactory", "Client"), "hub",
                  {"front": ("FlyweightFactory",), "back": ("Flyweight", "ConcreteFlyweight", "UnsharedConcreteFlyweight", "Client")},
                  (("ref", ("FlyweightFactory",), ("Flyweight",)),)),
    "proxy": (("Subject", "Proxy", "RealSubject"), "front_back",
              {"front": ("Proxy",), "back": ("RealSubject",), "above": ("Subject",)},
              (("ref", ("Proxy",), ("RealSubject", "Subject")),)),
    "chain-of-responsibility": (("Handler", "ConcreteHandler", "Client"), "chain",
                                {"front": ("ConcreteHandler",), "above": ("Handler", "Client")},
                                (("implement", ("ConcreteHandler",), ("Handler",)),)),
    "command": (("Command", "ConcreteCommand", "Client", "Invoker", "Receiver"), "rail",
                {"front": ("Command",), "back": ("ConcreteCommand",), "above": ("Invoker", "Client"),
                 "below": ("Receiver",)},
                (("ref", ("Invoker",), ("Command",)),)),
    "interpreter": (("AbstractExpression", "TerminalExpression", "NonterminalExpression", "Context", "Client"), "rail",
                    {"front": ("AbstractExpression",), "back": ("TerminalExpression", "NonterminalExpression"),
                     "above": ("Context", "Client")},
                    (("implement", ("TerminalExpression", "NonterminalExpression"), ("AbstractExpression",)),)),
    "iterator": (("Iterator", "ConcreteIterator", "Aggregate", "ConcreteAggregate"), "rail",
                 {"front": ("Iterator",), "back": ("ConcreteIterator",), "above": ("Aggregate", "ConcreteAggregate")},
                 (("implement", ("ConcreteIterator",), ("Iterator",)),)),
    "mediator": (("Mediator", "ConcreteMediator", "Colleague"), "hub",
                 {"front": ("ConcreteMediator", "Mediator"), "back": ("Colleague",)},
                 (("ref_each", ("Mediator", "ConcreteMediator"), ("Colleague",)),)),
    "memento": (("Memento", "Originator", "Caretaker"), "chain", {"front": ("Originator", "Memento", "Caretaker")},
                 (("ref", ("Originator",), ("Memento",)),)),
    "observer": (("Subject", "Observer", "ConcreteSubject", "ConcreteObserver"), "hub",
                 {"front": ("Subject", "ConcreteSubject"), "back": ("Observer", "ConcreteObserver")},
                 (("either", ("Subject", "ConcreteSubject"), ("Observer", "ConcreteObserver")),)),
    "state": (("Context", "State", "ConcreteState"), "rail",
              {"front": ("State",), "back": ("ConcreteState",), "above": ("Context",)},
              (("implement", ("ConcreteState",), ("State",)),)),
    "strategy": (("Strategy", "ConcreteStrategy", "Context"), "rail",
                 {"front": ("Strategy",), "back": ("ConcreteStrategy",), "above": ("Context",)},
                 (("implement", ("ConcreteStrategy",), ("Strategy",)),)),
    "template-method": (("AbstractClass", "ConcreteClass"), "rail",
                        {"front": ("AbstractClass",), "back": ("ConcreteClass",)},
                        (("implement", ("ConcreteClass",), ("AbstractClass",)),)),
    "visitor": (("Visitor", "ConcreteVisitor", "Element", "ConcreteElement", "ObjectStructure"), "rail",
                {"front": ("Visitor",), "back": ("ConcreteVisitor",), "front2": ("Element",), "back2": ("ConcreteElement",),
                 "above": ("ObjectStructure",)},
                (("implement", ("ConcreteVisitor",), ("Visitor",)),)),
}
CONDITION_TEXT = {"implement": "{a} が {b} を実装する", "ref": "{a} が {b} を参照する", "ref_each": "{a} が、{b} のそれぞれを参照する",
                  "either": "{a} と {b} のあいだに、どちら向きかの参照がある", "one": "{a} に書いた型が、ちょうど 1 つ"}
# 役と境界を照らし合わせる種類。抽象の型のほうが境界になりうるもの、横木が 2 つあるものは除く。
BOUNDARY_CHECKED = {kind for kind, (_, template, _, _) in PATTERNS.items()
                    if template in ("front_back", "rail") and kind not in ("adapter", "proxy", "bridge", "visitor")}


def load(atlas_dir):
    """3 つの JSON を読む。layout.json と notice.json は、無ければ None にする。"""
    atlas_dir = Path(atlas_dir)

    def read(name, required=False):
        path = atlas_dir / name
        return json.loads(path.read_text(encoding="utf-8")) if required or path.exists() else None

    return read("atlas.json", required=True), read("layout.json"), read("notice.json")


def fail(errors):
    """誤りを 1 行ずつ出して、1 で終わる。"""
    for error in errors:
        print(f"NG {error}", file=sys.stderr)
    raise SystemExit(1)


def load_or_fail(atlas_dir):
    try:
        return load(atlas_dir)
    except (OSError, json.JSONDecodeError) as error:
        fail([f"読み込めません: {error}"])


def _keys(errors, where, value, kind):
    if not isinstance(value, dict):
        errors.append(f"{where}: オブジェクトではありません")
        return False
    required, optional = SCHEMA[kind]
    missing = required - value.keys()
    for key in sorted(missing):
        errors.append(f"{where}: 必須の項目 {key} がありません")
    for key in sorted(value.keys() - required - optional):
        errors.append(f"{where}: 定義に無い項目 {key} があります")
    wrong = False
    for key in sorted(value.keys() & (required | optional)):
        accepts, label = TYPE_CHECKS[TYPES.get(kind, {}).get(key, "str")]
        if not accepts(value[key]):
            errors.append(f"{where}: {key} は{label}にします")
            wrong = True
    return not missing and not wrong


def _unique(errors, where, items):
    seen = set()
    for item in items:
        ident = item.get("id")
        if not isinstance(ident, (str, int)):
            continue  # 型の誤りは、項目ごとの検査が知らせる
        if ident in seen:
            errors.append(f"{where}: id が重複しています: {ident}")
        seen.add(ident)
    return seen


def _exists(errors, where, label, ident, ids, noun):
    if ident not in ids:
        errors.append(f"{where}: {label} が指す{noun}がありません: {ident}")


def _version(errors, name, value):
    if value["version"] != VERSION:
        errors.append(f"{name}: version は {VERSION} にします")


def _enum(errors, where, value, name):
    if value not in ENUMS[name]:
        errors.append(f"{where}: {value!r} は使えません（{' / '.join(sorted(ENUMS[name]))}）")


def _member(ident, path, side):
    """型が、境界の側（types か dirs）に入っているか。"""
    return ident in side.get("types", []) or any(path.startswith(d) for d in side.get("dirs", []))


def _role_types(pattern, group):
    """パターンの、役の一覧 group に書かれた型の id。"""
    return [ident for role in group for ident in pattern["roles"].get(role, [])]


def kind_label(kind):
    return kind.replace("-", " ").title().replace(" Of ", " of ")


def _patterns(errors, types):
    """パターンの種類、役、成り立ちの最低条件、境界との食い違いを調べる。型と参照に誤りが無いときに呼ぶ。"""
    nodes = {n["id"]: n for n in types["nodes"]}
    boundaries = {b["id"]: b for b in types["boundaries"]}
    pairs = {(r["from"], r["to"]): r["kind"] for r in types["refs"]}

    def selves(ident):  # 入れ子の中の参照は外側の型に記録されるので、外側の型でも確かめる
        found = [ident]
        while "in" in nodes[found[-1]] and nodes[found[-1]]["in"] not in found:
            found.append(nodes[found[-1]]["in"])
        return found

    def linked(a, b, kinds):
        return any(pairs.get((x, y)) in kinds for x in selves(a) for y in selves(b))

    _unique(errors, "types.patterns", types.get("patterns", []))
    for pattern in types.get("patterns", []):
        where = f"types.patterns {pattern.get('id')}"
        if not _keys(errors, where, pattern, "pattern"):
            continue
        kind, roles = pattern["kind"], pattern["roles"]
        if kind not in PATTERNS:
            errors.append(f"{where}: {kind!r} は使えません（{' / '.join(PATTERNS)}）")
            continue
        names, template, slots, conditions = PATTERNS[kind]
        broken = False
        for role, idents in roles.items():
            if role not in names:
                errors.append(f"{where}: {kind} に役 {role} はありません（{' / '.join(names)}）")
                broken = True
            elif not TYPE_CHECKS["strs"][0](idents):
                errors.append(f"{where}: 役 {role} は文字列の一覧にします")
                broken = True
            else:
                for ident in idents:
                    if ident not in nodes:
                        errors.append(f"{where}: 役 {role} が指す型がありません: {ident}")
                        broken = True
        if "boundary" in pattern and pattern["boundary"] not in boundaries:
            errors.append(f"{where}: boundary が指す境界がありません: {pattern['boundary']}")
            broken = True
        if broken:
            continue

        for test, group_a, group_b in conditions:
            a, b = _role_types(pattern, group_a), _role_types(pattern, group_b)
            kinds = ("implement",) if test == "implement" else ("use", "implement")
            if test == "one":
                met = len(a) == 1
            elif not a or not b:
                met = False
            elif test == "ref_each":
                met = all(any(linked(x, y, kinds) for x in a) for y in b)
            elif test == "either":
                met = any(linked(x, y, kinds) or linked(y, x, kinds) for x in a for y in b)
            else:
                met = any(linked(x, y, kinds) for x in a for y in b)
            if not met:
                text = CONDITION_TEXT[test].format(a=" か ".join(group_a), b=" か ".join(group_b))
                errors.append(f"{where}: {kind} の最低条件を満たしません（{text}）")

        if "boundary" in pattern and kind in BOUNDARY_CHECKED:
            boundary = boundaries[pattern["boundary"]]
            for ident in _role_types(pattern, slots.get("front", ())):
                if ident not in boundary["via"]:
                    errors.append(f"{where}: {ident} は境界 {boundary['id']} の via にありません")
            for ident in _role_types(pattern, slots.get("back", ())):
                path = nodes[ident]["place"].get("file", "")
                if not (_member(ident, path, boundary["inside"]) or _member(ident, path, boundary["same_side"])):
                    errors.append(f"{where}: {ident} は境界 {boundary['id']} の inside にも same_side にもありません")


def _places(errors, where, places):
    if not places:
        errors.append(f"{where}: 場所が 1 つもありません")
        return
    for place in places:
        _keys(errors, where, place, "place")


def validate_structure(atlas, layout, notice):
    """項目の過不足、id の重複、id どうしの参照を調べる。誤りの一覧を返す。

    layout と notice は、まだ書いていなければ None を渡す（その分は調べない）。
    """
    errors = []
    if not _keys(errors, "atlas.json", atlas, "atlas"):
        return errors
    _version(errors, "atlas.json", atlas)
    _keys(errors, "atlas.json scope", atlas["scope"], "scope")

    types, data, ext = atlas["types"], atlas["data"], atlas["ext"]
    if not (_keys(errors, "atlas.json types", types, "types") and _keys(errors, "atlas.json data", data, "data")
            and _keys(errors, "atlas.json ext", ext, "ext")):
        return errors

    type_ids = _unique(errors, "types.nodes", types["nodes"])
    for node in types["nodes"]:
        where = f"types.nodes {node.get('id')}"
        if _keys(errors, where, node, "node"):
            _places(errors, where, [node["place"]])
            if "in" in node:
                _exists(errors, where, "in", node["in"], type_ids, "型")

    ref_ids = _unique(errors, "types.refs", types["refs"])
    for ref in types["refs"]:
        where = f"types.refs {ref.get('id')}"
        if _keys(errors, where, ref, "ref"):
            _enum(errors, where, ref["kind"], "ref.kind")
            _places(errors, where, ref["places"])
            for end in ("from", "to"):
                _exists(errors, where, end, ref[end], type_ids, "型")

    _unique(errors, "types.boundaries", types["boundaries"])
    for boundary in types["boundaries"]:
        where = f"types.boundaries {boundary.get('id')}"
        if _keys(errors, where, boundary, "boundary"):
            for side in ("inside", "same_side"):
                _keys(errors, f"{where} {side}", boundary[side], "side")
            named = boundary["via"] + boundary["allowed"] + boundary["inside"].get("types", []) \
                + boundary["same_side"].get("types", [])
            for ident in named:
                if ident not in type_ids:
                    errors.append(f"{where}: 指している型がありません: {ident}")

    if not errors:
        _patterns(errors, types)

    store_ids = _unique(errors, "data.stores", data["stores"])
    fields = {}
    for store in data["stores"]:
        where = f"data.stores {store.get('id')}"
        if _keys(errors, where, store, "store"):
            for field in store["fields"]:
                _keys(errors, f"{where} fields", field, "field")
            fields[store["id"]] = {f.get("name") for f in store["fields"]}
            for ident in store["window"]:
                _exists(errors, where, "window", ident, type_ids, "型")
    relation_ids = _unique(errors, "data.relations", data["relations"])
    for relation in data["relations"]:
        where = f"data.relations {relation.get('id')}"
        if _keys(errors, where, relation, "relation"):
            _enum(errors, where, relation["kind"], "relation.kind")
            _enum(errors, where, relation["from_card"], "card")
            _enum(errors, where, relation["to_card"], "card")
            for end in ("from", "to"):
                if _keys(errors, f"{where} {end}", relation[end], "end"):
                    store, field = relation[end]["store"], relation[end]["field"]
                    if store not in store_ids:
                        errors.append(f"{where}: {end} が指すデータがありません: {store}")
                    elif field not in fields.get(store, set()):
                        errors.append(f"{where}: {end} が指す項目がありません: {store}.{field}")
    access_ids = _unique(errors, "data.access", data["access"])
    for access in data["access"]:
        where = f"data.access {access.get('id')}"
        if _keys(errors, where, access, "access"):
            _enum(errors, where, access["mode"], "access.mode")
            _places(errors, where, access["places"])
            _exists(errors, where, "type", access["type"], type_ids, "型")
            _exists(errors, where, "store", access["store"], store_ids, "データ")

    thing_ids = _unique(errors, "ext.things", ext["things"])
    for thing in ext["things"]:
        where = f"ext.things {thing.get('id')}"
        if _keys(errors, where, thing, "thing"):
            _enum(errors, where, thing["dir"], "thing.dir")
            if thing["id"] in type_ids:
                errors.append(f"{where}: 型と同じ id は使えません")
    touch_ids = _unique(errors, "ext.touches", ext["touches"])
    for touch in ext["touches"]:
        where = f"ext.touches {touch.get('id')}"
        if _keys(errors, where, touch, "touch"):
            _places(errors, where, touch["places"])
            _exists(errors, where, "type", touch["type"], type_ids, "型")
            _exists(errors, where, "thing", touch["thing"], thing_ids, "外のもの")

    # タブごとに、箱になれる id と、気づきが指せる id
    touching = {t.get("type") for t in ext["touches"]}
    boxable = {"types": type_ids, "data": store_ids, "ext": thing_ids | touching}
    targetable = {"types": type_ids | ref_ids, "data": store_ids | relation_ids | access_ids,
                  "ext": thing_ids | touch_ids | touching}

    if layout is not None and _keys(errors, "layout.json", layout, "layout"):
        _version(errors, "layout.json", layout)
        for tab in TABS:
            where = f"layout.json {tab}"
            if not _keys(errors, where, layout[tab], "layout_types" if tab == "types" else "layout_tab"):
                continue
            for ident, position in layout[tab]["boxes"].items():
                if ident not in boxable[tab]:
                    errors.append(f"{where}: 箱が指す id がありません: {ident}")
                if not (isinstance(position, list) and len(position) == 2
                        and all(isinstance(n, (int, float)) for n in position)):
                    errors.append(f"{where}: 位置は [x, y] にします: {ident}")
            if "order" in layout[tab] and sorted(layout[tab]["order"]) != sorted(b.get("id") for b in types["boundaries"]):
                errors.append(f"{where}: order には、すべての境界の id を 1 回ずつ書きます")
            for group in layout[tab].get("groups", []):
                if _keys(errors, f"{where} groups", group, "group"):
                    for ident in group["members"]:
                        if ident not in layout[tab]["boxes"]:
                            errors.append(f"{where}: まとまり {group['name']} が、箱の無い id を指しています: {ident}")

    if notice is not None and _keys(errors, "notice.json", notice, "notice_file"):
        _version(errors, "notice.json", notice)
        _unique(errors, "notice.json", notice["notices"])
        for item in notice["notices"]:
            where = f"notice.json {item.get('id')}"
            if not _keys(errors, where, item, "notice"):
                continue
            if item["tab"] not in TABS:
                errors.append(f"{where}: tab は {' / '.join(TABS)} のどれかにします")
                continue
            if not item["targets"]:
                errors.append(f"{where}: targets が空です")
            for ident in item["targets"]:
                if ident not in targetable[item["tab"]]:
                    errors.append(f"{where}: targets が指す id がありません: {ident}")
            if "places" in item:
                _places(errors, where, item["places"])
    return errors


def validate_places(atlas, notice, repo_root):
    """場所（file と行）が実在するか、指した行にその名前が書かれているかを調べる。"""
    repo_root = Path(repo_root).resolve()
    errors, cache = [], {}

    def lines_of(rel):
        if rel not in cache:
            path = (repo_root / rel).resolve()
            cache[rel] = path.read_text(encoding="utf-8", errors="replace").splitlines() \
                if path.is_relative_to(repo_root) and path.is_file() else None
        return cache[rel]

    def check(where, places, name=None):
        for place in places:
            text = lines_of(place["file"])
            if text is None:
                errors.append(f"{where}: ファイルがありません: {place['file']}")
                continue
            for number in place["lines"]:
                if number > len(text):
                    errors.append(f"{where}: {place['file']} は {len(text)} 行です。{number} 行目はありません")
                elif name and name not in text[number - 1]:
                    errors.append(f"{where}: {place['file']}:{number} に {name} が書かれていません")

    names = {n["id"]: n["name"] for n in atlas["types"]["nodes"]}
    for node in atlas["types"]["nodes"]:
        where = f"types.nodes {node['id']}"
        if node["kind"] == MODULE:
            # モジュールは宣言の行を持たないので、ファイル名かディレクトリ名で確かめる
            check(where, [node["place"]])
            path = Path(node["place"]["file"])
            if node["name"] not in (path.stem, path.parent.name):
                errors.append(f"{where}: {node['place']['file']} のファイル名にもディレクトリ名にも {node['name']} がありません")
        else:
            check(where, [node["place"]], node["name"])
    for ref in atlas["types"]["refs"]:
        check(f"types.refs {ref['id']}", ref["places"], names[ref["to"]])
    for access in atlas["data"]["access"]:
        check(f"data.access {access['id']}", access["places"])
    for touch in atlas["ext"]["touches"]:
        check(f"ext.touches {touch['id']}", touch["places"])
    for item in (notice or {}).get("notices", []):
        check(f"notice.json {item['id']}", item.get("places", []))
    return errors


def _count(places):
    return sum(len(p["lines"]) for p in places)


def derive(atlas):
    """赤（1 か所にまとまっていないもの）を、記録から計算する。"""
    types, data, ext = atlas["types"], atlas["data"], atlas["ext"]
    file_of = {n["id"]: n["place"]["file"] for n in types["nodes"]}

    bypass = []
    for boundary in types["boundaries"]:
        for ref in types["refs"]:
            if ref["from"] in boundary["allowed"] or not _member(ref["to"], file_of[ref["to"]], boundary["inside"]):
                continue
            places = [p for p in ref["places"] if not _member(ref["from"], p["file"], boundary["same_side"])]
            if places:
                bypass.append({"boundary": boundary["id"], "ref": ref["id"], "from": ref["from"], "to": ref["to"],
                               "places": places, "count": _count(places)})

    windows = {s["id"]: set(s["window"]) for s in data["stores"]}
    outside = [{"access": a["id"], "type": a["type"], "store": a["store"], "mode": a["mode"],
                "places": a["places"], "count": _count(a["places"])}
               for a in data["access"] if a["type"] not in windows[a["store"]]]

    touchers = {}
    for touch in ext["touches"]:
        found = touchers.setdefault(touch["thing"], [])
        if touch["type"] not in found:
            found.append(touch["type"])
    scattered = [{"thing": thing["id"], "types": touchers[thing["id"]]}
                 for thing in ext["things"] if len(touchers.get(thing["id"], [])) > 1]

    def totals(items, key):
        found = {}
        for item in items:
            found[item[key]] = found.get(item[key], 0) + item["count"]
        return found

    roles, kinds = {}, {}  # 型の id → パターンでの役の名前、パターンの id → 種類の表示名。図のラベルに使う
    for pattern in types.get("patterns", []):
        kinds[pattern["id"]] = kind_label(pattern["kind"])
        for role, idents in pattern["roles"].items():
            for ident in idents:
                if role not in roles.setdefault(ident, []):
                    roles[ident].append(role)

    return {
        "types": {"bypass": bypass, "count": sum(b["count"] for b in bypass), "roles": roles, "kinds": kinds,
                  "by_from": totals(bypass, "from"), "by_boundary": totals(bypass, "boundary")},
        "data": {"outside": outside, "count": sum(o["count"] for o in outside), "by_store": totals(outside, "store")},
        "ext": {"scattered": scattered, "count": len(scattered), "touchers": touchers},
    }




# ---- 「型と境界」のタブの位置 ----------------------------------------------------
BOX_W, BOX_H, BOX_GAP = 200, 46, 40
TAG_W, TAG_H, TAG_GAP, TAG_COLS = 150, 30, 14, 6
LABEL_W, BAND_MIN_W, BAND_GAP = 240, 700, 100
CLUSTER_ROW_W, CLUSTER_GAP = 1600, 60  # 境界に結び付けていないパターンの囲みは、この幅で折り返して横に並べる
# 型紙ごとに、置き方（front / back / above / below / side）を帯のどの行に置くか
ROWS = {"front_back": {"front": "wall", "back": "tags", "above": "users"},
        "rail": {"front": "wall", "back": "impl", "front2": "wall", "back2": "impl", "above": "users", "below": "tags",
                 "side": "side"},
        "hub": {"front": "wall", "back": "wall"},
        "chain": {"front": "wall", "above": "users"}}


def figure(atlas, layout, derived):
    """境界を壁、パターンを型紙の形にした位置を計算する。境界もパターンも無ければ None（layout の位置を使う）。

    1 つの型は 1 回だけ置く。先に置いた型は、後の手順では動かさない。線は足さない（描くのは記録にある参照だけ）。
    """
    types = atlas["types"]
    boundaries, patterns = types["boundaries"], types.get("patterns", [])
    if not boundaries and not patterns:
        return None
    nodes = {n["id"]: n for n in types["nodes"]}
    by_id = {b["id"]: b for b in boundaries}
    ordered = [by_id[i] for i in layout["types"].get("order", list(by_id))]
    bypass = derived["types"]["bypass"]

    shown = list(dict.fromkeys(
        list(layout["types"]["boxes"]) + [i for b in ordered for i in b["via"]]
        + [i for p in patterns for idents in p["roles"].values() for i in idents]
        + [i for b in bypass for i in (b["from"], b["to"])]))
    path = {i: nodes[i]["place"]["file"] for i in shown}

    # 1. 境界ごとの帯に置く。via、inside、same_side、allowed、使う側の順で、最初に当てはまった所に置く
    placed = {}  # 型の id → (帯の id, 行)
    belongs = (("wall", lambda b, i: i in b["via"]), ("tags", lambda b, i: _member(i, path[i], b["inside"])),
               ("tags", lambda b, i: _member(i, path[i], b["same_side"])), ("side", lambda b, i: i in b["allowed"]))
    for row, test in belongs:
        for boundary in ordered:
            for ident in shown:
                if ident not in placed and test(boundary, ident):
                    placed[ident] = (boundary["id"], row)
    uses = {(r["from"], r["to"]) for r in types["refs"]}
    for boundary in ordered:
        red = {b["from"] for b in bypass if b["boundary"] == boundary["id"]}
        for ident in shown:
            if ident not in placed and (ident in red or any((ident, via) in uses for via in boundary["via"])):
                placed[ident] = (boundary["id"], "users")

    # 2. パターンを置く。境界に結び付いたものは帯の中で並べ直し、そうでないものは壁の列の下にまとめる
    roles = derived["types"]["roles"]
    band_kinds = {b["id"]: [] for b in ordered}
    rails, frames_of, centers, chains, clusters, owned = {}, {}, {}, {}, [], set()
    lane = {}  # 実装の型 → (帯, 何番目の横木の下か)
    singles = set()  # Singleton の型。二重の枠で描く
    for pattern in patterns:
        kind = pattern["kind"]
        names, template, slots, _ = PATTERNS[kind]
        band = pattern.get("boundary")
        if band:
            band_kinds[band].append(kind_label(kind))
        if kind == "singleton":
            singles.update(pattern["roles"]["Singleton"])
        home = band or f"pattern {pattern['id']}"
        first = home not in owned
        owned.add(home)
        if not band:
            clusters.append((home, kind, template))
        walled = set(by_id[band]["via"]) if band else set()  # 境界になっている型は、壁から動かさない
        slot_of = {role: slot for slot, group in slots.items() for role in group}
        moved = set()
        for role in names:  # 1 つの型を 2 つの役に書いたときは、表で先に出てくる役で置く
            for ident in pattern["roles"].get(role, []) if role in slot_of else ():
                row = ROWS[template][slot_of[role]]
                if ident in moved or (ident in walled and row != "wall"):
                    continue
                if ident not in placed or (first and placed[ident][0] == home):
                    placed[ident] = (home, row)
                    moved.add(ident)
        if not first:
            continue

        def on(slot, row):
            return list(dict.fromkeys(i for i in _role_types(pattern, slots.get(slot, ())) if placed.get(i) == (home, row)))

        if template == "rail":
            heads = []
            for front, back in (("front", "back"), ("front2", "back2")):
                for head in on(front, "wall")[:1]:
                    heads.append(head)
                    for ident in on(back, "impl"):
                        lane.setdefault(ident, (home, len(heads) - 1))
            if heads:
                rails[home] = heads
        fronts = on("front", "wall")
        if fronts and template == "hub":
            centers[home] = fronts[0]
        if fronts and template == "chain":
            chains[home] = fronts
        if fronts and template == "front_back" and band:
            frames_of[home] = (kind_label(kind), fronts)

    def row_of(home, row):
        return [i for i in shown if placed.get(i) == (home, row)]

    def tag_rows(idents):
        return [idents[n:n + TAG_COLS] for n in range(0, len(idents), TAG_COLS)]

    def line_width(count, width, gap):
        return count * width + max(0, count - 1) * gap

    def lanes(home):
        """横木と、その下に並べる実装の組。後のパターンが足した実装は、最後の横木の下に置く。"""
        heads = rails.get(home, [])
        groups = [[] for _ in heads]
        for ident in row_of(home, "impl") if heads else ():
            at = lane.get(ident, ("", 0))
            groups[at[1] if at[0] == home else -1].append(ident)
        return list(zip(heads, groups))

    def lane_width(impls):
        return max(line_width(len(impls), BOX_W, BOX_GAP), 2 * BOX_W + BOX_GAP)

    def wall_row(home):  # 連なりは、役に書いた順に並べる
        row = row_of(home, "wall")
        chain = [i for i in chains.get(home, []) if i in row]
        return chain + [i for i in row if i not in chain]

    def wall_width(home):
        pairs = lanes(home)
        count = len(row_of(home, "wall")) - len(pairs)
        width = sum(lane_width(impls) for _, impls in pairs) + max(0, len(pairs) - 1) * BOX_GAP
        return width + line_width(count, BOX_W, BOX_GAP) + (BOX_GAP if pairs and count else 0)

    def band_width(home):
        loose = 0 if rails.get(home) else line_width(len(row_of(home, "impl")), BOX_W, BOX_GAP)
        return max(wall_width(home), loose, line_width(len(row_of(home, "users")), BOX_W, BOX_GAP),
                   line_width(min(len(row_of(home, "tags")), TAG_COLS), TAG_W, TAG_GAP))

    content_w = max([BAND_MIN_W] + [band_width(b["id"]) for b in ordered])
    out, walls, frames = {}, [], []

    def put(ident, x, y, shape, width=None):
        w, h = (TAG_W, TAG_H) if shape == "tag" else (width or BOX_W, BOX_H)
        # fold: 畳んだ型。畳んだ型どうしの線は、押すまで出さない（壁の下の札と、実装の行）
        out[ident] = {"x": round(x), "y": round(y), "w": w, "h": h, "shape": shape, "roles": roles.get(ident, []),
                      "fold": placed.get(ident, ("", ""))[1] in ("tags", "impl"), "common": False,
                      "double": ident in singles}

    def put_line(idents, y, shape, x=None, span=(LABEL_W, content_w)):
        width, gap = (TAG_W, TAG_GAP) if shape == "tag" else (BOX_W, BOX_GAP)
        x = span[0] + (span[1] - line_width(len(idents), width, gap)) / 2 if x is None else x
        for n, ident in enumerate(idents):
            put(ident, x + n * (width + gap), y, shape)

    def put_band(home, top, wall, left=LABEL_W, width=content_w):
        span = (left, width)
        users = row_of(home, "users")
        if users:
            put_line(users, top, "box", span=span)
        wall_y = top + (BOX_H + 64 if users else 30) + BOX_H / 2  # 壁の線の高さ。壁の行の箱は、この線に重ねる
        pairs = lanes(home)
        x = left + (width - wall_width(home)) / 2
        lane_x = []
        for head, impls in pairs:
            put(head, x, wall_y - BOX_H / 2, "rail", lane_width(impls))
            lane_x.append(x)
            x += lane_width(impls) + BOX_GAP
        heads = [head for head, _ in pairs]
        put_line([i for i in wall_row(home) if i not in heads], wall_y - BOX_H / 2, "box", x)
        right = left + width + 20
        put_line(row_of(home, "side"), wall_y - BOX_H / 2, "box", right + 60)
        bottom = wall_y + BOX_H / 2
        impl = row_of(home, "impl")
        if impl:
            for (_, impls), lx in zip(pairs, lane_x):
                put_line(impls, bottom + 48, "box", lx)
            if not pairs:
                put_line(impl, bottom + 48, "box", span=span)
            bottom += 48 + BOX_H
        tags = tag_rows(row_of(home, "tags"))
        for n, line in enumerate(tags):
            put_line(line, bottom + 40 + n * (TAG_H + TAG_GAP), "tag", span=span)
        bottom += (40 + len(tags) * TAG_H + (len(tags) - 1) * TAG_GAP) if tags else 0
        if home in frames_of:
            label, fronts = frames_of[home]
            xs = [out[i]["x"] for i in fronts]
            frames.append({"x": min(xs) - 14, "y": round(wall_y - BOX_H / 2 - 30), "w": max(xs) + BOX_W - min(xs) + 28,
                           "h": BOX_H + 44, "label": label, "accent": True})
        if wall:
            walls.append({"id": home, "name": wall["name"], "patterns": band_kinds[home], "x1": 0, "x2": right,
                          "y": round(wall_y)})
        return bottom

    top = 0
    for boundary in ordered:
        top = put_band(boundary["id"], top, boundary) + BAND_GAP

    # 境界に結び付けていないパターンは、その場で型紙の形に置いてから、囲みごと壁の列の下へ横に並べる
    boxes = []  # (種類, 囲みに入る型の位置, 囲みの左上の x, y, 幅, 高さ)。位置はまだ、その場の座標
    for home, kind, template in clusters:
        before = set(out)
        if template == "hub":  # 中心を真ん中に、相手を周りに置く
            center = [centers[home]] if home in centers else []
            around = [i for i in row_of(home, "wall") if i not in center]
            radius = 120 + 16 * len(around) if around else 0
            put_line(center, radius, "box", -BOX_W / 2)
            for n, ident in enumerate(around):
                angle = 2 * math.pi * n / len(around) - math.pi / 2
                put(ident, 2.2 * radius * math.cos(angle) - BOX_W / 2, radius + radius * math.sin(angle), "box")
        else:
            put_band(home, 0, None, 0, band_width(home))
        mine = [out[i] for i in out if i not in before]
        if not mine:
            continue  # 役の型がすべて先に置かれている。囲みだけを描かず、役の名前のラベルに任せる
        x0, y0 = min(n["x"] for n in mine), min(n["y"] for n in mine)
        x1, y1 = max(n["x"] + n["w"] for n in mine), max(n["y"] + n["h"] for n in mine)
        boxes.append((kind, mine, x0 - 20, y0 - 36, x1 - x0 + 40, y1 - y0 + 56))
    # 折り返す幅は、全体がおよそ横長（縦の 2 倍弱の幅）になるように決める
    limit = max(CLUSTER_ROW_W, LABEL_W + content_w + 20, math.sqrt(2 * sum(b[4] * b[5] for b in boxes)))
    row_top, cursor, row_h = round(top), 0, 0
    for kind, mine, fx, fy, w, h in boxes:
        if cursor and cursor + w > limit:
            row_top, cursor, row_h = row_top + row_h + CLUSTER_GAP, 0, 0
        for n in mine:
            n.update(x=n["x"] + cursor - fx, y=n["y"] + row_top - fy)
        frames.append({"x": cursor, "y": row_top, "w": w, "h": h, "label": kind_label(kind), "accent": False})
        cursor, row_h = cursor + w + CLUSTER_GAP, max(row_h, h)
    if boxes:
        top = row_top + row_h + BAND_GAP

    # 3. 残りは「共通」として、下の端にまとめる
    common = [i for i in shown if i not in out]
    for n, line in enumerate(tag_rows(common)):
        put_line(line, top + 34 + n * (TAG_H + TAG_GAP), "tag", LABEL_W)
    for ident in common:
        out[ident].update(fold=False, common=True)
    if common:
        lines = len(tag_rows(common))
        frames.append({"x": LABEL_W - 14, "y": round(top), "w": line_width(min(len(common), TAG_COLS), TAG_W, TAG_GAP) + 28,
                       "h": 34 + lines * (TAG_H + TAG_GAP) + 4, "label": "共通", "accent": False})
    return {"nodes": out, "walls": walls, "frames": frames}
