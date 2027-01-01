"""Exercise the actual App's owned-storage scout without the legacy seed adapter."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import level1_fidelity as fidelity
import level1_original as original
from natural_explosion_playback import sprite_indices
from natural_route_window import check_raster_work

ROOT = Path(__file__).resolve().parents[1]
EXE: Path | None = None
OUTPUT: Path | None = None


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


class OwnedScoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(dir=OUTPUT)
        cls.root = Path(cls.temp.name)
        cls.route = ROOT / "tests/routes/level1_input_smoke.route"
        cls.assets = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                      for path in ROOT.iterdir() if path.is_file() and path.suffix in
                      (".EXE", ".DAT", ".SPR", ".PAL", ".SCH", ".SON", ".MST", ".CAR", ".ZBG")}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def replay(self, name, start, flags=(), command="--replay-level1-owned-scout", route=None):
        out = self.root / name
        result = subprocess.run([str(EXE), command, str(route or self.route), str(out), str(start), *flags],
            cwd=ROOT, env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy",
                LEZAC_LOAD_JSON_ASSETS="0", LEZAC_LOAD_ORIGINAL_ASSETS="1"),
            capture_output=True, text=True, timeout=60)
        return out, result

    def test_original_two_player_fire_stress_window(self):
        self.check_original_window("two_player_fire_stress", 4, 604,
            fixture_sha256="3f286b06b12670110a167ceeafc08dea356e68bf3bbbfe23fdc6fafcf3500352",
            contact_sha256="f9ab8e57cb15e229e4aa33d22f1ad37127b4721a5d590d7623650438c0ad8d76",
            lifecycle_sha256="43b755cb6296403ceb0b3ff00137991a07210200c6674c2f9e7a94b03d4cc125")

    def test_original_two_player_reentry_window(self):
        points = self.check_original_window("two_player_reentry", 604, 1204,
            fixture_sha256="e2d5562294d6d131d452a601df8a802b3fe8cf926292e6087a1c8a4db84bcca9",
            contact_sha256="b885d3a32bdf62d44471e0aa8a47e9988c4c244939decec09ca8a32fe91e77a7",
            lifecycle_sha256="a46928c11da395c924451349b28b21d322836959a07c92cc9e5fc27477e899df")
        # Tick 703 is fatal. A dying player is still in global state 1:
        # the next five contacts register, but the refilled health stays at 100.
        for tick in range(704, 710):
            before = points[tick, "after_nonplayers"][0]["state"]["players"][0]
            after = points[tick, "post_update"][0]["state"]["players"][0]
            self.assertEqual(before["health"][2:], [1, 0, int(tick < 709)], tick)
            self.assertEqual(after["health"], [100, 2, 1, 0, int(tick < 709)], tick)

    def test_original_two_player_second_reentry_window(self):
        points = self.check_original_window("two_player_second_reentry", 1204, 1804,
            fixture_sha256="db209007ec54a3f442c127795cc3290e2d286d7783dfdc20b6202956534fbcfe",
            contact_sha256="0d1927e8cd511291d1e6087897563e3567ca2e3956b3ae68ebb52a5f20685b47",
            lifecycle_sha256="96c05f403f5512cf39c1d1dbc1fc290e895ddbfcf5787d64abbf36199796a664")
        def players(tick):
            return points[tick, "post_update"][0]["state"]["players"]
        self.assertEqual(players(1253)[1]["health"][:3], [100, 1, 1])
        self.assertEqual(players(1301)[1]["health"][:3], [100, 1, 0])
        for tick, player, selection in ((1311, 1, 0), (1321, 0, 2)):
            self.assertEqual(players(tick)[player]["inventory"][selection],
                             players(tick - 1)[player]["inventory"][selection] - 1)
        # Original 6CA9/6CAE consumes BOTH banks after P1's constructor attempt.
        for tick in (1441, 1541):
            self.assertEqual(players(tick)[0]["inventory"][2], players(tick - 1)[0]["inventory"][2] - 1)
            self.assertEqual(players(tick)[1]["inventory"], players(tick - 1)[1]["inventory"])
            self.assertEqual([player["waiting"][3] for player in players(tick)], [0, 0])

    def test_original_two_player_empty_selection(self):
        points = self.check_original_window("two_player_empty_selection", 4, 604,
            fixture_sha256="ad67477afe676af5725fa992cbde248b8adf51fe0368c8d45ea70c1d020aa34d",
            contact_sha256="fc4288d3ff0a37765d3b9b547b15e400444ed10fe9e916106f6bf568adf23615",
            lifecycle_sha256="86777c03ff826e09654c0befeeddda650e2a667aabe62318df702344b659c816",
            check_fire=True)

        def inventories(tick, phase):
            return [p["inventory"] for p in points[tick, phase][0]["state"]["players"]]

        # The last unit still grants P1 priority. The next simultaneous edge goes to P2.
        for tick, winner, slot in ((159, 0, 2), (167, 1, 0), (186, 1, 0), (221, 0, 0)):
            before = inventories(tick, "present")
            expected = [items.copy() for items in before]
            expected[winner][slot] -= 1
            self.assertEqual(inventories(tick, "post_update"), expected, tick)
        self.assertEqual(inventories(159, "post_update")[0], [200, 20, 0, 0, 2])
        for tick in range(175, 186):
            players = points[tick, "post_update"][0]["state"]["players"]
            self.assertEqual([p["waiting"][3] for p in players], [1, 0], tick)
        self.assertEqual(inventories(203, "post_update")[0], [200, 20, 0, 0, 0])

    def check_player_records(self, players, payload, indices, at):
        # Both 38-byte records precede the nonplayer slots. The active animation,
        # reel value and physical bytes already have independent DOS hash checks.
        self.assertEqual(len(players), 2, at)
        states, fire = [], []
        for i, player in enumerate(players):
            context = f"{at} player {i + 1}"
            raw = payload[i * 38:(i + 1) * 38]
            countdown, death_ticks, pending, latch = player["waiting"]
            dead = player["health"][2]
            self.assertEqual(dead, int(raw[21] == 2), context)
            self.assertIn(pending, (0, 1), context)
            self.assertLessEqual(pending, dead, context)
            self.assertGreaterEqual(player["health"][1], 0, context)  # No eliminations in these windows.
            states.append(2 if dead and not pending else 1)
            fire.append(latch)
            # The wait word keeps decrementing past zero. Reentry preserves it.
            self.assertEqual(countdown, struct.unpack_from("<H", raw, 16)[0], context)
            self.assertEqual(death_ticks, countdown if pending else 0, context)
            self.assertEqual(player["score"], player["hud_score"][0], context)
            self.assertEqual(player["animation_backup"], list(struct.unpack_from("<6Bb", raw, 29)), context)
            visual = 38 + 1178 + raw[1] * 8
            descriptor = payload[visual + 4:visual + 8]
            self.assertIn(descriptor, indices, context)
            self.assertEqual(player["sprite"][:4],
                             [indices[descriptor], 0, raw[2], struct.unpack_from("<H", raw, 14)[0]], context)
        return bytes(states + fire)

    def check_original_window(self, name, first, last, *, fixture_sha256, contact_sha256,
                              lifecycle_sha256, check_fire=False):
        fixture = ROOT / f"tests/fixtures/{name}_original.json"
        raw_fixture = fixture.read_bytes()
        self.assertEqual(hashlib.sha256(raw_fixture).hexdigest(), fixture_sha256)
        oracle = json.loads(raw_fixture)
        self.assertEqual(oracle["schema"], "lezac.two-player-original-window.v1")
        self.assertEqual([oracle[key] for key in ("first", "last", "frames", "boundaries", "backing_bytes")],
                         [first, last, 601, 1202, 1612])
        for asset_name, digest in oracle["assets"].items():
            self.assertEqual(hashlib.sha256((ROOT / asset_name).read_bytes()).hexdigest(), digest, asset_name)
        route = ROOT / f"tests/routes/{name}.route"
        self.assertEqual(hashlib.sha256(route.read_bytes()).hexdigest(), oracle["route_sha256"])
        out, result = self.replay("original-" + name, first,
            ("--original-intro-wait", "--result-reels"), route=route)
        self.assertEqual(result.returncode, 0, result.stderr)
        main, backing = rows(out / "trace.jsonl"), rows(out / "actor_storage.jsonl")
        self.assertEqual(len(main), 2406)
        self.assertEqual(len(backing), len(main))
        for header in (main[0], backing[0]):
            self.assertEqual(header["actor_storage_mode"], "production-owned")
            self.assertIs(header["legacy_actor_seed_adapter"], False)
            self.assertIs(header["candidate_only"], True)
            self.assertIs(header["original_fidelity_claim"], False)
        self.assertEqual(backing[0]["separate_player1_layout"], [1, 38])
        checkpoints = {}
        for normal, stored in zip(main[1:-1], backing[1:-1]):
            self.assertEqual([normal[key] for key in ("seq", "tick", "phase")],
                             [stored[key] for key in ("seq", "tick", "phase")])
            key = normal["tick"], normal["phase"]
            self.assertNotIn(key, checkpoints)
            checkpoints[key] = normal, stored
        self.assertEqual(len(checkpoints), 2404)
        self.assertEqual(len(oracle["samples"]), 601)
        # In these four DOS recordings each window starts with two zeros.
        # DS:79E8..79E9 survive the player pass and the following display.
        contacts = bytearray()
        # From the same DOS windows: DS:79E6,79E7,1B7B,1B80, presentation then post-update.
        lifecycle = hashlib.sha256()
        indices = sprite_indices((ROOT / "BOMOMIMK.SPR").read_bytes())
        previous = bytes(2)
        for tick, expected in enumerate(oracle["samples"], first):
            self.assertEqual(expected["tick"], tick)
            players = checkpoints[tick, "after_nonplayers"][0]["state"]["players"]
            self.assertEqual(len(players), 2)
            current = bytes(player["health"][4] for player in players)
            contacts.extend(current)
            for phase in ("present", "post_update"):
                normal, stored = checkpoints[tick, phase]
                counters = bytes(p["health"][4] for p in normal["state"]["players"])
                self.assertEqual(counters, previous if phase == "present" else current,
                                 f"damage counters at {tick}:{phase}")
                payload = b""
                for field, size in (("player1", 38), ("actors", 1178), ("visuals", 264), ("links", 128)):
                    part = bytes.fromhex(stored[field + "_hex"])
                    self.assertEqual(len(part), size)
                    payload += part
                payload += bytes((stored["count"], stored["visual_count"])) + struct.pack("<H", stored["success"])
                self.assertEqual(len(payload), 1612)
                self.assertEqual(hashlib.sha256(payload).hexdigest(), expected[phase]["backing_sha256"],
                                 f"physical backing at {tick}:{phase}")
                projection = original.json_bytes(original.project_cpp(normal["state"], 2))
                self.assertEqual(hashlib.sha256(projection).hexdigest(), expected[phase]["projection_sha256"],
                                 f"typed projection at {tick}:{phase}")
                lifecycle.update(self.check_player_records(normal["state"]["players"], payload, indices,
                                                           f"{tick}:{phase}"))
                if check_fire:
                    self.assertEqual([p["waiting"][3] for p in normal["state"]["players"]],
                                     expected[phase]["fire"], f"fire banks at {tick}:{phase}")
                if phase == "present":
                    pixels = fidelity.read_ppm(out / f"frame_{tick:06d}.ppm")
                    self.assertEqual(hashlib.sha256(pixels).hexdigest(), expected["rgb_sha256"], f"RGB at {tick}")
            previous = current
        self.assertEqual(hashlib.sha256(contacts).hexdigest(), contact_sha256,
                         f"player contact counts in {name}")
        self.assertEqual(lifecycle.hexdigest(), lifecycle_sha256, f"player states and fire banks in {name}")
        self.assertEqual(len(list(out.glob("frame_*.ppm"))), 601)
        self.assertEqual(backing[-1]["retained_checkpoints"], 2404)
        self.assertEqual(main[-1]["retained_checkpoints"], 2404)
        self.assertIs(main[-1]["level1_route_complete"], False)
        self.assertEqual(self.assets, {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                     for name in self.assets})
        self.assertEqual(fixture.read_bytes(), raw_fixture)
        return checkpoints

    def test_owned_window_is_deterministic_read_only_and_complete(self):
        full, result = self.replay("owned-full", 1)
        self.assertEqual(result.returncode, 0, result.stderr)
        window, result = self.replay("owned-window", 12)
        self.assertEqual(result.returncode, 0, result.stderr)
        original = rows(full / "actor_storage.jsonl")
        retained = rows(window / "actor_storage.jsonl")
        main = rows(window / "trace.jsonl")
        self.assertEqual(retained[1:-1], [row for row in original[1:-1] if row["tick"] >= 12])
        self.assertEqual(len(retained[1:-1]), retained[-1]["retained_checkpoints"])
        self.assertEqual(retained[-1]["retained_checkpoints"], main[-1]["retained_checkpoints"])
        for header in (retained[0], main[0]):
            self.assertEqual(header["actor_storage_mode"], "production-owned")
            self.assertIs(header["legacy_actor_seed_adapter"], False)
            self.assertIs(header["candidate_only"], True)
            self.assertIs(header["original_fidelity_claim"], False)
        self.assertEqual(retained[0]["schema"], "lezac.actor-storage.scout.v1")
        self.assertEqual(retained[0]["actor_layout"], [31, 38])
        self.assertEqual(retained[0]["visual_layout"], [33, 8])
        self.assertEqual(retained[0]["link_layout"], [8, 16])
        self.assertIs(retained[0]["inactive_tails_included"], True)
        self.assertIs(retained[0]["visual_guard_included"], True)
        self.assertEqual(len(retained), len(main))
        self.assertGreater(max(row["count"] for row in retained[1:-1]), 0)
        for raw, normal in zip(retained[1:-1], main[1:-1]):
            self.assertEqual([raw[key] for key in ("seq", "tick", "phase")],
                             [normal[key] for key in ("seq", "tick", "phase")])
            self.assertEqual(len(bytes.fromhex(raw["actors_hex"])), 31 * 38)
            self.assertEqual(len(bytes.fromhex(raw["visuals_hex"])), 33 * 8)
            self.assertEqual(len(bytes.fromhex(raw["links_hex"])), 8 * 16)
            self.assertEqual(raw["visual_count"], raw["count"] + 2)
            self.assertEqual(len(raw["orders"]), raw["count"])
            self.assertEqual(len(set(raw["orders"])), raw["count"])
            self.assertTrue(all(order > 0 for order in raw["orders"]))
            if "frame" in normal:
                self.assertEqual((window / normal["frame"]).read_bytes(), (full / normal["frame"]).read_bytes())
        self.assertEqual(self.assets, {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                     for name in self.assets})

    def test_legacy_scout_has_no_owned_sidecar_or_mode_claim(self):
        out, result = self.replay("legacy", 180, command="--replay-level1-scout")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((out / "actor_storage.jsonl").exists())
        self.assertNotIn("actor_storage_mode", rows(out / "trace.jsonl")[0])

    def test_campaign_retains_owned_storage_and_live_hud_in_one_run(self):
        route = ROOT / "tests/routes/two_player_fire_stress.route"
        flags = ("--original-intro-wait", "--result-reels")
        previous, combined, hud = [self.replay(name, 600, flags, command, route) for name,command in (
            ("previous", "--replay-level1-owned-scout"), ("combined", "--replay-campaign-scout"),
            ("hud", "--replay-level1-hud-scout"))]
        for _, proc in (previous, combined, hud):
            self.assertEqual(proc.returncode, 0, proc.stderr)
        old, new, hud = previous[0], combined[0], hud[0]
        self.assertEqual((new/"actor_storage.jsonl").read_bytes(), (old/"actor_storage.jsonl").read_bytes())
        self.assertEqual((new/"result_reels.jsonl").read_bytes(), (old/"result_reels.jsonl").read_bytes())
        full = rows(new/"trace.jsonl")
        self.assertEqual(full[0].pop("hud_completion_source"), "live-presentation-state-v1")
        hud_rows = rows(hud/"trace.jsonl")
        owned = rows(old / "trace.jsonl")
        self.assertEqual(len(full), len(hud_rows))
        self.assertEqual(len(full), len(owned))
        # C++ raster regression for this five-frame route, not a DOS timing claim.
        presentations = []
        for r, h, baseline in zip(full, hud_rows, owned):
            self.assertNotIn("raster_work", baseline)
            self.assertNotIn("raster_work", h)
            if r.get("phase") == "present":
                tick = r["tick"]
                self.assertIs(type(tick), int)
                work = r.pop("raster_work")
                check_raster_work(work, tick)
                dispatches, credits = (261072, 309152) if tick < 602 else (261220, 309300)
                self.assertEqual(work, {"dispatches": dispatches, "words": 48704,
                                        "credits": credits}, tick)
                presentations.append(tick)
            if r.get("phase") in ("present", "post_update"):
                self.assertEqual(r.pop("hud_completion"), h["hud_completion"])
            if "frame" in r:
                self.assertEqual((new / r["frame"]).read_bytes(), (old / r["frame"]).read_bytes())
        self.assertEqual(presentations, list(range(600, 605)))
        self.assertEqual(full, owned)

        recorded, proc = self.replay("damage", 600, (*flags, "--damage-storage"), "--replay-campaign-scout", route)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((recorded / "actor_storage.jsonl").read_bytes(), (new / "actor_storage.jsonl").read_bytes())
        self.assertFalse((new / "fragment_playback.jsonl").exists())
        self.assertTrue((recorded / "fragment_playback.jsonl").is_file())
        observed = rows(recorded / "trace.jsonl")
        self.assertEqual(observed[0].pop("damage_storage"), "retained-damage-v1")
        for r in observed:
            if r.get("phase") == "present":
                self.assertIs(type(r["tick"]), int)
                check_raster_work(r["raster_work"], r["tick"])
            if r.get("phase") in ("present", "post_update"):
                self.assertEqual(len(bytes.fromhex(r.pop("damage_storage_hex"))), 21560)
        self.assertEqual(observed, rows(new / "trace.jsonl"))

        pickups, proc = self.replay("pickups", 600, (*flags, "--pickup-latches"), "--replay-campaign-scout", route)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((pickups / "actor_storage.jsonl").read_bytes(), (recorded / "actor_storage.jsonl").read_bytes())
        self.assertFalse((pickups / "fragment_playback.jsonl").exists())
        observed = rows(pickups / "trace.jsonl")
        self.assertEqual(observed[0].pop("pickup_latches"), "two-player-v1")
        for r in observed:
            if r.get("phase") in ("present", "after_nonplayers", "post_update"):
                self.assertEqual(r.pop("pickup_latches"), [0, 0])
            if "frame" in r:
                self.assertEqual((pickups / r["frame"]).read_bytes(), (recorded / r["frame"]).read_bytes())
        self.assertEqual(observed, rows(recorded / "trace.jsonl"))

    def test_campaign_limits_do_not_extend_existing_modes(self):
        flags = ("--original-intro-wait","--result-reels")
        route = self.root / "long.route"
        text = self.route.read_text()
        for end,start,valid in ((65535,65535,True),(65535,63488,True),(65535,63487,False),
                                (65536,65535,False),(65535,0,False),(20001,20002,False)):
            route.write_text(text.replace("ticks 180",f"ticks {end}"))
            if valid:
                self.assertEqual(fidelity.read_route(route,campaign_start=start)[0]["ticks"],end)
                # Reach the post-parse output check without running a 65k-tick simulation.
                name = f"accepted-campaign-{end}-{start}"
                (self.root/name).mkdir()
                _,proc = self.replay(name,start,flags,"--replay-campaign-scout",route)
                self.assertNotEqual(proc.returncode,0)
                self.assertIn("replay output must not already exist",proc.stderr)
            else:
                with self.assertRaises(fidelity.EvidenceError):
                    fidelity.read_route(route,campaign_start=start)
                out,proc=self.replay(f"invalid-campaign-{end}-{start}",start,flags,"--replay-campaign-scout",route)
                self.assertNotEqual(proc.returncode,0)
                self.assertFalse(out.exists())
            with self.assertRaises(fidelity.EvidenceError):
                fidelity.read_route(route)
        route.write_text(text.replace("ticks 180","ticks 20001"))
        for i,command in enumerate(("--replay-level1-owned-scout","--replay-level1-hud-scout","--replay-level1-scout")):
            out,proc=self.replay(f"legacy-limit-{i}",20000,flags,command,route)
            self.assertNotEqual(proc.returncode,0)
            self.assertFalse(out.exists())
        for i,args in enumerate(((), flags[:1], (*flags, "--result-typing"),
                                 (*flags, "--damage-storage", "--damage-storage"),
                                 (*flags, "--pickup-latches", "--damage-storage"),
                                 (*flags, "--forward-debris", "--pickup-latches"),
                                 ("--original-intro-wait", "--pickup-latches"),
                                 ("--original-intro-wait", "--damage-storage"))):
            out,proc=self.replay(f"campaign-flags-{i}",179,args,"--replay-campaign-scout")
            self.assertNotEqual(proc.returncode,0)
            self.assertFalse(out.exists())

    def test_invalid_windows_and_flags_create_no_output(self):
        cases = [(value, ()) for value in (0, -1, 181, 20001, "+1", "1.0")]
        cases += [(12, ("--result-reels",)), (12, ("--original-intro-wait", "--unknown")),
                  (12, ("--original-intro-wait", "--result-typing", "--result-typing"))]
        for index, (start, flags) in enumerate(cases):
            with self.subTest(start=start, flags=flags):
                out, result = self.replay(f"invalid-{index}", start, flags)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(out.exists())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    EXE, OUTPUT = args.exe.resolve(), args.out.resolve() if args.out else None
    if OUTPUT is not None:
        OUTPUT.mkdir(parents=True, exist_ok=True)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(OwnedScoutTests))
    if not result.wasSuccessful():
        raise SystemExit(1)
    print(f"owned_actor_scout_tests=ok tests={result.testsRun} candidate_only=1 original_fidelity_claim=0")
