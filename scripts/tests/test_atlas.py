"""小さな合成リポジトリで、atlas の検査・赤の計算・生成を検証する。"""
import copy
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills/engineering/atlas"
FIXTURE = ROOT / "scripts/tests/fixtures/atlas"
SAMPLES = ROOT / "scripts/tests/fixtures/atlas-patterns"  # GoF の 23 種を 1 件ずつ持つ見本。ソースは無い
CHECK, BUILD = SKILL / "scripts/check.py", SKILL / "scripts/build.py"

sys.path.insert(0, str(SKILL / "scripts"))
import atlas_lib  # noqa: E402
sys.path.pop(0)


class Repo:
    """題材を一時領域に写し、記録を書き換えてスクリプトを実行する。"""

    def __init__(self, case, source=FIXTURE):
        self.root = Path(tempfile.mkdtemp())
        case.addCleanup(shutil.rmtree, self.root)
        shutil.copytree(source, self.root, dirs_exist_ok=True)
        self.atlas_dir = self.root / ".atlas"

    def read(self, name):
        return json.loads((self.atlas_dir / name).read_text(encoding="utf-8"))

    def edit(self, name, change):
        value = self.read(name)
        change(value)
        (self.atlas_dir / name).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def run(self, script):
        return subprocess.run([sys.executable, str(script), str(self.atlas_dir)], capture_output=True, text=True)

    def payload(self):
        html = (self.atlas_dir / "index.html").read_text(encoding="utf-8")
        return json.loads(re.search(r'<script id="payload" type="application/json">(.*?)</script>', html, re.S).group(1))


class CheckTest(unittest.TestCase):
    def assert_rejected(self, name, change, message):
        repo = Repo(self)
        repo.edit(name, change)
        result = repo.run(CHECK)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, result.stderr)

    def test_valid_record_passes_with_computed_counts(self):
        result = Repo(self).run(CHECK)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("境界を通らない参照 1", result.stdout)
        self.assertIn("窓口を通らない読み書き 1", result.stdout)
        self.assertIn("触る型が 2 つ以上ある外のもの 1", result.stdout)

    def test_record_alone_can_be_checked_before_layout_and_notice(self):
        repo = Repo(self)
        (repo.atlas_dir / "layout.json").unlink()
        (repo.atlas_dir / "notice.json").unlink()
        result = repo.run(CHECK)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("layout.json、notice.json は無いので見ていません", result.stdout)
        result = repo.run(BUILD)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("layout.json がありません", result.stderr)

    def test_duplicate_id(self):
        self.assert_rejected("atlas.json", lambda a: a["types"]["nodes"].append(copy.deepcopy(a["types"]["nodes"][0])),
                             "id が重複しています: NoteStore")

    def test_line_to_missing_id(self):
        self.assert_rejected("atlas.json", lambda a: a["types"]["refs"][0].update(to="Ghost"), "to が指す型がありません: Ghost")
        self.assert_rejected("atlas.json", lambda a: a["data"]["relations"][0]["to"].update(field="ghost"),
                             "to が指す項目がありません: notes.ghost")
        self.assert_rejected("atlas.json", lambda a: a["ext"]["touches"][0].update(thing="ghost"),
                             "thing が指す外のものがありません: ghost")

    def test_missing_file(self):
        self.assert_rejected("atlas.json", lambda a: a["types"]["nodes"][0]["place"].update(file="src/none.py"),
                             "ファイルがありません: src/none.py")

    def test_file_outside_repo(self):
        self.assert_rejected("atlas.json", lambda a: a["ext"]["touches"][0]["places"][0].update(file="../outside.py"),
                             "ファイルがありません: ../outside.py")

    def test_line_beyond_end(self):
        self.assert_rejected("atlas.json", lambda a: a["data"]["access"][0]["places"][0].update(lines=[999]),
                             "999 行目はありません")

    def test_declaration_line_without_name(self):
        self.assert_rejected("atlas.json", lambda a: a["types"]["nodes"][0]["place"].update(lines=[1]),
                             "src/store/notes.py:1 に NoteStore が書かれていません")

    def test_module_is_checked_by_file_name(self):
        module = {"id": "notes", "name": "notes", "kind": "module", "place": {"file": "src/store/notes.py", "lines": [1]}}
        repo = Repo(self)
        repo.edit("atlas.json", lambda a: a["types"]["nodes"].append(module))
        self.assertEqual(repo.run(CHECK).returncode, 0)
        self.assert_rejected("atlas.json", lambda a: a["types"]["nodes"].append(dict(module, name="memo")),
                             "ファイル名にもディレクトリ名にも memo がありません")

    def test_reference_line_without_name(self):
        self.assert_rejected("atlas.json", lambda a: a["types"]["refs"][2]["places"][0].update(lines=[10]),
                             "src/web/app.py:10 に SqliteNotes が書かれていません")

    def test_layout_points_to_missing_id(self):
        self.assert_rejected("layout.json", lambda l: l["types"]["boxes"].update(Ghost=[0, 0]), "箱が指す id がありません: Ghost")
        self.assert_rejected("layout.json", lambda l: l["types"]["groups"][0]["members"].append("Export"),
                             "箱の無い id を指しています: Export")

    def test_notice_points_to_missing_id(self):
        self.assert_rejected("notice.json", lambda n: n["notices"][0]["targets"].append("Ghost"), "targets が指す id がありません: Ghost")

    def test_notice_inside_atlas_is_rejected(self):
        notice = {"id": 9, "tab": "types", "targets": ["App"], "fact": "気づき"}
        self.assert_rejected("atlas.json", lambda a: a.update(notices=[notice]), "定義に無い項目 notices があります")
        self.assert_rejected("atlas.json", lambda a: a["types"]["nodes"][0].update(notice="気づき"), "定義に無い項目 notice があります")

    def test_wrong_value_type_is_reported_not_crashed(self):
        self.assert_rejected("atlas.json", lambda a: a["types"]["boundaries"][0].update(via="NoteStore"), "via は文字列の一覧にします")
        self.assert_rejected("atlas.json", lambda a: a["data"]["stores"][0].update(window=None), "window は文字列の一覧にします")
        self.assert_rejected("atlas.json", lambda a: a["types"]["nodes"][0].update(name=5), "name は文字列にします")
        self.assert_rejected("atlas.json", lambda a: a["types"]["nodes"][0].update(id=["x"]), "id は文字列にします")
        self.assert_rejected("atlas.json", lambda a: a["types"].update(refs={}), "refs はオブジェクトの一覧にします")
        self.assert_rejected("atlas.json", lambda a: a["ext"]["touches"][0]["places"][0].update(lines=[0]), "lines は1 以上の整数の一覧にします")
        self.assert_rejected("layout.json", lambda l: l["data"].update(boxes=[]), "boxes はオブジェクトにします")

    def test_unknown_enum(self):
        self.assert_rejected("atlas.json", lambda a: a["data"]["access"][0].update(mode="delete"), "'delete' は使えません")


