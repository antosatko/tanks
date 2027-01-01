from __future__ import annotations

import json
import shutil
import struct
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from . import core
from . import server


class TankFileTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.old = (core.ROOT, core.TANK_DIR, core.MAP_DIR, core.RECORD_DIR, core.WEBSITE_DIR)
        source = self.old[1]
        core.ROOT = self.root
        core.TANK_DIR = self.root / "assets" / "tanks"
        core.MAP_DIR = self.root / "assets" / "maps"
        core.RECORD_DIR = self.root / "records"
        core.WEBSITE_DIR = self.root / "website"
        core.TANK_DIR.mkdir(parents=True)
        self.id = "t1-ah-iv-r1"
        (core.TANK_DIR / "index.json").write_text(json.dumps([self.id]), encoding="utf-8")
        for suffix in (".json", ".stats.json", ".glb"):
            shutil.copy2(source / f"{self.id}{suffix}", core.TANK_DIR / f"{self.id}{suffix}")

    def tearDown(self):
        core.ROOT, core.TANK_DIR, core.MAP_DIR, core.RECORD_DIR, core.WEBSITE_DIR = self.old
        self.temporary.cleanup()

    def test_roster_and_structural_validation(self):
        self.assertEqual(len(core.roster()), 1)
        tank = core.get_tank(self.id)
        core.validate_tank(self.id, tank["shape"], tank["stats"])
        self.assertEqual(tank["armor"][0]["node"], "hull")

    def test_spread_at_top_speed_is_a_stat(self):
        core.save_changes({self.id: {"moving_spread": 5.5}})
        self.assertEqual(core.get_tank(self.id)["stats"]["moving_spread"], 5.5)
        for bad in (0.9, 6.1, "4"):
            with self.assertRaises(core.WorkbenchError):
                core.save_changes({self.id: {"moving_spread": bad}})

    def test_tree_keeps_every_tank_once(self):
        good = {"lines": [{"nation": " Poland ", "tanks": [self.id]}], "links": [[self.id, self.id], [self.id, "gone"]]}
        self.assertEqual(core.save_tree(good), {"lines": [{"nation": "Poland", "tanks": [self.id]}], "links": []})
        self.assertEqual(core.save_tree({"lines": [{"tanks": []}], "links": []})["lines"][0]["nation"], "Other nations")
        core.undo_save()
        for bad in ({}, {"lines": [{"nation": "a"}], "links": []}, {"lines": [{"tanks": ["gone"]}], "links": []}, {"lines": [{"nation": 3, "tanks": []}], "links": []},
                    {"lines": [{"tanks": [self.id, self.id]}], "links": []}, {"lines": [], "links": [["a"]]}):
            with self.assertRaises(core.WorkbenchError):
                core.save_tree(bad)
        core.undo_save()
        self.assertEqual(core.tree(), {"lines": [], "links": []})

    def test_the_log_keeps_what_was_refused(self):
        self.assertEqual(core.logged(), [])
        web = server.WorkbenchServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{web.server_address[1]}"

        def post(path, body):
            try:
                with urlopen(Request(url + path, json.dumps(body).encode())) as answer:
                    return answer.status
            except HTTPError as exc:
                exc.close()
                return exc.code
        good, bad = {"lines": [{"nation": "Poland", "tanks": [self.id]}], "links": []}, {"lines": [{"nation": "Poland", "tanks": ["gone"]}], "links": []}
        try:
            self.assertEqual(post("/api/log", {"about": "tree", "words": ["moved"], "data": good}), 200)
            self.assertEqual(post("/api/tree", {"tree": bad}), 400)
            web.jobs.none_writing = lambda: (_ for _ in ()).throw(core.WorkbenchError("Busy", 409))
            self.assertEqual(post("/api/tree", {"tree": good}), 409)
            del web.jobs.none_writing
            self.assertEqual(post("/api/tree", {"tree": good}), 200)
        finally:
            web.shutdown()
            web.server_close()
        saved, busy, refused, open_ = core.logged()
        self.assertEqual((saved["what"], saved["data"]), ("saved", good))
        self.assertEqual((busy["what"], busy["data"]), ("refused: Busy", good))
        self.assertEqual((refused["what"], refused["data"]), ("refused: There is no tank gone", bad))
        self.assertEqual((open_["what"], open_["words"]), ("not saved yet", ["moved"]))
        with core.log_file().open("a") as file:
            file.write('{"half a li')
        self.assertEqual(len(core.logged()), 4)
        core.undo_save()

    def test_special_is_a_list_beside_the_tanks(self):
        (self.root / "tools").mkdir()
        core.UNDO.clear()
        files = [core.TANK_DIR / f"{self.id}{end}" for end in (".json", ".stats.json")]
        before = [f.read_bytes() for f in files]
        out = core.save_changes({self.id: {"special": True}})
        self.assertTrue(out["tanks"][0]["special"])
        self.assertEqual(core.specials(), [self.id])
        self.assertEqual([f.read_bytes() for f in files], before)
        core.undo_save()
        self.assertFalse(core.brief(self.id)["special"])
        with self.assertRaises(core.WorkbenchError):
            core.save_changes({self.id: {"special": 1}})

    def test_changes_are_typed_remembered_and_undone(self):
        (self.root / "tools").mkdir()
        core.UNDO.clear()
        read = lambda: core.read_json(core.TANK_DIR / f"{self.id}.stats.json")  # noqa: E731
        first = read()
        core.save_changes({self.id: {"hp": 200.0, "guns.0.ammo": 1200, "class": "td", "armor.0.3": 44.5}})
        self.assertEqual((read()["hp"], type(read()["hp"]), read()["class"]), (200, int, "td"))
        tank = core.get_tank(self.id)
        self.assertEqual(tank["shape"]["armor"][0]["tris"][3][3], 44.5)
        mine = core.edits.load(core.edits_file())[self.id]
        self.assertEqual(mine["hp"], [first["hp"], 200])
        self.assertEqual([p[1] for p in mine["armor/hull"].values()], [44.5])
        # The rules writing the tank anew keep the change and learn the new usual value.
        fresh = {**json.loads(json.dumps(first)), "hp": 170}
        core.edits.apply_stats({self.id: mine}, fresh)
        self.assertEqual((fresh["hp"], mine["hp"]), (200, [170, 200]))
        core.save_changes({self.id: {"hp": first["hp"]}})
        self.assertNotIn("hp", core.edits.load(core.edits_file())[self.id])
        core.undo_save()
        core.undo_save()
        self.assertEqual(read(), first)
        self.assertFalse(core.edits_file().exists())

    def test_plates_change_between_base_and_spaced(self):
        (self.root / "tools").mkdir()
        core.UNDO.clear()
        shape = lambda: core.get_tank(self.id)["shape"]  # noqa: E731
        count = lambda s: {(g["node"], g["layer"]): len(g["tris"]) for g in s["armor"]}  # noqa: E731
        first = shape()
        core.save_changes({self.id: {"layer.0.3": "spaced", "layer.0.4": "spaced", "armor.0.3": 44.5}})
        now, was = shape(), count(first)
        self.assertEqual(count(now), {**was, ("hull", "main"): was["hull", "main"] - 2, ("hull", "spaced"): was["hull", "spaced"] + 2})
        mine = core.edits.load(core.edits_file())
        fresh = json.loads(json.dumps(first))
        core.edits.apply_shape(mine, fresh)
        self.assertEqual(fresh["armor"], now["armor"])
        # Back again, both in the files and in what is remembered.
        at = [(g, i) for g, group in enumerate(now["armor"]) for i, t in enumerate(group["tris"]) if core.edits.plate_key(group, t) in mine[self.id]["layer/hull"]]
        core.save_changes({self.id: {f"layer.{g}.{i}": "main" for g, i in at}})
        self.assertEqual(count(shape()), was)
        self.assertNotIn("layer/hull", core.edits.load(core.edits_file())[self.id])
        with self.assertRaises(core.WorkbenchError):
            core.save_changes({self.id: {"layer.0.3": "thick"}})
        with self.assertRaises(core.WorkbenchError):
            core.save_changes({self.id: {f"layer.0.{i}": "spaced" for i in range(was["hull", "main"])}})
        # A file written by the exporter meanwhile has other numbers.
        path = core.TANK_DIR / f"{self.id}.json"
        path.write_text(core.edits.shape_text(first), encoding="utf-8")
        with self.assertRaises(core.WorkbenchError):
            core.save_changes({self.id: {"armor.0.3": 12}})

    def test_shells_come_and_go(self):
        (self.root / "tools").mkdir()
        core.UNDO.clear()
        path = core.TANK_DIR / f"{self.id}.stats.json"
        first = core.read_json(path)["guns"][0]["shells"]
        book = lambda: core.edits.load(core.edits_file())[self.id]  # noqa: E731
        core.save_changes({self.id: {"guns.0.shells.0.damage": 9}})
        now = core.read_json(path)["guns"][0]["shells"]
        core.save_changes({self.id: {"guns.0.shells": [*now, {**now[0], "kind": "he", "radius": 0.5}]}})
        self.assertEqual(list(book()), ["guns.0.shells"])
        self.assertEqual(book()["guns.0.shells"][0], first)
        core.save_changes({self.id: {"guns.0.shells.1.damage": 12}})
        self.assertEqual(book()["guns.0.shells"][1][1]["damage"], 12)
        self.assertEqual(core.read_json(path)["guns"][0]["shells"][1]["damage"], 12)
        fresh = core.read_json(path)
        fresh["guns"][0]["shells"] = first
        core.edits.apply_stats({self.id: book()}, fresh)
        self.assertEqual(len(fresh["guns"][0]["shells"]), 2)
        for wrong in ([], [now[0]] * 4, [{"kind": "ap"}], [{**now[0], "damage": 0}]):
            with self.assertRaises(core.WorkbenchError):
                core.save_changes({self.id: {"guns.0.shells": wrong}})
        core.save_changes({self.id: {"guns.0.shells": first}})
        self.assertEqual(book() if core.edits.load(core.edits_file()) else {}, {})

    def test_a_gun_changes_its_type_and_back(self):
        (self.root / "tools").mkdir()
        core.UNDO.clear()
        shape = lambda: core.read_json(core.TANK_DIR / f"{self.id}.json")  # noqa: E731
        stats = lambda: core.read_json(core.TANK_DIR / f"{self.id}.stats.json")  # noqa: E731
        first = shape()["guns"], stats()
        core.save_changes({self.id: {"guns.0.shells.0.damage": 9, "guns.0.reload": 7}})
        for kind in ("cannon", "flame", "rocket", "lmg"):
            core.save_changes({self.id: core.other_gun(self.id, [0], kind)})
            self.assertEqual(shape()["guns"][0]["kind"], kind)
        self.assertEqual(shape()["guns"][0]["caliber"], 7.92)
        book = core.edits.load(core.edits_file())[self.id]
        self.assertEqual(book["mounts.0.kind"], ["hmg", "lmg", first[1]["guns"][0]])
        fresh = {**shape(), "guns": json.loads(json.dumps(first[0]))}
        core.edits.apply_shape({self.id: book}, fresh)
        self.assertEqual(fresh["guns"], shape()["guns"])
        core.save_changes({self.id: core.other_gun(self.id, [0], "hmg")})
        self.assertEqual((shape()["guns"], stats()), first)
        self.assertEqual(core.edits.load(core.edits_file()), {})
        with self.assertRaises(core.WorkbenchError):
            core.other_gun(self.id, [5], "cannon")

    def test_a_tank_changes_its_tier_and_is_balanced_there(self):
        (self.root / "tools").mkdir()
        core.UNDO.clear()
        read = lambda: core.get_tank(self.id)  # noqa: E731
        first = read()
        changes = {"tier": 2, "hp": 333}
        new = core.auto_balance(self.id, changes, ["hp"], [])
        self.assertNotIn("hp", new["changes"])
        self.assertLess(abs(new["worth"] - new["goal"]), 3)
        core.save_changes({self.id: {**changes, **new["changes"]}})
        self.assertEqual((read()["shape"]["tier"], read()["stats"]["tier"], read()["stats"]["hp"]), (2, 2, 333))
        # Balanced again with nothing kept, only the tier is a change.
        again = core.auto_balance(self.id, {}, [], [])["changes"]
        core.save_changes({self.id: again})
        self.assertEqual(core.edits.load(core.edits_file())[self.id], {"tier": [1, 2]})
        fresh = json.loads(json.dumps(first["shape"]))
        core.edits.apply_shape(core.edits.load(core.edits_file()), fresh)
        self.assertEqual(fresh["tier"], 2)
        core.undo_save()
        core.undo_save()
        self.assertEqual(read(), first)
        with self.assertRaises(core.WorkbenchError):
            core.save_changes({self.id: {"tier": 11}})

    def test_ignored_stats_stay_and_cost_nothing(self):
        usual = core.auto_balance(self.id, {}, [], [])
        strong = core.auto_balance(self.id, {"hp": 900}, [], ["hp"])
        kept = core.auto_balance(self.id, {"hp": 900}, ["hp"], [])
        usual["changes"].pop("hp", None)  # It is ignored, so it stays.
        self.assertEqual(usual["changes"], strong["changes"])
        self.assertNotEqual(usual["changes"], kept["changes"])

    def test_records_go_to_the_archive(self):
        core.RECORD_DIR.mkdir()
        with self.assertRaises(core.WorkbenchError):
            core.archive_records()
        (core.RECORD_DIR / "arena.jsonl").write_text("{}\n{}\n", encoding="utf-8")
        done = core.archive_records()
        self.assertEqual(done["battles"], 2)
        self.assertFalse((core.RECORD_DIR / "arena.jsonl").exists())
        self.assertTrue((core.RECORD_DIR / "archive" / done["folder"] / "arena.jsonl").exists())

    def test_what_the_game_cannot_read_is_refused(self):
        path = core.TANK_DIR / f"{self.id}.stats.json"
        before = path.read_bytes()
        for wrong in ({"guns.0.ammo": 10.5}, {"hp": "many"}, {"hp": 0}, {"class": "Light"}, {"guns.0.shells.0.kind": "laser"}, {"tier": 3.5}, {"guns.9.reload": 2}, {"armor.0.99999": 5}):
            with self.assertRaises(core.WorkbenchError, msg=str(wrong)):
                core.save_changes({self.id: wrong})
        self.assertEqual(path.read_bytes(), before)

    def test_uniform_scale_updates_shape_and_glb_but_not_stats(self):
        tank = core.get_tank(self.id)
        factor = 1.25
        stats_path = core.TANK_DIR / f"{self.id}.stats.json"
        glb_path = core.TANK_DIR / f"{self.id}.glb"
        stats_before = stats_path.read_bytes()
        glb_before = glb_path.read_bytes()
        original_json_length = struct.unpack_from("<I", glb_before, 12)[0]
        original_document = json.loads(glb_before[20:20 + original_json_length])
        original_position = original_document["meshes"][0]["primitives"][0]["attributes"]["POSITION"]
        original_min = original_document["accessors"][original_position]["min"][0]
        core.scale_tank(self.id, factor)
        saved = core.get_tank(self.id)
        self.assertAlmostEqual(saved["shape"]["bounds"]["min"][0], tank["shape"]["bounds"]["min"][0] * factor)
        self.assertAlmostEqual(saved["shape"]["guns"][0]["caliber"], tank["shape"]["guns"][0]["caliber"] * factor)
        self.assertEqual(stats_path.read_bytes(), stats_before)
        self.assertNotEqual(glb_path.read_bytes(), glb_before)
        raw = glb_path.read_bytes()
        json_length = struct.unpack_from("<I", raw, 12)[0]
        document = json.loads(raw[20:20 + json_length])
        position = document["meshes"][0]["primitives"][0]["attributes"]["POSITION"]
        accessor = document["accessors"][position]
        self.assertAlmostEqual(accessor["min"][0], original_min * factor, places=4)
        for wrong in (0, -1, float("inf"), True, "1.2"):
            with self.assertRaises(core.WorkbenchError):
                core.scale_tank(self.id, wrong)
        core.undo_save()
        self.assertEqual(glb_path.read_bytes(), glb_before)

    def test_map_geometry_is_read_only(self):
        map_dir = core.MAP_DIR
        map_dir.mkdir(parents=True, exist_ok=True)
        (map_dir / "index.json").write_text(json.dumps(["vylov"]), encoding="utf-8")
        shutil.copy2(self.old[2] / "vylov.json", map_dir / "vylov.json")
        map_data = core.get_map("vylov")["map"]
        path = map_dir / "vylov.json"
        before = path.read_bytes()
        map_data["objects"][0]["yaw"] += 10
        with self.assertRaises(core.WorkbenchError):
            core.save_map("vylov", map_data)
        with self.assertRaises(core.WorkbenchError):
            core.save_map("vylov", map_data, spatial=True)
        self.assertEqual(path.read_bytes(), before)


class CommandTests(unittest.TestCase):
    def test_arena_command_uses_argument_array(self):
        command = server.build_command("arena", {"count": 2, "tier": 7, "skill": "hard", "mixed": True})
        self.assertEqual(command[-4:], ["2", "7", "hard", "mixed"])
        self.assertNotIn(";", " ".join(command))

    def test_invalid_tool_parameter_is_rejected(self):
        with self.assertRaises(core.WorkbenchError):
            server.build_command("arena", {"count": -1})
        with self.assertRaises(core.WorkbenchError):
            server.build_command("arena", {"skill": "impossible"})

    def test_non_finite_record_values_become_json_null(self):
        self.assertEqual(core.clean_json({"x": float("inf"), "y": [float("nan")]}), {"x": None, "y": [None]})


if __name__ == "__main__":
    unittest.main()