class PatternTest(unittest.TestCase):
    """GoF のパターンの記録と、成り立ちの最低条件。"""

    STRATEGY = {"id": "S-strategy", "kind": "strategy", "boundary": "S",
                "roles": {"Strategy": ["NoteStore"], "ConcreteStrategy": ["SqliteNotes"]}}

    def setUp(self):
        self.atlas = json.loads((FIXTURE / ".atlas/atlas.json").read_text(encoding="utf-8"))
        self.layout = json.loads((FIXTURE / ".atlas/layout.json").read_text(encoding="utf-8"))

    def errors(self):
        return atlas_lib.validate_structure(self.atlas, self.layout, None)

    def sample(self, kind):
        """役ごとに型を 1 つ作り、最低条件の参照をすべて張ったパターンを足す。"""
        names, _, _, conditions = atlas_lib.PATTERNS[kind]
        types = self.atlas["types"]
        ident = lambda role: f"{kind}.{role}"
        types["nodes"] += [{"id": ident(r), "name": r, "kind": "class", "place": {"file": "x.py", "lines": [1]}} for r in names]
        for test, group_a, group_b in conditions:
            for a in group_a:
                for b in group_b:
                    ref = {"id": f"{ident(a)}>{ident(b)}", "from": ident(a), "to": ident(b),
                           "kind": "implement" if test == "implement" else "use", "places": [{"file": "x.py", "lines": [1]}]}
                    if ref["id"] not in {r["id"] for r in types["refs"]}:
                        types["refs"].append(ref)
        pattern = {"id": kind, "kind": kind, "roles": {r: [ident(r)] for r in names}}
        types.setdefault("patterns", []).append(pattern)
        return pattern

    def test_every_kind_passes_with_its_minimum(self):
        self.assertEqual(len(atlas_lib.PATTERNS), 23)
        for kind in atlas_lib.PATTERNS:
            self.sample(kind)
        self.assertEqual(self.errors(), [])

    def test_every_kind_is_rejected_without_its_minimum(self):
        for kind, (_, _, _, conditions) in atlas_lib.PATTERNS.items():
            with self.subTest(kind=kind):
                self.setUp()
                pattern = self.sample(kind)
                if conditions[0][0] == "one":
                    pattern["roles"]["Singleton"].append("App")
                else:
                    self.atlas["types"]["refs"] = [r for r in self.atlas["types"]["refs"] if not r["from"].startswith(kind + ".")]
                found = self.errors()
                self.assertTrue(any(f"types.patterns {kind}: {kind} の最低条件を満たしません" in e for e in found), found)

    def test_required_role_must_not_be_empty(self):
        for roles in ({"Strategy": ["NoteStore"]}, {"Strategy": ["NoteStore"], "ConcreteStrategy": []}):
            self.atlas["types"]["patterns"] = [dict(self.STRATEGY, roles=roles)]
            self.assertIn("types.patterns S-strategy: strategy の最低条件を満たしません（ConcreteStrategy が Strategy を実装する）", self.errors())

    def test_either_role_is_enough(self):
        pattern = self.sample("observer")
        pattern["roles"] = {"ConcreteSubject": ["observer.Subject"], "Observer": ["observer.ConcreteObserver"]}
        self.atlas["types"]["refs"].append({"id": "o", "from": "observer.ConcreteObserver", "to": "observer.Subject", "kind": "use",
                                            "places": [{"file": "x.py", "lines": [1]}]})
        self.assertEqual(self.errors(), [])

    def test_mediator_must_reach_each_colleague(self):
        pattern = self.sample("mediator")
        pattern["roles"]["Colleague"].append("App")
        self.assertTrue(any("Colleague のそれぞれを参照する" in e for e in self.errors()))

    def test_nested_type_is_checked_by_its_outer_type(self):
        self.atlas["types"]["nodes"].append({"id": "SqliteNotes.Row", "name": "Row", "kind": "class", "in": "SqliteNotes",
                                             "place": {"file": "src/store/notes.py", "lines": [9]}})
        self.atlas["types"]["patterns"] = [dict(self.STRATEGY, roles={"Strategy": ["NoteStore"], "ConcreteStrategy": ["SqliteNotes.Row"]})]
        self.assertEqual([e for e in self.errors() if "最低条件" in e], [])

    def test_unknown_kind_role_type_and_boundary(self):
        for change, message in (({"kind": "repository"}, "'repository' は使えません"),
                                ({"roles": {"Gate": ["NoteStore"]}}, "strategy に役 Gate はありません"),
                                ({"roles": {"Strategy": ["Ghost"]}}, "役 Strategy が指す型がありません: Ghost"),
                                ({"roles": {"Strategy": "NoteStore"}}, "役 Strategy は文字列の一覧にします"),
                                ({"boundary": "Z"}, "boundary が指す境界がありません: Z")):
            self.atlas["types"]["patterns"] = [dict(self.STRATEGY, **change)]
            self.assertTrue(any(message in e for e in self.errors()), message)

    def test_roles_must_agree_with_the_boundary(self):
        self.atlas["types"]["patterns"] = [self.STRATEGY]
        self.assertEqual(self.errors(), [])
        boundary = self.atlas["types"]["boundaries"][0]
        boundary["via"] = []
        self.assertIn("types.patterns S-strategy: NoteStore は境界 S の via にありません", self.errors())
        boundary.update(via=["NoteStore"], inside={"types": []}, same_side={"dirs": ["src/web/"]})
        self.assertIn("types.patterns S-strategy: SqliteNotes は境界 S の inside にも same_side にもありません", self.errors())

    def test_boundary_is_only_a_position_for_unchecked_kinds(self):
        for kind in ("adapter", "proxy", "bridge", "visitor", "mediator", "memento"):
            self.assertNotIn(kind, atlas_lib.BOUNDARY_CHECKED)
        self.sample("proxy")["boundary"] = "S"
        self.assertEqual(self.errors(), [])

    def test_order_lists_every_boundary_once(self):
        self.layout["types"]["order"] = ["S"]
        self.assertEqual(self.errors(), [])
        for order in ([], ["S", "S"], ["S", "Z"]):
            self.layout["types"]["order"] = order
            self.assertIn("layout.json types: order には、すべての境界の id を 1 回ずつ書きます", self.errors())

    def test_check_and_build_both_stop(self):
        for script in (CHECK, BUILD):
            repo = Repo(self)
            repo.edit("atlas.json", lambda a: a["types"].update(patterns=[dict(self.STRATEGY, roles={"Strategy": ["NoteStore"], "ConcreteStrategy": ["App"]})]))
            result = repo.run(script)
            self.assertNotEqual(result.returncode, 0, script)
            self.assertIn("types.patterns S-strategy: strategy の最低条件を満たしません", result.stderr)


class FigureTest(unittest.TestCase):
    """「型と境界」のタブの位置の計算。"""

    def setUp(self):
        self.atlas = json.loads((FIXTURE / ".atlas/atlas.json").read_text(encoding="utf-8"))
        self.layout = json.loads((FIXTURE / ".atlas/layout.json").read_text(encoding="utf-8"))

    def figure(self):
        self.assertEqual(atlas_lib.validate_structure(self.atlas, self.layout, None), [])
        return atlas_lib.figure(self.atlas, self.layout, atlas_lib.derive(self.atlas))

    def test_without_boundary_and_pattern_the_layout_is_used(self):
        self.atlas["types"]["boundaries"] = []
        self.assertIsNone(self.figure())

    def test_boundary_without_pattern_is_a_plain_wall(self):
        figure = self.figure()
        self.assertEqual(set(figure), {"nodes", "walls", "frames"})  # 線は足さない。描くのは記録にある参照だけ
        (wall,) = figure["walls"]
        self.assertEqual((wall["id"], wall["patterns"]), ("S", []))
        self.assertEqual([f for f in figure["frames"] if f["accent"]], [])
        nodes = figure["nodes"]
        self.assertEqual(set(nodes), {"NoteStore", "SqliteNotes", "App"})
        self.assertEqual(nodes["NoteStore"]["y"] + nodes["NoteStore"]["h"] / 2, wall["y"])  # 境界になる型は壁に重ねる
        self.assertLess(nodes["App"]["y"] + nodes["App"]["h"], wall["y"])  # 使う側は壁の上
        self.assertGreater(nodes["SqliteNotes"]["y"], wall["y"])  # 隠す側は壁の下。App からの赤い線は壁を突き抜ける
        self.assertEqual((nodes["SqliteNotes"]["shape"], nodes["SqliteNotes"]["fold"]), ("tag", True))

    def test_red_ends_and_role_types_are_shown_without_boxes(self):
        self.layout["types"].update(boxes={}, groups=[])
        self.assertEqual(set(self.figure()["nodes"]), {"NoteStore", "SqliteNotes", "App"})
        self.atlas["types"]["patterns"] = [{"id": "one", "kind": "singleton", "roles": {"Singleton": ["Export"]}}]
        self.assertEqual(self.figure()["nodes"]["Export"]["roles"], ["Singleton"])

    def test_pattern_alone_switches_to_computed_positions(self):
        self.atlas["types"].update(boundaries=[], patterns=[{"id": "one", "kind": "singleton", "roles": {"Singleton": ["Export"]}}])
        figure = self.figure()
        self.assertEqual([f["label"] for f in figure["frames"]], ["Singleton", "共通"])
        self.assertEqual((figure["nodes"]["Export"]["double"], figure["nodes"]["App"]["double"]), (True, False))  # Singleton は二重の枠
        derived = atlas_lib.derive(self.atlas)["types"]
        self.assertEqual((derived["roles"], derived["kinds"]), ({"Export": ["Singleton"]}, {"one": "Singleton"}))
        self.assertEqual(atlas_lib.kind_label("chain-of-responsibility"), "Chain of Responsibility")

    def test_via_of_a_later_boundary_stays_on_its_own_wall(self):
        # 後の境界の、境界になっている型が、先の境界の「同じ側」のディレクトリにある
        self.atlas["types"]["boundaries"].insert(0, {
            "id": "W", "name": "W：画面", "shape": "窓口のクラス App", "via": ["App"], "inside": {"types": ["Export"]},
            "same_side": {"dirs": ["src/"]}, "allowed": [], "hides": "書き出し", "shows": "App"})
        figure = self.figure()
        walls = {w["id"]: w["y"] for w in figure["walls"]}
        nodes = figure["nodes"]
        self.assertLess(walls["W"], walls["S"])
        self.assertEqual(nodes["NoteStore"]["y"] + nodes["NoteStore"]["h"] / 2, walls["S"])
        self.assertEqual(nodes["App"]["y"] + nodes["App"]["h"] / 2, walls["W"])
        self.assertGreater(nodes["SqliteNotes"]["y"], walls["S"])  # 隠す側は、ほかの境界の同じ側より先に当てはめる

    def test_type_in_two_roles_is_placed_by_the_first(self):
        self.atlas["types"]["patterns"] = [dict(PatternTest.STRATEGY, roles={"Strategy": ["NoteStore"], "ConcreteStrategy": ["SqliteNotes"],
                                                                             "Context": ["SqliteNotes"]})]
        figure = self.figure()
        self.assertGreater(figure["nodes"]["SqliteNotes"]["y"], figure["walls"][0]["y"])

    def test_strategy_is_a_rail_with_implementations_below(self):
        self.atlas["types"]["patterns"] = [PatternTest.STRATEGY]
        figure = self.figure()
        nodes, (wall,) = figure["nodes"], figure["walls"]
        self.assertEqual(wall["patterns"], ["Strategy"])
        self.assertEqual((nodes["NoteStore"]["shape"], nodes["NoteStore"]["roles"]), ("rail", ["Strategy"]))
        self.assertEqual((nodes["SqliteNotes"]["shape"], nodes["SqliteNotes"]["roles"]), ("box", ["ConcreteStrategy"]))
        self.assertEqual((nodes["SqliteNotes"]["fold"], nodes["NoteStore"]["fold"]), (True, False))  # 実装どうしの線は畳む
        self.assertGreater(nodes["SqliteNotes"]["y"], wall["y"])
        self.assertGreaterEqual(nodes["NoteStore"]["w"], nodes["SqliteNotes"]["w"])

    def test_facade_is_framed_on_the_wall(self):
        self.atlas["types"]["refs"].append({"id": "NoteStore>SqliteNotes", "from": "NoteStore", "to": "SqliteNotes", "kind": "use",
                                            "places": [{"file": "src/store/notes.py", "lines": [9]}]})
        self.atlas["types"]["patterns"] = [{"id": "f", "kind": "facade", "boundary": "S",
                                            "roles": {"Facade": ["NoteStore"], "Subsystem": ["SqliteNotes"]}}]
        figure = self.figure()
        (frame,) = [f for f in figure["frames"] if f["accent"]]
        store = figure["nodes"]["NoteStore"]
        self.assertEqual(frame["label"], "Facade")
        self.assertTrue(frame["x"] < store["x"] and store["x"] + store["w"] < frame["x"] + frame["w"])
        self.assertEqual(figure["nodes"]["SqliteNotes"]["shape"], "tag")

    def test_first_pattern_on_a_boundary_decides_the_position(self):
        self.atlas["types"]["refs"].append({"id": "NoteStore>SqliteNotes", "from": "NoteStore", "to": "SqliteNotes", "kind": "use",
                                            "places": [{"file": "src/store/notes.py", "lines": [9]}]})
        facade = {"id": "f", "kind": "facade", "boundary": "S", "roles": {"Facade": ["NoteStore"], "Subsystem": ["SqliteNotes"]}}
        self.atlas["types"]["patterns"] = [PatternTest.STRATEGY, facade]
        nodes = self.figure()["nodes"]
        self.assertEqual((nodes["NoteStore"]["shape"], nodes["SqliteNotes"]["shape"]), ("rail", "box"))
        self.assertEqual(nodes["NoteStore"]["roles"], ["Strategy", "Facade"])  # 後のパターンは、役の名前だけを足す

    def test_unrelated_type_goes_to_common(self):
        self.layout["types"]["boxes"]["Export"] = [0, 0]
        figure = self.figure()
        self.assertTrue(figure["nodes"]["Export"]["common"])
        self.assertIn("共通", [f["label"] for f in figure["frames"]])

    def test_pattern_without_boundary_is_placed_below_the_walls(self):
        self.atlas["types"]["refs"].append({"id": "Export>App", "from": "Export", "to": "App", "kind": "use",
                                            "places": [{"file": "src/web/app.py", "lines": [16]}]})
        self.atlas["types"]["patterns"] = [{"id": "o", "kind": "observer", "roles": {"Subject": ["Export"], "Observer": ["App"]}}]
        figure = self.figure()
        self.assertGreater(figure["nodes"]["Export"]["y"], figure["walls"][0]["y"])
        (frame,) = [f for f in figure["frames"] if f["label"] == "Observer"]
        subject = figure["nodes"]["Export"]  # 中心の型は、囲みの真ん中に置く
        self.assertEqual(subject["x"] + subject["w"] / 2, frame["x"] + frame["w"] / 2)
        self.assertLess(figure["nodes"]["App"]["y"], figure["walls"][0]["y"])  # 先に置かれた型は動かさない

    def test_pattern_whose_types_are_all_placed_gets_no_empty_frame(self):
        self.atlas["types"]["patterns"] = [{"id": "o", "kind": "observer", "roles": {"Subject": ["NoteStore"], "Observer": ["App"]}}]
        figure = self.figure()
        self.assertEqual(figure["frames"], [])
        self.assertEqual(figure["nodes"]["NoteStore"]["roles"], ["Subject"])

    def test_same_record_gives_same_positions_in_the_page(self):
        repo = Repo(self)
        repo.edit("atlas.json", lambda a: a["types"].update(patterns=[PatternTest.STRATEGY]))
        self.assertEqual(repo.run(BUILD).returncode, 0)
        first = repo.payload()["figure"]
        self.assertEqual(repo.run(BUILD).returncode, 0)
        self.assertEqual(first, repo.payload()["figure"])
        self.assertEqual(first, atlas_lib.figure(repo.read("atlas.json"), repo.read("layout.json"), atlas_lib.derive(repo.read("atlas.json"))))


    def test_via_type_stays_on_its_wall_when_a_pattern_puts_its_role_elsewhere(self):
        # Adapter の Target は上に置く役だが、境界になっている型は壁から動かさない
        self.atlas["types"]["patterns"] = [{"id": "a", "kind": "adapter", "boundary": "S",
                                            "roles": {"Target": ["NoteStore"], "Adapter": ["App"], "Adaptee": ["SqliteNotes"]}}]
        figure = self.figure()
        nodes, (wall,) = figure["nodes"], figure["walls"]
        for ident in ("NoteStore", "App"):
            self.assertEqual(nodes[ident]["y"] + nodes[ident]["h"] / 2, wall["y"], ident)
        self.assertEqual([f["label"] for f in figure["frames"] if f["accent"]], ["Adapter"])
        self.assertEqual(nodes["SqliteNotes"]["shape"], "tag")

    def test_chain_on_a_boundary_follows_the_role_order(self):
        self.atlas["types"]["patterns"] = [{"id": "m", "kind": "memento", "boundary": "S",
                                            "roles": {"Memento": ["NoteStore"], "Originator": ["App"], "Caretaker": ["SqliteNotes"]}}]
        figure = self.figure()
        nodes, (wall,) = figure["nodes"], figure["walls"]
        chain = [nodes[i] for i in ("App", "NoteStore", "SqliteNotes")]  # Originator、Memento、Caretaker の順
        self.assertEqual({n["y"] + n["h"] / 2 for n in chain}, {wall["y"]})
        self.assertEqual(sorted(chain, key=lambda n: n["x"]), chain)


class SampleFigureTest(unittest.TestCase):
    """23 種の見本の記録（`fixtures/atlas-patterns`）で、23 種それぞれが型紙の形に置かれること。"""

    @classmethod
    def setUpClass(cls):
        cls.atlas = json.loads((SAMPLES / ".atlas/atlas.json").read_text(encoding="utf-8"))
        cls.layout = json.loads((SAMPLES / ".atlas/layout.json").read_text(encoding="utf-8"))
        cls.figure = atlas_lib.figure(cls.atlas, cls.layout, atlas_lib.derive(cls.atlas))
        cls.patterns = {p["kind"]: p for p in cls.atlas["types"]["patterns"]}

    def node(self, kind, role, n=0):
        return self.figure["nodes"][self.patterns[kind]["roles"][role][n]]

    def middle(self, node):
        return node["x"] + node["w"] / 2, node["y"] + node["h"] / 2

    def test_sample_has_every_kind_once_and_passes(self):
        self.assertEqual(sorted(self.patterns), sorted(atlas_lib.PATTERNS))
        self.assertEqual(atlas_lib.validate_structure(self.atlas, self.layout, None), [])
        self.assertEqual(self.atlas["types"]["boundaries"], [])
        names = {n["id"]: n["name"] for n in self.atlas["types"]["nodes"]}
        for kind, pattern in self.patterns.items():  # 型の名前は役の名前と違う（図で役のラベルが見分けられる）
            for role, idents in pattern["roles"].items():
                self.assertTrue(all(names[i] != role for i in idents), (kind, role))

    def test_each_kind_has_its_own_frame_holding_all_its_types(self):
        frames = self.figure["frames"]
        self.assertEqual([f["label"] for f in frames], [atlas_lib.kind_label(p["kind"]) for p in self.atlas["types"]["patterns"]])
        self.assertEqual(self.figure["walls"], [])
        for frame, pattern in zip(frames, self.atlas["types"]["patterns"]):
            for ident in {i for idents in pattern["roles"].values() for i in idents}:
                n = self.figure["nodes"][ident]
                self.assertFalse(n["common"], ident)
                self.assertTrue(frame["x"] <= n["x"] and n["x"] + n["w"] <= frame["x"] + frame["w"]
                                and frame["y"] <= n["y"] and n["y"] + n["h"] <= frame["y"] + frame["h"], ident)
        for a, b in ((a, b) for i, a in enumerate(frames) for b in frames[i + 1:]):  # 囲みどうしは重ならない
            self.assertTrue(a["x"] + a["w"] <= b["x"] or b["x"] + b["w"] <= a["x"]
                            or a["y"] + a["h"] <= b["y"] or b["y"] + b["h"] <= a["y"], (a["label"], b["label"]))

    def test_rail_kinds_put_implementations_below_the_rail(self):
        for kind, (_, template, slots, _) in atlas_lib.PATTERNS.items():
            if template != "rail":
                continue
            with self.subTest(kind=kind):
                for front, back in (("front", "back"), ("front2", "back2")):
                    if front not in slots:
                        continue
                    rail = self.node(kind, slots[front][0])
                    self.assertEqual(rail["shape"], "rail")
                    for role in slots[back]:
                        for n, _ in enumerate(self.patterns[kind]["roles"][role]):
                            impl = self.node(kind, role, n)
                            self.assertEqual((impl["shape"], impl["w"], impl["fold"]), ("box", atlas_lib.BOX_W, True))
                            self.assertGreater(impl["y"], rail["y"])
                            self.assertTrue(rail["x"] <= impl["x"] and impl["x"] + impl["w"] <= rail["x"] + rail["w"])
                for role in slots.get("above", ()):
                    self.assertLess(self.node(kind, role)["y"], rail["y"])

    def test_bridge_and_visitor_have_two_rails_side_by_side(self):
        for kind, left, right in (("bridge", "Abstraction", "Implementor"), ("visitor", "Visitor", "Element")):
            a, b = self.node(kind, left), self.node(kind, right)
            self.assertEqual((a["shape"], b["shape"], a["y"]), ("rail", "rail", b["y"]))
            self.assertLess(a["x"] + a["w"], b["x"])

    def test_factory_method_puts_the_product_beside_the_rail(self):
        rail, product = self.node("factory-method", "Creator"), self.node("factory-method", "Product")
        self.assertEqual(rail["y"], product["y"])
        self.assertGreater(product["x"], rail["x"] + rail["w"])

    def test_front_back_kinds_put_the_front_above_the_back(self):
        for kind, front, back, above in (("facade", "Facade", "Subsystem", None), ("adapter", "Adapter", "Adaptee", "Target"),
                                         ("proxy", "Proxy", "RealSubject", "Subject")):
            f, b = self.node(kind, front), self.node(kind, back)
            self.assertEqual((f["shape"], b["shape"]), ("box", "tag"))
            self.assertLess(f["y"], b["y"])
            if above:
                self.assertLess(self.node(kind, above)["y"], f["y"])

    def test_hub_kinds_put_the_center_in_the_middle(self):
        frames = {f["label"]: f for f in self.figure["frames"]}
        for kind, center, around in (("mediator", "ConcreteMediator", "Colleague"), ("observer", "Subject", "Observer"),
                                     ("flyweight", "FlyweightFactory", "Flyweight"), ("singleton", "Singleton", None)):
            frame, c = frames[atlas_lib.kind_label(kind)], self.node(kind, center)
            self.assertEqual(self.middle(c)[0], frame["x"] + frame["w"] / 2, kind)
            if around:
                self.assertNotEqual(self.middle(self.node(kind, around)), self.middle(c))
        self.assertTrue(self.node("singleton", "Singleton")["double"])

    def test_chain_kinds_line_up_in_the_role_order(self):
        for kind, order in (("decorator", ("ConcreteDecorator", "Decorator", "Component", "ConcreteComponent")),
                            ("memento", ("Originator", "Memento", "Caretaker"))):
            chain = [self.node(kind, role) for role in order]
            self.assertEqual(len({n["y"] for n in chain}), 1, kind)
            self.assertEqual(sorted(chain, key=lambda n: n["x"]), chain, kind)
        handlers = self.patterns["chain-of-responsibility"]["roles"]["ConcreteHandler"]
        chain = [self.figure["nodes"][i] for i in handlers]  # ConcreteHandler は書いた順。Handler は上
        self.assertEqual(sorted(chain, key=lambda n: n["x"]), chain)
        self.assertLess(self.node("chain-of-responsibility", "Handler")["y"], chain[0]["y"])

    def test_sample_builds_with_role_labels(self):
        repo = Repo(self, SAMPLES)
        result = repo.run(BUILD)
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = repo.payload()
        self.assertEqual(payload["figure"], self.figure)
        self.assertEqual(payload["derived"]["types"]["roles"]["observer.PriceFeed"], ["ConcreteSubject"])


class DeriveTest(unittest.TestCase):
    def setUp(self):
        self.lib = atlas_lib
        self.atlas = json.loads((FIXTURE / ".atlas/atlas.json").read_text(encoding="utf-8"))

    def test_fixture(self):
        derived = self.lib.derive(self.atlas)
        self.assertEqual([b["ref"] for b in derived["types"]["bypass"]], ["App>SqliteNotes"])
        self.assertEqual([o["access"] for o in derived["data"]["outside"]], ["a3"])
        self.assertEqual(derived["ext"]["scattered"], [{"thing": "env-home", "types": ["App", "Export"]}])
        self.assertEqual(derived["types"]["by_from"], {"App": 1})
        self.assertEqual(derived["types"]["by_boundary"], {"S": 1})
        self.assertEqual(derived["data"]["by_store"], {"notes": 1})
        self.assertEqual(derived["ext"]["touchers"], {"env-home": ["App", "Export"]})

    def test_allowed_type_and_same_side_are_not_bypass(self):
        self.atlas["types"]["boundaries"][0]["allowed"] = ["App"]
        self.assertEqual(self.lib.derive(self.atlas)["types"]["count"], 0)
        self.atlas["types"]["boundaries"][0].update(allowed=[], same_side={"dirs": ["src/"]})
        self.assertEqual(self.lib.derive(self.atlas)["types"]["count"], 0)

    def test_count_is_number_of_lines(self):
        self.atlas["types"]["refs"][2]["places"] = [{"file": "src/web/app.py", "lines": [4, 13]}]
        self.assertEqual(self.lib.derive(self.atlas)["types"]["count"], 2)


class BuildTest(unittest.TestCase):
    def test_same_input_gives_same_output(self):
        repo = Repo(self)
        self.assertEqual(repo.run(BUILD).returncode, 0)
        first = (repo.atlas_dir / "index.html").read_bytes()
        self.assertEqual(repo.run(BUILD).returncode, 0)
        self.assertEqual(first, (repo.atlas_dir / "index.html").read_bytes())

    def test_page_reads_nothing_outside_itself(self):
        repo = Repo(self)
        repo.run(BUILD)
        html = (repo.atlas_dir / "index.html").read_text(encoding="utf-8")
        for pattern in (r"<script[^>]*\ssrc=", r"<link\b", r"<img\b", r"<iframe\b", r"\bfetch\(", r"XMLHttpRequest",
                        r"\bimport\s*\(", r"https?://(?!www\.w3\.org/2000/svg)"):
            self.assertIsNone(re.search(pattern, html), pattern)

    def test_page_counts_match_record(self):
        repo = Repo(self)
        repo.run(BUILD)
        payload = repo.payload()
        self.assertEqual(payload["atlas"], repo.read("atlas.json"))
        self.assertEqual(payload["layout"], repo.read("layout.json"))
        self.assertEqual(payload["notice"], repo.read("notice.json"))
        self.assertEqual((payload["derived"]["types"]["count"], payload["derived"]["data"]["count"],
                          payload["derived"]["ext"]["count"]), (1, 1, 1))

    def test_without_notice(self):
        repo = Repo(self)
        (repo.atlas_dir / "notice.json").unlink()
        result = repo.run(BUILD)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("notice.json 無し", result.stdout)
        self.assertIsNone(repo.payload()["notice"])
        self.assertEqual(repo.run(CHECK).returncode, 0)

    def test_text_cannot_close_script(self):
        repo = Repo(self)
        repo.edit("notice.json", lambda n: n["notices"][0].update(fact="</script><b>&"))
        repo.run(BUILD)
        html = (repo.atlas_dir / "index.html").read_text(encoding="utf-8")
        self.assertEqual(html.count("</script>"), 2)
        self.assertEqual(repo.payload()["notice"]["notices"][0]["fact"], "</script><b>&")

    def test_invalid_record_is_not_built(self):
        repo = Repo(self)
        repo.edit("layout.json", lambda l: l["data"]["boxes"].update(ghost=[0, 0]))
        self.assertNotEqual(repo.run(BUILD).returncode, 0)
        self.assertFalse((repo.atlas_dir / "index.html").exists())


class SkillTextTest(unittest.TestCase):
    def test_skill_does_not_depend_on_other_skills(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("anneal", text.lower())

    def test_references_cover_required_topics(self):
        refs = SKILL / "references"
        required = {
            "schema.md": ["atlas.json", "layout.json", "notice.json"],
            "criteria.md": ["境界", "窓口", "図に出す", "タブを足す"],
            "extraction.md": ["宣言", "参照", "突き合わせ"],
            "layout.md": ["画像", "3 回"],
        }
        for name, words in required.items():
            text = (refs / name).read_text(encoding="utf-8")
            for word in words:
                self.assertIn(word, text, f"{name}: {word}")

    def test_pattern_reference_lists_every_kind_and_role(self):
        text = (SKILL / "references/patterns.md").read_text(encoding="utf-8")
        for kind, (names, _, _, conditions) in atlas_lib.PATTERNS.items():
            (row,) = [line for line in text.splitlines() if line.startswith(f"| `{kind}` |")]
            self.assertIn(f"| {', '.join(names)} |", row)
            for test, group_a, group_b in conditions:
                self.assertIn(atlas_lib.CONDITION_TEXT[test].format(a=" か ".join(group_a), b=" か ".join(group_b)), row)

    def test_schema_reference_lists_every_field(self):
        text = (SKILL / "references/schema.md").read_text(encoding="utf-8")
        for required, optional in atlas_lib.SCHEMA.values():
            for key in required | optional:
                self.assertIn(f"`{key}`", text, key)


if __name__ == "__main__":
    unittest.main()
