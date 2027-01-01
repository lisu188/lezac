#include "gameplay/session_host.hpp"
#include "gameplay/gran_actor_projection.hpp"
#include "gameplay/player_contact_projection.hpp"
#include "diagnostics/gameplay/gameplay_replay.hpp"
#include "gameplay/damage_lane_memory.hpp"
#include <algorithm>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string_view>
#include <type_traits>
#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

using namespace lezac;
using namespace lezac::gameplay;

namespace {
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

using test::Host;
using test::writeCanvasFrame;

void checkPlayerContacts() {
    for (std::size_t slot = 0; slot < 2; ++slot) {
        for (const bool dying : {false, true}) {
            for (const int cooldown : {-1, 0, 1}) {
                for (int before = 0; before < 256; ++before) {
                    for (int amount = 0; amount < 256; ++amount) {
                        PlayerContacts contacts{{13, 27}, {4, 2}};
                        contacts.hits[slot] = static_cast<uint8_t>(before);
                        auto expected = contacts;
                        if (dying || cooldown <= 0)
                            expected.hits[slot] = static_cast<uint8_t>((before + amount) % 256);
                        contacts.queueDamage(slot, static_cast<uint8_t>(amount), dying, cooldown);
                        require(contacts == expected, "Contact counter, cooldown or neighboring latch changed");
                    }
                }
            }
        }
    }
    PlayerContacts active{{255, 7}, {4, 1}};
    const auto saved = active;
    active.clear();
    require(active == PlayerContacts{} && saved == PlayerContacts{{255, 7}, {4, 1}},
            "Clearing player contacts changed the saved frame");
}

void checkSharedReentryWait() {
    for (uint8_t first = 0; first <= 2; ++first) {
        for (uint8_t second = 0; second <= 2; ++second) {
            for (int current = 0; current < 256; ++current) {
                SharedReentryWait wait{static_cast<uint8_t>(current)};
                const bool active = first == 1 || second == 1;
                const bool restart = !active && current == 229;
                int notifications = 0;
                const bool reload = wait.advance(first, second, [&](std::string_view event) {
                    require(!wait.promoted, "promotion occurred before the observer");
                    if (++notifications == 1)
                        require(event == "fallback_increment" && wait.ticks == current, "wrong increment boundary");
                    else
                        require(event == "fallback_promote" && wait.ticks == 230, "wrong promotion boundary");
                });
                require(reload == restart && wait.promoted == restart, "wrong shared restart decision");
                require(wait.ticks == (active ? 0 : (current + 1) % 256), "shared counter is not a byte");
                require(notifications == (active ? 0 : restart ? 2 : 1), "wrong shared wait notifications");
            }
        }
    }

    SharedReentryWait wait{17};
    wait.prepare(true);
    require(wait.ticks == 17 && wait.playerState(0, true, true) == 1 &&
            wait.playerState(0, true, false) == 2, "death countdown and wait must be distinct");
    wait.prepare(false);
    require(wait.ticks == 229 && wait.advance(2, 0, {}), "closed gate did not accelerate the restart");
    require(wait.playerState(0, true, false) == 1 && wait.playerState(-1, true, false) == 0,
            "restart must promote waiting players only");
}

struct PatternDigest {
    uint64_t value = 0xcbf29ce484222325ULL;

    void byte(uint8_t v) { value = (value ^ v) * 0x100000001b3ULL; }
    void word(uint16_t v) {
        byte(static_cast<uint8_t>(v));
        byte(static_cast<uint8_t>(v >> 8));
    }

    void observe(const GameplayFixture& state, const Host& host) {
        const auto& flames = state.flameRecords_;
        require(flames.size() <= 198, "flame pool exceeded its capacity");
        word(static_cast<uint16_t>(flames.size()));
        for (size_t i = 0; i < 199; ++i)
            for (size_t j = 0; j < 11; ++j) byte(flameLaneByte(flames.retainedSlot(i), j));
        for (size_t i = 0; i < 199; ++i) byte(flames.retainedSlot(i).mass);
        word(host.sound.requestCursor());
        byte(host.sound.requestSelector());
        const auto latch = host.sound.latch();
        word(latch.latchedOffset);
        byte(latch.currentSelector);
        byte(latch.active);
        word(state.cameraShakeTicks_);
        byte(host.presentation.hudPaletteQueue().count);
    }
};

// natural_level4_support_column: independent single-actor updates. Each
// four-cell row is uniform in the 4x4 DOS window; unlisted rows are clear.
void checkLevel4FlyerContacts(const resources::AssetCatalog& assets) {
    struct Motion {
        int16_t x, y, vx, vy;
        uint8_t fx, fy;
    };
    struct Case {
        int tick;
        uint32_t seed;
        float playerX, playerY;
        uint16_t period, speed, radius, origin;
        uint8_t above, inside, cursor, counter;
        int hp;
        Motion before, after;
        int finalHp;
        uint8_t finalCursor, finalCounter;
    };
    constexpr Case cases[]{
        {9738, 0xf499b9c7, 603.0f, 400.0f, 18, 445, 54, 2048, 0, 9, 49, 0, 4,
         {388, 174, -382, 364, 46, 180}, {388, 176, 0, 364, 46, 32}, 2, 49, 254},
        {9739, 0x81c6788b, 603.0f, 400.0f, 18, 445, 54, 2148, 0, 9, 49, 254, 2,
         {388, 176, 0, 364, 46, 32}, {388, 177, 0, 364, 46, 140}, 0, 50, 254},
        {9762, 0x26ef05d7, 603.0f, 400.0f, 14, 357, 53, 2048, 7, 76, 51, 2, 3,
         {395, 172, 190, 223, 182, 91}, {395, 173, 0, 223, 182, 58}, 1, 49, 254},
        {9763, 0xd74a42d1, 603.0f, 400.0f, 14, 357, 53, 2048, 7, 76, 49, 254, 1,
         {395, 173, 0, 223, 182, 58}, {395, 174, 0, 223, 182, 25}, 0, 50, 254},
        {10368, 0xa8b05c40, 632.0f, 392.0f, 11, 511, 54, 58, 1, 0, 50, 1, 3,
         {475, 15, -371, -251, 48, 195}, {474, 15, -239, 1, 65, 196}, 3, 50, 2},
        {10379, 0x74eb8646, 632.0f, 392.0f, 11, 511, 54, 57, 1, 0, 51, 0, 3,
         {464, 15, -239, 1, 235, 206}, {462, 15, -492, 1, 255, 207}, 3, 51, 1},
    };
    for (const auto& c : cases) {
        Host host(assets);
        diagnostics::GameplayReplay replay(host.services());
        auto& state = replay.fixture();
        state.legacyActorSeedsEnabled_ = false;
        state.randomSeed_ = c.seed;
        state.logicTick_ = c.tick - 1623;
        state.player_.x = c.playerX;
        state.player_.y = c.playerY;
        auto& level = state.level_;
        level.width = 100;
        level.height = 58;
        level.tiles.assign(5800, 0);
        level.wordLayer.assign(5800, 0);
        // Tick 9738 crosses into a clear row: damage must use the saved origin.
        std::fill_n(level.tiles.begin() + c.origin, 4, c.above);
        std::fill_n(level.tiles.begin() + c.origin + level.width, 4, c.inside);
        auto& actor = state.monsters_.emplace_back();
        const auto [x, y, vx, vy, fx, fy] = c.before;
        actor.actorOrder = 1;
        actor.kind = 3;
        actor.behavior = 4;
        actor.x = x; actor.y = y;
        actor.vx8 = vx; actor.vy8 = vy;
        actor.fracX = fx; actor.fracY = fy;
        actor.ai0 = c.period; actor.ai1 = c.speed; actor.ai2 = c.radius;
        actor.hp = c.hp;
        actor.animStart = 49; actor.animEnd = 51; actor.animDelay = 2;
        actor.animFrame = actor.animCursor = c.cursor;
        actor.animTick = c.counter;
        auto& slots = state.actorSlots_;
        slots.resetForLevel(replay.actorSpriteDescriptor(1));
        const auto sprite = static_cast<uint16_t>(c.cursor + 1);
        require(slots.append(1, {3, 0, 4, sprite, vx, vy, x, y}, replay.actorSpriteDescriptor(sprite)),
                "Cannot allocate Level 4 flyer");
        slots.initializeSpawnedMonster(1, actor, 0);
        slots.writeMonsterMotion(1, actor);
        replay.updateMonsters(0.0f);
        const auto& a = state.monsters_.at(0);
        const auto& raw = slots.actor(1);
        const bool fatal = c.finalHp == 0;
        if (a.x != c.after.x || a.y != c.after.y || a.vx8 != c.after.vx || a.vy8 != c.after.vy ||
            a.fracX != c.after.fx || a.fracY != c.after.fy || a.hp != c.finalHp ||
            a.animCursor != c.finalCursor || a.animTick != c.finalCounter || a.animMode != (fatal ? 0 : 1) ||
            a.kind != (fatal ? 12 : 3) || a.behavior != (fatal ? 2 : 4) ||
            raw[0] != a.kind || raw[21] != a.behavior ||
            (fatal ? (raw[2] != 25 || a.stateTimer != 49) : raw[36] != a.hp - 1))
            throw std::runtime_error("Level 4 flyer contact differs at tick " + std::to_string(c.tick));
    }
}

// tools/audit_actor_contact_step.py captures 1000:738F..741E. Replay the
// same inputs through each owned player and check both physical records.
void checkActorContactStep(const resources::AssetCatalog& assets, const char* path) {
    Host host(assets);
    diagnostics::GameplayReplay replay(host.services());
    auto& state = replay.fixture();
    auto& slots = state.actorSlots_;
    const auto word = [](const auto& row, size_t offset) {
        return static_cast<uint16_t>(row[offset] | (uint16_t{row[offset + 1]} << 8));
    };
    constexpr size_t cases = 65536 + 16 * 9 * 9;
    std::vector<uint8_t> bytes;
    bytes.reserve(10 * cases);
    for (size_t index = 0; index < 2; ++index) {
        auto& player = index == 0 ? state.player_ : state.player2_;
        PatternDigest digest;
        size_t used = 0;
        const auto byte = [&](uint8_t b) {
            digest.byte(b);
            if (index == 0) bytes.push_back(b);
            else require(bytes.at(used) == b, "Player contact steps disagree");
            ++used;
        };
        const auto emit = [&](uint16_t value) {
            byte(static_cast<uint8_t>(value));
            byte(static_cast<uint8_t>(value >> 8));
        };
        const auto step = [&](int x, int y, int16_t vx, int16_t vy, uint8_t fx, uint8_t fy, int mask) {
            const ActorEdges edges{
                (mask & 1) != 0, (mask & 2) != 0, (mask & 4) != 0, (mask & 8) != 0};
            player.vx8 = vx;
            player.vy8 = vy;
            player.fracX = fx;
            player.fracY = fy;
            replay.integratePlayerMotion(player, x, y, edges);
            const auto& visual = slots.state().visuals[index];
            const auto& record = slots.playerRecord(index);
            require(player.x == static_cast<int16_t>(word(visual, 0)) &&
                    player.y == static_cast<int16_t>(word(visual, 2)) &&
                    player.vx8 == static_cast<int16_t>(word(record, 6)) &&
                    player.vy8 == static_cast<int16_t>(word(record, 8)) &&
                    player.fracX == word(record, 10) && player.fracY == word(record, 12),
                    "Player contact writeback differs from signed word locals");
            require(player.vx == player.vx8 / 256.0f && player.vy == player.vy8 / 256.0f &&
                    player.grounded == (edges.bottom && player.vy8 == 0), "Player motion mirrors differ");
            emit(word(visual, 0));
            emit(word(visual, 2));
            emit(word(record, 6));
            emit(word(record, 8));
            byte(player.fracX);
            byte(player.fracY);
        };
        for (int vx = -32768; vx <= 32767; ++vx)
            step(100, 100, static_cast<int16_t>(vx), 0, 0, 0, vx < 0 ? 4 : 8);
        constexpr int16_t values[]{-32768, -32767, -257, -1, 0, 1, 255, 256, 32767};
        for (int mask = 0; mask < 16; ++mask) {
            for (size_t i = 0; i < std::size(values); ++i) {
                for (size_t j = 0; j < std::size(values); ++j) {
                    const auto fx = static_cast<uint8_t>(73 * i + 151 * j + 17 * static_cast<size_t>(mask));
                    step(i % 2 ? 32767 : -32768, j % 2 ? 32767 : -32768, values[i], values[j],
                         fx, static_cast<uint8_t>(255 - fx), mask);
                }
            }
        }
        require(used == 10 * cases && digest.value == 0x5de9356316d17747ULL,
                "Player contact step differs from the original");
    }
    if (path) {
        std::ofstream output(path, std::ios::binary);
        output.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
        output.close();
        require(static_cast<bool>(output), "Cannot write actor contact step projection");
    }
    std::cout << "actor_contact_step=ok players=2 cases_per_player=" << cases
              << " wall_words=65536 edge_masks=16 physical_records=1 natural_route=0\n";
}

// Controlled variants of the Level 7 head at tick 22124. The original loop
// runs from 7ECB through the return at 7EE4, before the next actor moves.
void checkBossTargetWriteback(const resources::AssetCatalog& assets) {
    struct Motion {
        int x, y;
        int16_t vx, vy;
        uint8_t fx, fy;
        bool operator==(const Motion&) const = default;
    };
    struct Case {
        int clock;
        Motion before;
        int dx, dy, dx2, dy2;
        bool waiting;
        uint8_t edges, tile;
        Motion after;
        uint32_t seed;
    };
    constexpr Case cases[]{
        // P2 nearer, a tie, then the same nearer P2 waiting for reentry.
        {18241, {100, 102, 0, 256, 0, 128}, 740, 226, -52, 20, false, 0, 0,
         {98, 103, -321, 320, 191, 192}, 0x582b1c9f},
        {18241, {100, 102, 0, 256, 0, 128}, 42, 30, -52, 20, false, 0, 0,
         {101, 103, 321, 320, 65, 192}, 0x582b1c9f},
        {18241, {100, 102, 0, 256, 0, 128}, 740, 226, -52, 20, true, 0, 0,
         {101, 103, 321, 320, 65, 192}, 0x582b1c9f},
        // Last edge cell only: ceiling cutoff, ceiling plus floor, both wall signs.
        {18241, {100, 102, 0, -411, 255, 255}, 740, 226, -52, 20, false, 1, 76,
         {99, 103, -321, 173, 190, 172}, 0x582b1c9f},
        {18241, {100, 102, 0, -411, 255, 255}, 740, 226, -52, 20, false, 1, 77,
         {99, 101, -321, -347, 190, 164}, 0x582b1c9f},
        {18241, {100, 102, 0, -411, 255, 255}, 740, 226, -52, 20, false, 3, 76,
         {99, 105, -321, 596, 190, 83}, 0xd0918b1c},
        {18270, {100, 102, 0, 256, 0, 128}, -52, 20, 42, 10, false, 10, 76,
         {99, 97, -160, -1193, 96, 215}, 0xd0918b1c},
        {18270, {100, 102, 0, 256, 0, 128}, 52, 20, -42, 10, false, 6, 76,
         {100, 97, 160, -1193, 160, 215}, 0xd0918b1c},
        // Controlled coordinate limits, not natural Level 7 positions.
        {18240, {32767, 102, 256, 256, 0, 128}, -42, 30, -52, 20, false, 0, 0,
         {-32768, 103, 256, 320, 0, 192}, 0x3df10481},
        {18240, {-32768, 102, -1, 256, 0, 128}, 42, 30, 52, 20, false, 0, 0,
         {32767, 103, -1, 320, 255, 192}, 0x3df10481},
        {18240, {100, 32767, 256, 192, 0, 128}, 42, -30, 52, -20, false, 0, 0,
         {101, -32768, 256, 256, 0, 128}, 0x3df10481},
        {18240, {100, -32768, -1, -65, 0, 0}, 42, 30, 52, 20, false, 0, 0,
         {99, 32767, -1, -1, 255, 255}, 0x3df10481},
    };
    for (const auto& c : cases) {
        Host host(assets);
        diagnostics::GameplayReplay replay(host.services());
        auto& state = replay.fixture();
        state.legacyActorSeedsEnabled_ = false;
        state.playerCount_ = 2;
        state.lives_ = state.lives2_ = 2;
        replay.resetLevel(6);
        auto& head = state.monsters_.at(0);
        require(head.kind == 30 && head.behavior == 6 && head.bossVisual == 6 &&
                head.bossBoxW == 5 && head.bossBoxH == 4 && !head.hotspotY, "Unexpected GRAN head");
        const auto [x, y, vx, vy, fx, fy] = c.before;
        head.x = x; head.y = y;
        head.vx8 = vx; head.vy8 = vy;
        head.fracX = fx; head.fracY = fy;
        head.animTick = 3;
        state.logicTick_ = c.clock;
        state.randomSeed_ = 0x3df10481;
        state.player_.x = static_cast<float>(x + c.dx);
        state.player_.y = static_cast<float>(y + c.dy);
        state.player2_.x = static_cast<float>(x + c.dx2);
        state.player2_.y = static_cast<float>(y + c.dy2);
        state.player2Dead_ = c.waiting;
        auto& tiles = state.level_.tiles;
        // Back the full object segment, including the off-map word-limit probes.
        tiles.assign(65536, 0);
        // All marked cases use the 5x4 box at (100, 102), tile (12, 12).
        constexpr int stride = 140, base = 12 * stride + 12;
        constexpr int ends[]{base - stride + 4, base + 4 * stride + 4,
                             base + 3 * stride - 1, base + 3 * stride + 5};
        for (size_t edge = 0; edge < std::size(ends); ++edge)
            if (c.edges & (1u << edge)) tiles[ends[edge]] = c.tile;
        auto& slots = state.actorSlots_;
        slots.writeMonsterMotion(head.actorOrder, head);
        replay.updateMonsters(0.0f, head.actorOrder);
        const auto& raw = slots.actor(head.actorOrder);
        const auto& visual = slots.visual(head.actorOrder);
        const auto word = [](const auto& row, size_t i) {
            return static_cast<int16_t>(row[i] | (uint16_t{row[i + 1]} << 8));
        };
        const auto& wanted = c.after;
        require(word(visual, 0) == wanted.x && word(visual, 2) == wanted.y &&
                word(raw, 6) == wanted.vx && word(raw, 8) == wanted.vy &&
                word(raw, 10) == wanted.fx && word(raw, 12) == wanted.fy &&
                state.randomSeed_ == c.seed, "Boss physical motion or final seed differs");
        if (Motion{head.x, head.y, head.vx8, head.vy8, head.fracX, head.fracY} != wanted)
            throw std::runtime_error("Boss motion differs after (" + std::to_string(x) + ", " +
                                     std::to_string(y) + "): (" + std::to_string(head.x) + ", " +
                                     std::to_string(head.y) + ")");
    }
}

// The 6053 inputs in tools/audit_actor_targets.py vary the two words that
// may survive from the caller. Only player state 1 replaces its Y word.
void checkActorTargets(const resources::AssetCatalog& assets, const char* path) {
    Host host(assets);
    diagnostics::GameplayReplay replay(host.services());
    auto& state = replay.fixture();
    state.playerCount_ = 2;
    state.pendingLifeLoss_ = state.pendingLifeLoss2_ = state.sharedWait_.promoted = false;
    ActiveMonster actor;
    actor.x = 32767;
    actor.y = -32768;
    constexpr int16_t retained[]{-32768, -32767, -6001, -777, 0, 1, 123, 5999, 32767};
    constexpr int16_t deltas[][4]{
        {1, 1, 2, 2},
        {2, 3, 1, 1},
        {6300, 1, 3, 4},
        {-5, 7, 7000, -1},
        {-7, 8, 15, 0},
        {-32768, 1, 100, 100},
        {32767, 32767, 1, 0},
        {1, 1, -32768, 0},
        {-32768, -32768, -32768, 0},
        {-6000, 0, 6000, 0},
    };
    constexpr size_t cases = 9 * std::size(deltas) * std::size(retained) * std::size(retained);
    std::vector<uint8_t> bytes;
    bytes.reserve(4 * cases);
    PatternDigest digest;
    const auto emit = [&](int16_t value) {
        const auto word = static_cast<uint16_t>(value);
        digest.word(word);
        bytes.push_back(static_cast<uint8_t>(word));
        bytes.push_back(static_cast<uint8_t>(word >> 8));
    };
    unsigned different = 0, mixed = 0;
    for (int first = 0; first <= 2; ++first) {
        for (int second = 0; second <= 2; ++second) {
            state.lives_ = first == 0 ? -1 : 2;
            state.lives2_ = second == 0 ? -1 : 2;
            state.playerDead_ = first == 2;
            state.player2Dead_ = second == 2;
            require(replay.originalPlayerState(1) == first && replay.originalPlayerState(2) == second,
                    "Player target states differ");
            for (const auto& [dx, dy, dx2, dy2] : deltas) {
                state.player_.x = static_cast<float>(actor.x + dx);
                state.player_.y = static_cast<float>(actor.y + dy);
                state.player2_.x = static_cast<float>(actor.x + dx2);
                state.player2_.y = static_cast<float>(actor.y + dy2);
                const auto fallback = replay.monsterTargetDelta(actor);
                for (auto y1 : retained) {
                    for (auto y2 : retained) {
                        const auto selected = replay.monsterTargetDelta(actor, {y1, y2});
                        emit(selected.x);
                        emit(selected.y);
                        if (selected.x != fallback.x || selected.y != fallback.y) {
                            ++different;
                            if ((first == 1) != (second == 1)) ++mixed;
                            require(y1 != 0 || y2 != 0, "Default target did not use neutral Y words");
                        }
                    }
                }
            }
        }
    }
    require(bytes.size() == 4 * cases && digest.value == 0x9294f9977b6aa9d7ULL &&
            different == 3306 && mixed == 666, "Player target selection differs from the original");
    if (path) {
        std::ofstream output(path, std::ios::binary);
        output.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
        output.close();
        require(static_cast<bool>(output), "Cannot write actor target projection");
    }
    std::cout << "actor_targets=ok cases=" << cases << " differs_from_zero=" << different
              << " one_active_differences=" << mixed << " supplied_stack=1 natural_route=0\n";
}

// Match tools/audit_monster_contacts.py at 654E, before motion. Dying
// players and waiting players both have behavior 2 but different slot states.
void checkMonsterContacts(const resources::AssetCatalog& assets, const char* path) {
    Host host(assets);
    diagnostics::GameplayReplay replay(host.services());
    auto& state = replay.fixture();
    constexpr uint8_t kinds[]{0, 1, 8, 9, 18, 19, 29, 30, 31, 255};
    constexpr uint8_t counters[][2]{{0, 0}, {255, 254}, {254, 255}};
    ActiveMonster monster;
    monster.x = 32767;
    monster.y = -32768;
    monster.hotspotY = 6;
    PatternDigest digest;
    std::vector<uint8_t> bytes;
    unsigned dying = 0, wrapped = 0, both = 0;
    test::contact::forEachSite(replay, monster.x, monster.y, kinds,
            [&](uint8_t kind, bool dying1, bool dying2) {
        monster.kind = kind;
        for (const auto& before : counters) {
            state.playerContacts_.hits = {before[0], before[1]};
            replay.queueMonsterContacts(monster);
            const auto [a, b] = state.playerContacts_.hits;
            dying += (dying1 && a != before[0]) + (dying2 && b != before[1]);
            wrapped += (a < before[0]) + (b < before[1]);
            both += a != before[0] && b != before[1];
            digest.byte(a);
            digest.byte(b);
            bytes.push_back(a);
            bytes.push_back(b);
        }
    });
    require(bytes.size() == 9600 && digest.value == 0x9aacd4ab53f55595ULL &&
            dying == 720 && wrapped == 480 && both == 180, "Original monster contact counters differ");
    if (path) {
        std::ofstream output(path, std::ios::binary);
        output.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
        output.close();
        require(static_cast<bool>(output), "Cannot write monster contact projection");
    }
    std::cout << "monster_contacts=ok cases=4800 dying_hits=" << dying << " wrapped=" << wrapped
              << " both=" << both << " natural_route=0\n";
}

void checkRewardContacts(const resources::AssetCatalog& assets, const char* path) {
    std::vector<uint8_t> bytes;
    test::contact::projectRewards(bytes, assets);
    PatternDigest digest;
    for (auto v : bytes) digest.byte(v);
    require(bytes.size() == 250880 && digest.value == 0xc30253e120cc8ec5ULL,
            "Original reward actor projection differs");
    // After both marker draws, the last two seeds cover all five inventory range endpoints.
    for (const auto seed : {0x12345678u, 13899u, 7780u})
        test::contact::projectGrants(bytes, assets, seed);
    for (size_t i = 250880; i < bytes.size(); ++i) digest.byte(bytes[i]);
    require(bytes.size() == 251636 && digest.value == 0xd8439a2b59711963ULL,
            "Original reward grants differ");
    if (path) {
        std::ofstream output(path, std::ios::binary);
        output.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
        output.close();
        require(static_cast<bool>(output), "Cannot write reward contact projection");
    }
    std::cout << "reward_contacts=ok cases=8960 banks=2 grant_pairs=42 frames=84 natural_route=0\n";
}

void checkRewardFrames(const resources::AssetCatalog& assets, const char* path, bool exportHealth) {
    std::vector<uint8_t> bytes, health;
    for (unsigned count : {1u, 2u})
        for (unsigned deaths = 0; deaths < 4; ++deaths)
            for (unsigned touching = 0; touching < 4; ++touching)
                for (unsigned bonus = 0; bonus < 7; ++bonus)
                    test::contact::projectRewardFrames(bytes, health, assets, count, deaths, touching, bonus);
    PatternDigest digest;
    for (auto v : bytes) digest.byte(v);
    require(bytes.size() == 12544 && digest.value == 0xc7275a7bb41d8e15ULL,
            "Original reward frame projection differs");
    PatternDigest order;
    for (auto v : health) order.byte(v);
    require(health.size() == 4256 && order.value == 0xf61f1396d8b51d4fULL,
            "Original player health write order differs");
    test::contact::checkReentryReset(assets);
    if (path) {
        const auto& projection = exportHealth ? health : bytes;
        std::ofstream output(path, std::ios::binary);
        output.write(reinterpret_cast<const char*>(projection.data()), static_cast<std::streamsize>(projection.size()));
        output.close();
        require(static_cast<bool>(output), "Cannot write reward frame projection");
    }
    if (exportHealth) {
        std::cout << "player_write_order=ok cases=224 updates=448 writes=952 natural_route=0\n";
        return;
    }
    std::cout << "reward_frames=ok cases=224 updates=448 reentry_reset=1 natural_route=0\n";
}

void checkGranActors(const resources::AssetCatalog& assets, const char* path) {
    std::vector<uint8_t> bytes;
    for (int mode : {0, 1, 2}) {
        const auto bank = test::granControl(assets, mode);
        for (const auto actors : std::array<uint8_t, 3>{0, 1, 23})
            for (const auto prior : std::array<uint8_t, 2>{0, 1})
                test::projectGranActors(bytes, assets, bank, actors, prior);
    }
    PatternDigest digest;
    for (uint8_t byte : bytes) digest.byte(byte);
    require(bytes.size() == 11052 && digest.value == 0x2355ec7e7e5c5a66ULL,
            "GRAN actors differ from the original");
    if (path) {
        std::ofstream output(path, std::ios::binary);
        output.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
        output.close();
        require(static_cast<bool>(output), "Cannot write GRAN actor projection");
    }
    std::cout << "gran_actors=ok loads=18 original_bank=6 controlled=12 actors=126 prior_links=9 natural_route=0\n";
}

// tools/audit_hud_palette_tail.py runs the original from 1000:806A to 81F6.
// Groups: no rain, blocked, falling, full debris queue, flagged, collapse.
// Then zero: isolated, against a 128-cell group at slot 250, and over capacity.
void checkHudPaletteTail(const resources::AssetCatalog& assets, const char* path) {
    // 7F34..8049 visits slot 2 even when its actor is disabled. A frame
    // without fades must retain that word, not the last slot of a past fade.
    for (int players : {1, 2}) {
        Host frameHost(assets);
        diagnostics::GameplayReplay frame(frameHost.services());
        frame.uiActions().prepareNewGame(players);
        frame.resetLevel(0);
        auto& data = frame.fixture().damageLaneData_;
        data[0x2082] = 1;
        data[0x2083] = 0xa5;
        frameHost.present = [&] {
            auto snapshot = frameHost.presentation.snapshot();
            snapshot.hudPaletteQueue = {};
            frameHost.presentation.restore(snapshot);
        };
        frame.updateWithControls({}, 1.0f / 60.0f);
        require(frameHost.presentation.hudPaletteQueue().count == 0 &&
                data[0x2082] == 2 && data[0x2083] == 0, "inactive palette lost player loop cursor");
    }

    constexpr uint16_t markers[]{0x4001, 0x4001, 0x4000, 0x7fff, 0x8001, 0x3fff, 0, 0, 0};
    constexpr uint64_t expected[]{
        0x085846a4cb328da6ull, 0xb728aa88ef308813ull, 0x4027326e114f28bdull,
        0x829ae588833d7e89ull, 0x92d26a1c6752f0a5ull, 0xe3843dd5a4396499ull,
        0x5318340b3924932dull, 0xfe2079b6cb357c1eull, 0x8eaa6b34c52cb035ull,
    };
    static_assert(std::size(expected) == std::size(markers));
    std::vector<uint8_t> bytes;
    Host host(assets);
    diagnostics::GameplayReplay replay(host.services());
    auto& state = replay.fixture();
    auto& level = state.level_;
    level.width = 60;
    level.height = 33;
    level.objectiveTile = 107;
    state.mapPlaneMemory_.restoreSeparatedPlanesForFixture();
    for (size_t mode = 0; mode < std::size(markers); ++mode) {
        PatternDigest digest;
        const auto byte = [&](uint8_t v) { digest.byte(v); bytes.push_back(v); };
        const auto word = [&](uint16_t v) { byte(static_cast<uint8_t>(v)); byte(static_cast<uint8_t>(v >> 8)); };
        for (int i = 0; i < 256; ++i) {
            const auto value = static_cast<uint8_t>(i);
            const auto slots = i / 3 % 4;
            state.logicTick_ = value;
            state.randomSeed_ = 0x1234ab00u + value;
            state.cameraShakeOffset_ = 8;
            state.cameraShakeTicks_ = std::array<uint16_t, 3>{0, 1, 7}[i % 3];
            state.debrisQueue_.setLiveSize(mode == 3 ? 1401 : 0);
            state.collapseQueue_.setLiveSize(mode == 8 ? 250 : mode == 7 ? 249 : 0);
            state.damageLaneData_[0x2082] = 0x5a;
            state.damageLaneData_[0x2083] = 0xa5;
            state.damageLaneData_[0x208c] = 2;
            state.corpseRewardRoll_ = 114;
            state.nextCollapseFragmentWord_ = markers[mode];
            state.bonusRainTicks_ = static_cast<uint8_t>(mode == 0 ? 0 : 1 + i % 46);
            level.tiles.assign(1980, mode == 1 ? 77 : 0);
            level.wordLayer.assign(1980, 0x1234);
            const size_t slotIndex = mode >= 7 ? 249 : 0;
            if (mode >= 6) {
                state.tileSeederResult_ = 0xab;
                auto& slot = state.collapseQueue_.retainedSlot(slotIndex);
                for (size_t j = 0; j < 15; ++j) writeCollapseLaneByte(slot, j, 0x3c);
                state.mapPlaneMemory_.writeWord(32767, 0x1234, level.tiles, level.wordLayer);
                if (mode >= 7) {
                    for (int row = 1; row <= 8; ++row)
                        std::fill_n(level.wordLayer.begin() + 60 * row + 7, 16, 0);
                }
            }
            rendering::PresentationSnapshot entry{};
            entry.redPhase = 20;
            entry.hudPaletteQueue.count = static_cast<uint8_t>(std::min(slots, 2));
            entry.hudPaletteQueue.entries[0] = {245, {value, 63, 1}, {1, 1, 41}};
            const auto blue = static_cast<uint8_t>(slots == 2 ? 30 : value);
            entry.hudPaletteQueue.entries[1] = {230, {40, 20, 30}, {40, 20, blue}};
            host.presentation.restore(entry);
            replay.advanceFrameTail();

            word(static_cast<uint16_t>(state.randomSeed_));
            word(static_cast<uint16_t>(state.randomSeed_ >> 16));
            word(state.cameraShakeOffset_);
            word(state.cameraShakeTicks_);
            word(static_cast<uint16_t>(199 + state.debrisQueue_.size()));
            word(static_cast<uint16_t>(state.collapseQueue_.size()));
            for (int addr : {0x2082, 0x2083, 0x208c}) byte(state.damageLaneData_[addr]);
            byte(state.corpseRewardRoll_);
            const auto out = host.presentation.snapshot();
            byte(out.redPhase);
            byte(state.bonusRainTicks_);
            byte(out.hudPaletteQueue.count);
            word(state.nextCollapseFragmentWord_);
            for (const auto& slot : out.hudPaletteQueue.entries) byte(slot.index);
            for (const auto& slot : out.hudPaletteQueue.entries) for (auto v : slot.current) byte(v);
            for (const auto& slot : out.hudPaletteQueue.entries) for (auto v : slot.target) byte(v);
            for (size_t cell = 60; cell < 120; ++cell) byte(level.tiles[cell]);
            for (size_t cell = 60; cell < 120; ++cell) word(level.wordLayer[cell]);
            for (auto rgb : out.palette) { byte(rgb.r); byte(rgb.g); byte(rgb.b); }
            if (mode >= 6) {
                byte(state.tileSeederResult_);
                const auto& slot = state.collapseQueue_.retainedSlot(slotIndex);
                for (size_t j = 0; j < 15; ++j) byte(collapseLaneByte(slot, j));
                for (auto v : level.wordLayer) word(v);
                word(state.mapPlaneMemory_.readWord(32767, level.tiles, level.wordLayer));
            }
        }
        if (digest.value != expected[mode])
            throw std::runtime_error("HUD palette tail differs in group " + std::to_string(mode));
    }

    if (path) {
        std::ofstream output(path, std::ios::binary);
        output.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
        output.close();
        require(static_cast<bool>(output), "Cannot write HUD palette tail projection");
    }
}

void checkFlamePatterns(const resources::AssetCatalog& assets) {
    std::ifstream input("tests/gameplay/flame_patterns_original.txt");
    auto verify = [&](const char* group, int index, PatternDigest actual) {
        std::string name;
        int id;
        uint64_t expected;
        require(static_cast<bool>(input >> name >> std::dec >> id >> std::hex >> expected)
                    && name == group && id == index, "missing or reordered original flame pattern");
        if (actual.value != expected) {
            std::cerr << name << ' ' << index << ": observed " << std::hex << actual.value
                      << " expected " << expected << std::dec << '\n';
            throw std::runtime_error("original flame pattern differs");
        }
    };
    auto prepare = [](GameplayFixture& state, int count) {
        state.level_.width = 100;
        state.level_.height = 150;
        // Seed inactive bytes too, including a sentinel just beyond the 198-slot pool.
        for (int i = 0; i < 199; ++i) {
            state.flameRecords_.push_back({static_cast<uint16_t>(900 + i), 0, 0, 0, 0,
                static_cast<uint8_t>(1 + i % 4), 0x75, 4, static_cast<uint8_t>(1 + i),
                static_cast<uint16_t>(0x2100 + i)});
        }
        state.flameRecords_.setLiveSize(static_cast<size_t>(count));
    };
    auto spawn = [](diagnostics::GameplayReplay& replay, int type, int cell) {
        Bomb bomb{};
        bomb.type = static_cast<BombType>(type - 1);
        bomb.x = cell % 100;
        bomb.y = cell / 100;
        replay.spawnExplosionEffect(bomb);
    };
    for (int selector = 1; selector <= 4; ++selector) {
        PatternDigest digest;
        for (int count = 0; count <= 198; ++count) {
            Host host(assets);
            diagnostics::GameplayReplay replay(host.services());
            prepare(replay.fixture(), count);
            spawn(replay, selector, count % 2 ? 7550 : 65535);
            constexpr std::array rays{8, 12, 17, 26};
            require(replay.fixture().flameRecords_.size() == static_cast<size_t>(
                        std::min(198, count + rays[selector - 1])), "incorrect flame count after dispatch");
            digest.observe(replay.fixture(), host);
        }
        verify("capacity", selector, digest);
    }
    for (int count : {0, 175, 197, 198}) {
        Host host(assets);
        diagnostics::GameplayReplay replay(host.services());
        auto& state = replay.fixture();
        prepare(state, count);
        auto& level = state.level_;
        level.tiles.assign(15000, 0);
        level.wordLayer.assign(15000, 0);
        for (size_t cell : {7548u, 7552u}) {
            level.tiles[cell] = 0x66;
            level.wordLayer[cell] = 0x4001;
        }
        PatternDigest digest;
        constexpr std::array sequence{4, 1, 3, 2};
        for (int tick = 0; tick < 70; ++tick) {
            if (tick < 12) {
                spawn(replay, sequence[tick % 4], 7550 + tick % 3);
                digest.observe(state, host);
            }
            replay.updateFlameRecords();
            digest.observe(state, host);
            for (auto tile : level.tiles) digest.byte(tile);
            for (auto word : level.wordLayer) digest.word(word);
        }
        require(state.flameRecords_.empty(), "retirement left live flames");
        verify("overlap", count, digest);
    }
    input >> std::ws;
    require(input.eof(), "trailing original flame cases");
}

void hiddenStateEquality() {
    MapPlaneMemory first, second;
    first.beginLevel({}, {}, 64);
    second.beginLevel({}, {}, 65);
    require(first != second, "map comparison omitted retained allocation metadata");

    RetainedRecordQueue<FlameRecord> a, b;
    FlameRecord record{};
    a.push_back(record);
    b.push_back(record);
    a.pop_back();
    b.pop_back();
    b.retainedSlot(0).cell = 7;
    require(a.empty() && b.empty() && a != b, "queue comparison omitted inactive tail records");

    ActorSlots actorA, actorB;
    auto state = actorA.state();
    std::array<uint64_t, ActorStorage::capacity + 1> orders{};
    state.actors.back()[17] = 9;
    actorB.restoreForFixture(state, orders);
    require(actorA != actorB, "actor comparison omitted inactive physical records");
    state.count = 1;
    state.visualCount = 3;
    state.actors[1][1] = 2;
    orders[1] = 41;
    actorA.restoreForFixture(state, orders);
    orders[1] = 42;
    actorB.restoreForFixture(state, orders);
    require(actorA != actorB, "actor comparison omitted physical identity bindings");
}

struct FlameDigest {
    uint64_t value = 0xcbf29ce484222325ULL;
    void byte(uint8_t v) { value = (value ^ v) * 0x100000001b3ULL; }
    void word(uint16_t v) {
        byte(static_cast<uint8_t>(v));
        byte(static_cast<uint8_t>(v >> 8));
    }
};

void captureFragmentBank(const resources::AssetCatalog& assets, const char* path) {
    std::ofstream output(path, std::ios::binary);
    output.exceptions(std::ios::failbit | std::ios::badbit);
    const auto run = [&](uint16_t limit, bool flame) {
        Host host(assets);
        diagnostics::GameplayReplay replay(host.services());
        auto& state = replay.fixture();
        auto& level = state.level_;
        level.width = level.height = 16;
        level.tiles.assign(256, 0);
        level.wordLayer.assign(256, 0);
        state.mapPlaneMemory_.restoreSeparatedPlanesForFixture();
        level.tiles[72] = 0x75;
        level.tiles[73] = 0x68;
        level.tiles[74] = 0x69;
        level.wordLayer[73] = 0x4001;
        level.wordLayer[74] = 0x4002;
        auto memory = replay.damageLaneMemory();
        writeDamageLaneWord(memory, 0x2074, 0x1234);
        writeDamageLaneWord(memory, 0x2076, 1);
        writeDamageLaneWord(memory, 0x207e, limit);
        for (uint16_t i = 0; i < 1601 * 11; ++i)
            memory.write(static_cast<uint16_t>(0x209e + i), static_cast<uint8_t>(31 * i + 17));
        for (uint16_t i = 0; i < 199; ++i)
            memory.write(static_cast<uint16_t>(0x78d6 + i), static_cast<uint8_t>(5 * i + 3));
        memory.write(0x79c8, 0xa5);
        const auto sample = [&](uint8_t kind) {
            std::vector<uint8_t> bytes{kind, memory.read(0x79c8)};
            const auto bank = [&](uint16_t first, uint16_t count) {
                for (uint16_t i = 0; i < count; ++i) bytes.push_back(memory.read(static_cast<uint16_t>(first + i)));
            };
            bank(0x2074, 4);
            bank(0x207e, 2);
            bank(0x209e, 1601 * 11);
            bank(0x78d6, 199);
            bytes.insert(bytes.end(), level.tiles.begin(), level.tiles.end());
            for (const auto word : level.wordLayer) {
                bytes.push_back(static_cast<uint8_t>(word));
                bytes.push_back(static_cast<uint8_t>(word >> 8));
            }
            output.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
        };
        if (flame) {
            state.flameRecords_[0] = {72, 79, -31, 100, 0, 9, 0x75, 5, 3, 0x1234};
            replay.updateFlameRecords();
            sample(0x59);
        } else {
            const auto seed = [&](uint16_t cell, uint8_t x, uint8_t y) {
                uint8_t kind = 0x59;
                replay.queuePhysicalTileDamage(cell, x, y, true, &kind);
                sample(kind);
            };
            seed(73, 0x81, 0x7f);
            seed(73, 1, 2);
            seed(74, 0x80, 0xff);
        }
    };
    for (uint16_t limit = 0; limit <= 200; ++limit) run(limit, false);
    run(1599, false);
    run(1600, false);
    for (uint16_t limit = 0; limit < 199; ++limit) run(limit, true);
    output.close();
}

void checkFractureMotion(const resources::AssetCatalog& assets) {
    // DS:2090..2093, DS:78D2..78D5 and DS:208C at the returns from
    // 1000:45FA (flames/fragments) and 1000:5102 (collapsing sections).
    using Bytes = std::array<uint8_t, 9>;
    struct Case { const char* name; int support; Bytes expected; };
    constexpr Case cases[] = {
        {"flame", 0, {0xf1, 0xff, 0xcc, 0xdd, 0x4f, 0x33, 0xb1, 0xcd, 0x25}},
        {"fragment", 0, {15, 0, 0xcc, 0xdd, 0x80, 0xff, 5, 0, 0x25}},
        {"fall", 0, {32, 0, 16, 0, 3, 0x56, 0xfc, 0x57, 1}},
        {"supported", 152, {32, 0, 16, 0, 3, 0x56, 0xfc, 0x57, 0}},
        {"left", 154, {0xfe, 0xff, 0xff, 0xff, 3, 0x56, 0xfc, 0x57, 0}},
        {"right", 152, {2, 0, 1, 0, 3, 0x56, 0xfc, 0x57, 0}},
    };
    for (const auto& test : cases) {
        Host host(assets);
        diagnostics::GameplayReplay replay(host.services());
        auto& state = replay.fixture();
        auto& level = state.level_;
        level.width = level.height = 16;
        level.tiles.assign(256, 0);
        level.wordLayer.assign(256, 0);
        state.mapPlaneMemory_.restoreSeparatedPlanesForFixture();
        auto& ds = state.damageLaneData_;
        constexpr std::array offsets{0x2090, 0x2091, 0x2092, 0x2093, 0x78d2, 0x78d3, 0x78d4, 0x78d5, 0x208c};
        constexpr Bytes before{0xaa, 0xbb, 0xcc, 0xdd, 0x42, 0x56, 0x43, 0x57, 0x25};
        for (size_t i = 0; i < offsets.size(); ++i) ds[offsets[i]] = before[i];

        const std::string_view name = test.name;
        if (name == "flame") {
            state.flameRecords_.push_back({136, 79, -79, 100, -100, 4, 0x75, 5, 0, 0x1234});
            replay.updateFlameRecords();
            require(state.flameRecords_.size() == 1 && state.flameRecords_.front().cell == 121, "flame diagonal movement");
        } else if (name == "fragment") {
            state.debrisQueue_.push_back({136, 0xc001, -128, 1, -1, 127, 0, 0x60, 0});
            replay.updateDebrisRecords();
            require(state.debrisQueue_.size() == 1 && state.debrisQueue_.front().tileIndex == 151, "fragment diagonal movement");
        } else {
            const uint16_t last = (name == "left" || name == "right") ? 138 : 136;
            for (int i = 136; i <= last; ++i) {
                level.tiles[i] = 0x50;
                level.wordLayer[i] = 0x8001;
            }
            if (test.support) level.tiles[test.support] = 1;
            state.collapseQueue_.push_back({.startOffsetBytes = 272,
                .endOffsetBytes = static_cast<uint16_t>(last * 2), .word = 1, .flaggedWord = 0x8001,
                .forwardPhase = 3, .reversePhase = 0xfc, .argMagnitude = 7, .affectedBytes = 4});
            replay.updateCollapseRecords();
        }
        for (size_t i = 0; i < offsets.size(); ++i)
            if (ds[offsets[i]] != test.expected[i])
                throw std::runtime_error(std::string("fracture motion scratch differs: ") + test.name);
    }
}

void checkFlamePlanes(const resources::AssetCatalog& assets) {
    std::ifstream fixture("tests/gameplay/flame_planes_original.txt");
    require(fixture.good(), "missing original flame plane cases");
    std::string line;
    std::set<std::string> cases;
    size_t differences = 0, chains = 0;
    while (std::getline(fixture, line)) {
        std::istringstream input(line);
        std::string name;
        require((input >> name) && cases.insert(name).second, "missing or duplicate flame case");
        int dx, dy, tile, timer, glyph, origin;
        uint16_t cell, word;
        uint64_t expectedPlanes, expectedSlots;
        require(static_cast<bool>(input >> std::dec >> cell >> dx >> dy >> tile >> word >> timer
                                       >> glyph >> origin >> std::hex >> expectedPlanes >> expectedSlots),
                "malformed original flame case");
        require(dx >= -1 && dx <= 1 && dy >= -1 && dy <= 1, "invalid flame step");
        for (int field : {tile, timer, glyph, origin})
            require(field >= 0 && field <= 255, "invalid original flame byte");
        Host host(assets);
        diagnostics::GameplayReplay replay(host.services());
        auto& state = replay.fixture();
        auto& level = state.level_;
        auto& map = state.mapPlaneMemory_;
        level.width = 60;
        level.height = 33;
        map.beginLevel({}, {}, 1980);
        level.tiles.assign(1980, 0);
        level.wordLayer.assign(1980, 0);
        const auto target = static_cast<uint16_t>(cell + dx + level.width * dy);
        map.writeObject(cell, static_cast<uint8_t>(origin), level.tiles, level.wordLayer);
        map.writeObject(target, static_cast<uint8_t>(tile), level.tiles, level.wordLayer);
        map.writeWord(target, word, level.tiles, level.wordLayer);
        int mass = 1;
        uint16_t expectedCursor = 0;
        const bool flaggedChain = (word & 0x8000) != 0;
        if (flaggedChain) {
            ++chains;
            require(tile == 0x66 && (input >> std::dec >> mass >> expectedCursor) && mass > 0 && mass <= 255,
                    "invalid flagged flame chain");
            const bool debris = word >= 0xc000;
            auto memory = replay.damageLaneMemory();
            writeDamageLaneWord(memory, debris ? 0x207e : 0x2080, debris ? 202 : 3);
            const uint16_t start = debris ? 0x292b : 0x6620;
            for (int i = 0; i < 3 * (debris ? 11 : 15); ++i) {
                unsigned byte;
                require((input >> std::hex >> byte) && byte <= 255, "invalid flame chain bank byte");
                memory.write(static_cast<uint16_t>(start + i), static_cast<uint8_t>(byte));
            }
        }
        require((input >> std::ws).eof(), "trailing flame case data");
        auto& flames = state.flameRecords_;
        flames.push_back({cell, static_cast<int8_t>(79 * dx), static_cast<int8_t>(79 * dy),
                          static_cast<int8_t>(100 * dx), static_cast<int8_t>(100 * dy),
                          static_cast<uint8_t>(timer), static_cast<uint8_t>(glyph), 5, static_cast<uint8_t>(mass), 0x1234});
        replay.updateFlameRecords();

        // Both views include the overlapping heap bytes, not just the visible level.
        FlameDigest planes, slots;
        for (int i = 0; i < 65536; ++i) planes.byte(map.readObject(i, level.tiles, level.wordLayer));
        for (int i = 0; i < 32768; ++i) planes.word(map.readWord(i, level.tiles, level.wordLayer));
        slots.word(static_cast<uint16_t>(flames.size()));
        slots.word(static_cast<uint16_t>(state.debrisQueue_.size()));
        slots.word(static_cast<uint16_t>(state.collapseQueue_.size()));
        // Even when the last flame expires, the original retains its backing bytes.
        for (size_t i = 0; i < std::max<size_t>(1, flames.size()); ++i) {
            const auto& flame = flames.retainedSlot(i);
            for (size_t j = 0; j < 11; ++j) slots.byte(flameLaneByte(flame, j));
            slots.byte(flame.mass);
        }
        for (const auto& fragment : state.debrisQueue_)
            for (size_t j = 0; j < 11; ++j) slots.byte(debrisLaneByte(fragment, j));
        for (const auto& collapse : state.collapseQueue_)
            for (size_t j = 0; j < 15; ++j) slots.byte(collapseLaneByte(collapse, j));
        const bool cursorMatches = !flaggedChain || host.sound.requestCursor() == expectedCursor;
        if (planes.value != expectedPlanes || slots.value != expectedSlots || !cursorMatches) {
            ++differences;
            std::cerr << name << ": planes=" << (planes.value == expectedPlanes)
                      << " slots=" << (slots.value == expectedSlots) << " cursor=" << cursorMatches << '\n';
        }
    }
    require(fixture.eof() && cases.size() == 72 && chains == 40 && !differences, "original flame pass differs");
}

void checkFlameSpawners(const resources::AssetCatalog& assets) {
    std::ifstream fixture("tests/gameplay/flame_spawners_original.txt");
    require(fixture.good(), "missing original flame-to-spawner cases");
    auto first = resources::loadRawLevels("LIVELS.SCH").at(0).monsterSpawners.at(0);
    first.cooldown = 1;
    const auto row = resources::packMonsterSpawner(first);
    std::set<std::array<int, 3>> cases;
    size_t full = 0, actors = 0, impactDifferences = 0, spawnDifferences = 0;
    std::string line;
    while (std::getline(fixture, line)) {
        std::istringstream input(line);
        uint16_t tag;
        int count, tile, vx, vy, mass, phase, expectedCount;
        uint32_t expectedSeed;
        uint64_t expectedImpact, expectedFinal, expectedActors, expectedVisuals;
        require((input >> std::hex >> tag >> std::dec >> count >> tile >> vx >> vy >> mass >> phase
                       >> expectedCount >> std::hex >> expectedSeed >> expectedImpact >> expectedFinal
                       >> expectedActors >> expectedVisuals) && (input >> std::ws).eof(),
                "invalid flame-to-spawner case");
        require(tag >= 0x8000 && (count == 1 || count == 2 || count == 8) &&
                (tile == 0x66 || tile == 0x67) && mass > 0 && mass <= 255 && phase >= 0 && phase <= 255 &&
                ((vx == 2 && vy == 79) || (vx == 79 && (vy == 0 || vy == 4)) || (vx == -79 && vy == 0)) &&
                expectedCount >= 0 && expectedCount <= count && cases.insert({tag, count, tile}).second,
                "unexpected or duplicate flame-to-spawner input");
        if (count == 8) ++full;
        Host host(assets);
        diagnostics::GameplayReplay replay(host.services());
        replay.setRandomSeed(0x12345678);
        auto& state = replay.fixture();
        auto& level = state.level_;
        auto& map = state.mapPlaneMemory_;
        level.width = 60;
        level.height = 33;
        map.beginLevel({}, {}, 1980);
        level.tiles.assign(1980, 0);
        level.wordLayer.assign(1980, 0);
        for (uint8_t source = 1; source <= count; ++source) {
            level.monsterSpawners.push_back(first);
            state.spawnerStorage_.loadRecord(source, row);
            state.spawnerStates_.push_back({first.spawnBudget, first.liveAllowance, first.cooldown});
        }
        const auto sources = [&] {
            FlameDigest digest;
            for (uint8_t source = 1; source <= count; ++source) {
                const auto& bytes = state.spawnerStorage_.record(source);
                const auto& projection = state.spawnerStates_.at(source - 1);
                require(projection.remaining == bytes[9] && projection.availableSlots == bytes[10] &&
                        projection.cooldown == bytes[27], "spawner counters diverged from physical row");
                require(level.monsterSpawners.at(source - 1) == first, "changed immutable source template");
                for (auto byte : bytes) digest.byte(byte);
            }
            return digest.value;
        };
        const int dx = (vx == 79) - (vx == -79), dy = (vy == 79);
        const auto target = static_cast<uint16_t>(61 + dx + 60 * dy);
        map.writeObject(61, 0x75, level.tiles, level.wordLayer);
        map.writeObject(target, static_cast<uint8_t>(tile), level.tiles, level.wordLayer);
        map.writeWord(target, tag, level.tiles, level.wordLayer);
        state.damageLaneData_[0x661e] = static_cast<uint8_t>(phase);
        state.flameRecords_.push_back({61, static_cast<int8_t>(vx), static_cast<int8_t>(vy),
                                      static_cast<int8_t>(100 * dx), static_cast<int8_t>(100 * dy),
                                      3, 0x75, 5, static_cast<uint8_t>(mass), 0x1234});
        replay.updateFlameRecords();
        const bool impact = sources() == expectedImpact && host.sound.requestCursor() == tag;
        replay.updateMonsterSpawners();
        const auto& slots = state.actorSlots_.state();
        FlameDigest records, visuals;
        for (size_t i = 0; i < slots.count; ++i) {
            for (auto byte : slots.actors.at(i + 1)) records.byte(byte);
            for (auto byte : slots.visuals.at(i + 2)) visuals.byte(byte);
        }
        actors += slots.count;
        const bool spawned = sources() == expectedFinal && slots.count == expectedCount &&
            slots.visualCount == expectedCount + 2 && state.monsters_.size() == slots.count &&
            state.randomSeed_ == expectedSeed && records.value == expectedActors && visuals.value == expectedVisuals;
        if (!impact) ++impactDifferences;
        if (!spawned) ++spawnDifferences;
        if (!impact || !spawned)
            std::cerr << "flame tag=" << std::hex << tag << std::dec << " rows=" << count << " tile=" << tile
                      << " impact=" << impact << " spawn=" << spawned << " actors=" << +slots.count << '\n';
    }
    if (impactDifferences || spawnDifferences)
        std::cerr << "impact differences=" << impactDifferences << " spawn differences=" << spawnDifferences << '\n';
    require(fixture.eof() && cases.size() == 142 && full == 130 && actors == 1024 &&
            !impactDifferences && !spawnDifferences, "original flame-to-spawner replay differs");
}

void compareSoundTimeline(const resources::AssetCatalog& assets, const char* path, int count) {
    Host host(assets);
    host.milliseconds = 0;
    GameSession game(host.services());
    game.startClockedSound();
    std::ifstream input(path);
    int requests = 0;
    int accepted = 0;
    for (int i = 0; i < count; ++i) {
        uint32_t us, cursor, selector, interrupts, priority, offset, accumulator, gate, period;
        bool allow, active;
        if (!(input >> us >> cursor >> selector >> interrupts >> allow >> active >> priority
                    >> offset >> accumulator >> gate >> period)) {
            throw std::runtime_error(std::string("missing original sound observation in ") + path);
        }
        const std::chrono::microseconds now{us};
        require(now >= host.soundTime() && cursor <= 65535 && selector <= 255,
                "invalid original sound input");
        host.milliseconds = us / 1000;
        host.subMillisecond = now % std::chrono::milliseconds{1};
        // Selector zero marks a frame observation, never a request in these runs.
        bool granted = false;
        if (selector == 0) {
            require(cursor == 0, "unexpected cursor at frame observation");
            game.serviceSoundClock();
        } else {
            ++requests;
            granted = game.requestSoundCursor(static_cast<uint16_t>(cursor), static_cast<uint8_t>(selector));
            if (granted) ++accepted;
        }
        const auto latch = host.sound.latch();
        const auto irq = host.sound.interruptState();
        if (host.sound.clockState().interrupts != interrupts || granted != allow ||
            latch.active != active || latch.currentSelector != priority || latch.latchedOffset != offset ||
            irq.accumulator != accumulator || irq.gateTick != gate || irq.periodTicks != period) {
            throw std::runtime_error(std::string(path) + ": sound state differs at " + std::to_string(us) + " us");
        }
    }
    input >> std::ws;
    require(input.eof() && requests == 175 && accepted == 84, "original sound coverage differs");
}

void checkLevelLoading(const resources::AssetCatalog& original, const resources::AssetCatalog& json, int players) {
    Host rawHost(original), jsonHost(json);
    GameSession raw(rawHost.services()), converted(jsonHost.services());
    for (auto* game : {&raw, &converted}) {
        game->uiActions().prepareNewGame(players);
        game->setRandomSeed(0x1234abcd);
        game->initializeAssetState(false);
        game->resetLevel(0);
    }
    rawHost.flow.setInteractiveEnabled(true);
    jsonHost.flow.setInteractiveEnabled(true);
    rawHost.observe(raw);
    jsonHost.observe(converted);
    // Keep both the previous backdrop and the old map allocation live across
    // transitions, including a same-level restart and a return to a smaller map.
    for (int level : {0, 1, 2, 3, 4, 5, 5, 6, 0}) {
        raw.beginLevelForPlay(level);
        converted.beginLevelForPlay(level);
        require(rawHost.flow.intro().active && jsonHost.flow.intro().active, "missed intro boundary");
        require(rawHost.presentation.backdropBuffer().size() == 60000 &&
                rawHost.presentation.backdropBuffer() == jsonHost.presentation.backdropBuffer(),
                "JSON level load changed retained decoder input");
        require(raw.view().mapPlaneMemory_ == converted.view().mapPlaneMemory_, "JSON decoder heap differs");
        require(*raw.snapshotOwned() == *converted.snapshotOwned(), "JSON intro gameplay state differs");
        raw.finishLevelIntro();
        converted.finishLevelIntro();
        require(raw.view().damageLaneData_[0x661e] == 31 && converted.view().damageLaneData_[0x661e] == 31,
                "level setup lost the caption's final foreground ink");
        const auto before = rawHost.phases.size();
        for (int tick = 0; tick < 8; ++tick) {
            FrameControls controls{};
            controls.p1Right = tick < 5;
            controls.p2Left = players == 2 && tick < 4;
            controls.p1Jump = tick == 2;
            raw.updateWithControls(controls, 1.0f / 60.0f);
            converted.updateWithControls(controls, 1.0f / 60.0f);
            require(rawHost.canvas.pixels() == jsonHost.canvas.pixels(), "JSON level frame differs");
            require(*raw.snapshotOwned() == *converted.snapshotOwned(), "JSON level gameplay differs");
        }
        require(rawHost.phases == jsonHost.phases &&
                std::count_if(rawHost.phases.begin() + static_cast<std::ptrdiff_t>(before), rawHost.phases.end(),
                              [](const auto& phase) { return phase.starts_with("frame:"); }) == 8,
                "missing or reordered frame callbacks");
    }
}

void compareSessionAndReplay(const resources::AssetCatalog& assets, int level, int players) {
    Host liveHost(assets), replayHost(assets);
    GameSession live(liveHost.services());
    diagnostics::GameplayReplay replay(replayHost.services());
    live.uiActions().prepareNewGame(players);
    replay.uiActions().prepareNewGame(players);
    live.setRandomSeed(0x1234abcd);
    replay.setRandomSeed(0x1234abcd);
    live.resetLevel(level);
    replay.resetLevel(level);
    live.buildBackdropBuffer();
    replay.buildBackdropBuffer();
    require(*live.snapshotOwned() == replay.fixture(), "initial recovered session state differs");
    const auto initial = live.snapshotOwned();
    const auto held = live.view();
    const auto detached = replay.view();
    replay.fixture().score_ = 100;
    replay.fixture().score2_ = 200;
    replay.fixture().fireLatches_.second = true;
    replay.fixture().sharedWait_ = {17, true};
    live.restoreFixture(replay.fixture());
    replay.replaceFixture(*initial);
    require(held.score_ == 100 && held.score2_ == 200 &&
            !held.reentryFire1_ && held.reentryFire2_ &&
            held.noActivePlayerTicks_ == 17 && held.levelRestartPromoted_ &&
            detached.score_ == initial->score_ && !detached.reentryFire2_,
            "held views must follow their own fixture across replacement");
    live.restoreFixture(*initial);
    for (const auto player : std::array<uint8_t, 2>{1, 2}) {
        replay.setFireLatch(player, true);
        require(*initial != replay.fixture(), "fixture equality omitted a player fire latch");
        replay.setFireLatch(player, false);
        require(*initial == replay.fixture(), "released fire latch changed another fixture field");
    }

    replay.fixture().player_.x += 32;
    replay.fixture().level_.tiles[0] ^= 1;
    replay.fixture().damageLaneData_[100] ^= 1;
    require(live.view().player_.x == initial->player_.x &&
            live.view().level_.tiles == initial->level_.tiles &&
            live.view().damageLaneData_ == initial->damageLaneData_,
            "detached diagnostic writes reached the live state");
    replay.replaceFixture(*initial);

    liveHost.observe(live);
    replayHost.observe(replay);
    for (int tick = 0; tick < 180; ++tick) {
        const auto copies = live.fixtureCopyCounts();
        FrameControls controls{};
        controls.p1Right = tick < 50;
        controls.p1Left = tick >= 80 && tick < 110;
        controls.p1Jump = tick % 31 == 0;
        controls.p2Left = players == 2 && tick < 40;
        controls.p2Right = players == 2 && tick >= 70 && tick < 110;
        controls.p2Jump = players == 2 && tick % 37 == 0;
        if (tick % 29 == 0) {
            live.setFireLatch(1, true);
            replay.setFireLatch(1, true);
            const auto state = live.view();
            live.fireAtPlayer(1, static_cast<int>(state.player_.x), static_cast<int>(state.player_.y));
            replay.fireAtPlayer(1, static_cast<int>(state.player_.x), static_cast<int>(state.player_.y));
        }
        live.updateWithControls(controls, 1.0f / 60.0f);
        replay.updateWithControls(controls, 1.0f / 60.0f);
        require(live.fixtureCopyCounts().snapshots == copies.snapshots &&
                live.fixtureCopyCounts().restores == copies.restores,
                "live input, tick, callbacks or rendering copied a diagnostic fixture");
        require(*live.snapshotOwned() == replay.fixture(), "complete live/replay state or RNG differs");
        require(liveHost.phases == replayHost.phases, "callback phase ordering or observations differ");
        require(liveHost.canvas.pixels() == replayHost.canvas.pixels(), "rendered live/replay pixels differ");
        if (tick == 90) {
            live.beginLevelForPlay(level);
            replay.beginLevelForPlay(level);
            require(*live.snapshotOwned() == replay.fixture(), "reload changed map ownership, callbacks or RNG");
        }
    }
}

void checkLevelIntroSound(const resources::AssetCatalog& assets) {
    // 1000:2C04..2C12 followed by actual INT1C calls, with initial period 1.
    // Inclusive last IRQ for each cursor, including the terminal stop.
    struct Run { int lastIrq, cursor, gate, period; };
    constexpr Run runs[]{
        {1, 121, 1, 1}, {6, 122, 4, 5}, {7, 123, 1, 1},
        {9, 124, 2, 2}, {10, 125, 1, 1}, {12, 126, 2, 2},
        {13, 127, 1, 1}, {24, 128, 11, 11}, {28, 129, 2, 4}, {29, 130, 2, 1}
    };
    for (int players : {1, 2}) {
        Host host(assets);
        GameSession game(host.services());
        game.initializeAssetState(false);
        host.flow.setInteractiveEnabled(true);
        game.uiActions().prepareNewGame(players);
        game.startClockedSound();
        host.sound.setRequestAttemptCounting(true);
        game.beginLevelForPlay(0);
        const auto initial = host.sound.latch();
        require(host.flow.intro().active && host.sound.requestAttemptCount() == 1 &&
                host.sound.requestCursor() == 120 && host.sound.requestSelector() == 11 &&
                initial.active && initial.currentSelector == 11 && initial.latchedOffset == 120,
                "level intro omitted the original priority-11 request");
        if (players == 1) game.finishLevelIntro(); // Early acknowledgement must not cut off the cue.
        int irq = 0;
        for (const auto& run : runs) {
            int accumulator = 0;
            while (irq < run.lastIrq) {
                ++irq;
                host.milliseconds += 55;
                game.serviceSoundClock();
                const auto latch = host.sound.latch();
                const auto timing = host.sound.interruptState();
                require(host.sound.clockState().interrupts == static_cast<uint64_t>(irq) &&
                        latch.active == (irq < 29) && latch.currentSelector == 11 &&
                        latch.latchedOffset == run.cursor && timing.accumulator == accumulator &&
                        timing.gateTick == run.gate && timing.periodTicks == run.period,
                        "level intro bank step or gate differs from original INT1C");
                if (irq == 17)
                    require(!game.requestSoundCursor(0xea74, 3), "early effect displaced the intro");
                ++accumulator;
            }
        }
        require(game.requestSoundCursor(0xea74, 3), "finished intro still owns the latch");
        if (players == 2) game.finishLevelIntro();
        game.beginLevelForPlay(1);
        require(host.sound.requestAttemptCount() == 4 && host.sound.latch().currentSelector == 11 &&
                host.sound.latch().latchedOffset == 120, "next level did not request the cue again");
    }
}

void checkCalibratedSession(const resources::AssetCatalog& assets) {
    Host host(assets);
    GameSession game(host.services());
    game.initializeAssetState(false);
    game.resetLevel(0, false);
    game.uiActions().prepareNewGame(1);
    host.flow.setInteractiveEnabled(true);
    host.milliseconds = 0xfffffff0u;
    // Distinct pacing words expose accidental fallback to the 16/2 profile.
    constexpr core::StartupCalibration calibration{{82,17,3},{3,30,69}};
    game.startFrameClock(calibration);
    const auto clock = game.snapshotOwned()->frameClock_;
    require(!host.clockReads && clock.previous == calibration.previous && clock.delay == 17 && clock.step == 3,
            "calibrated gameplay clock was replaced by a fresh host read");
    bool running = true;
    for (bool italian : {true,false}) {
        host.ui.setItalian(italian);
        host.ui.beginMainMenu(host.milliseconds);
        const uint32_t text = host.milliseconds + ui::kMainMenuFadeDurationMs;
        const auto done = text + static_cast<uint32_t>(ui::mainMenuStepCount(italian)) * 82u;
        require(host.ui.mainMenuProgress(text + 81).steps == 1 && host.ui.mainMenuProgress(text + 82).steps == 2 &&
                !host.ui.mainMenuProgress(done - 1).waitingForKey && host.ui.mainMenuProgress(done).waitingForKey,
                "calibrated menu timing or rollover differs");
        game.beginLevelForPlay(0);
        const uint32_t count = italian ? 31 : 25;
        const uint32_t end = host.milliseconds + count * 82;
        const auto& intro = host.flow.intro();
        require(intro.typingSteps(host.milliseconds + 81) == 1 && intro.typingSteps(host.milliseconds + 82) == 2 &&
                intro.typingSteps(end - 1) == count && !host.flow.introWaitingForKey(end - 1) &&
                host.flow.introWaitingForKey(end), "calibrated intro or last delay differs");
        host.milliseconds = end - 1;
        game.onUiKey(ui::Key::Return, running);
        require(intro.active && intro.typingSkipped, "last intro delay leaked a choice");
        game.onUiKey(ui::Key::Return, running);
        require(intro.active && !host.flow.introWaitingForKey(host.milliseconds),
                "second key acknowledged before the final poll");
        host.milliseconds = end;
        game.onUiKey(ui::Key::Return, running);
        require(!intro.active && game.snapshotOwned()->frameClock_.previous.hundredth == 69,
                "skyline replaced the startup hundredths byte");
        host.milliseconds = 0xfffffff0u;
    }
    game.beginLevelOutro();
    const auto lines = game.levelOutroLines();
    const auto schedule = game.levelOutroSchedule();
    require(lines.front().stepsAt(81) == 1 && lines.front().stepsAt(82) == 2 &&
            schedule.front().end == 500 + lines.front().stepCount() * 82,
            "result rendering and schedule disagree");
    std::vector<uint32_t> boundaries;
    host.resultTyping = [&](size_t, uint32_t, uint32_t at) { boundaries.push_back(at); };
    game.updateLevelOutro(host.milliseconds + 581);
    require(boundaries == std::vector<uint32_t>{500}, "early result text advance");
    game.updateLevelOutro(host.milliseconds + 582);
    require(boundaries == std::vector<uint32_t>{500,582}, "late result text advance");
}

void checkHudDestructionSample(const resources::AssetCatalog& assets) {
    // Controlled 7966..799A inputs, not a claim that play can exceed the cell total.
    struct Sample { int level; uint16_t credits; int expected; };
    constexpr Sample samples[]{
        {0, 34, 51}, {0, 67, 101}, {0, 169, 0}, {3, 1827, 163}, {6, 693, 209},
    };
    for (const auto& sample : samples) {
        Host host(assets);
        GameSession game(host.services());
        game.uiActions().prepareNewGame(1);
        game.resetLevel(sample.level);
        const auto state = game.snapshotOwned();
        state->logicTick_ = 28;
        state->destroyed_ = sample.credits;
        // The DOS denominator is the header word, not a recount of the decoded map.
        ++state->level_.startingDestructibleTiles;
        game.restoreFixture(*state);
        game.updateWithControls({}, 0);
        require(host.presentation.hudDestructionPercent() == 0, "HUD sampled destruction before tick 30");
        game.updateWithControls({}, 0);
        require(host.presentation.hudDestructionPercent() == sample.expected,
                "HUD destruction sample differs from DOS at tick 30");
    }
}

void checkFrameClock(const resources::AssetCatalog& assets) {
    // Measured DOS GetTime inputs and 7963/79DF outputs from the two-player
    // recording. A clean HUD lets us inspect even the four elapsed writes
    // that the original route immediately replaced with digit addresses.
    struct Measurement {
        uint16_t frame;
        core::DosClockSample time;
        uint16_t elapsed;
        uint16_t delay;
    };
    constexpr Measurement samples[]{
        {30, {56, 29, 81}, 27515, 14},
        {60, {56, 34, 81}, 500, 12},
        {90, {56, 39, 70}, 489, 10},
        {120, {56, 44, 53}, 483, 8},
        {150, {56, 49, 31}, 478, 6},
        {180, {56, 54, 9}, 478, 4},
        {210, {56, 58, 70}, 461, 2},
        {240, {57, 3, 70}, 500, 0},
        {270, {57, 9, 30}, 560, 0},
        {300, {57, 16, 17}, 687, 0},
        {330, {57, 22, 98}, 681, 0},
        {360, {57, 29, 79}, 681, 0},
        {390, {57, 50, 33}, 31106, 0},
        {420, {57, 55, 6}, 473, 0},
        {450, {57, 59, 78}, 472, 0},
        {480, {58, 4, 56}, 478, 0},
        {510, {58, 9, 34}, 478, 0},
        {540, {58, 14, 17}, 483, 0},
        {570, {58, 19, 88}, 571, 0},
    };
    Host host(assets);
    GameSession game(host.services());
    game.uiActions().prepareNewGame(2);
    host.now = {0, 0, 46};
    game.startFrameClock();
    const auto clockState = [&] { return game.snapshotOwned()->frameClock_; };
    uint16_t cursor = 0;
    host.present = [&] { cursor = host.sound.requestCursor(); };
    const auto skyline = [&](int level, uint32_t seed, uint32_t finalSeed,
                             core::DosClockSample baseline, uint16_t delay) {
        game.resetLevel(level);
        game.setRandomSeed(seed);
        game.buildBackdropBuffer();
        const auto view = game.view();
        require(view.randomSeed_ == finalSeed && clockState().previous == baseline &&
                clockState().delay == delay, "skyline lost prior hundredth, delay or last building");
        host.sound.writeSharedCursor(0x55aa);
        game.updateWithControls({}, 0);
        require(clockState().previous == baseline, "ordinary frame advanced DOS clock");
    };
    skyline(0, 0xface338f, 0xb6e3eec9, {106, 31, 46}, 16);
    int reads = 1;
    const auto advance = [&](uint32_t previousTick) {
        const auto state = game.snapshotOwned();
        state->logicTick_ = previousTick;
        game.restoreFixture(*state);
        host.sound.writeSharedCursor(0xa55a);
        cursor = 0;
        game.updateWithControls({}, 0);
    };
    for (const auto& sample : samples) {
        if (sample.frame == 390) skyline(1, 0x0a5effba, 0x653e314c, {128, 66, 79}, 0);
        host.now = sample.time;
        advance(sample.frame - 1u);
        const auto clock = clockState();
        ++reads;
        require(host.clockReads == reads && cursor == sample.elapsed && clock.delay == sample.delay &&
                clock.previous == sample.time, "original elapsed word, clock gate or adaptive delay differs");
    }

    host.now = {58, 21, 7};
    host.ui.setPaused(true);
    advance(0xffff);
    require(host.clockReads == reads && game.view().logicTick_ == 0xffff, "pause consumed clock input");
    host.ui.setPaused(false);
    advance(0xffff);
    require(host.clockReads == reads + 1 && cursor == 119 && clockState().delay == 2,
            "wrapped zero frame did not sample and increase delay");
    advance(0x1000d);
    require(host.clockReads == reads + 1 && cursor == 0xa55a, "off-cycle frame sampled the clock");
    const auto state = game.snapshotOwned();
    state->playerDead_ = true;
    state->lives_ = 0;
    state->reentryTimer_ = 1;
    game.restoreFixture(*state);
    game.updateWithControls({}, 0);
    require(game.view().lives_ == -1 && clockState().delay == 8,
            "player elimination did not add the independent six-unit delay");
}

void checkEndAcknowledgement(const resources::AssetCatalog& assets, ui::EndReason reason) {
    Host host(assets);
    GameSession game(host.services());
    game.initializeAssetState(false);
    game.resetLevel(0, false);
    game.uiActions().prepareNewGame(1);
    host.flow.setInteractiveEnabled(true);
    host.ui.setItalian(true);
    host.records.replaceRecords(std::vector<resources::Record>(7)); // Zero qualifies at equality.
    game.startFrameClock({{82, 16, 2}, {}});
    constexpr uint32_t start = UINT32_MAX - 100;
    host.milliseconds = start;
    game.beginEndRun(reason);
    const bool victory = reason == ui::EndReason::CompletedGame;
    const auto page = victory ? ui::MenuPage::CompletedGame : ui::MenuPage::GameOver;
    const auto draw = [&](uint32_t elapsed) {
        host.milliseconds = start + elapsed;
        const auto view = game.menuRenderView();
        require(view.page == page && view.endTextElapsed == elapsed, "wrong timed end page");
        host.renderer.drawMenu(view);
    };
    draw(0);
    const auto initial = host.canvas.pixels();
    draw(81);
    require(initial == host.canvas.pixels(), "end text rendered on the old 81 ms cadence");
    draw(82);
    require(initial != host.canvas.pixels(), "first ending glyph did not appear at 82 ms");
    const auto duration = (victory ? 67u : 35u) * 82u;
    draw(duration - 1);
    bool running = true;
    game.onUiKey(ui::Key::One, running);
    require(running && host.ui.snapshot().page == page && !host.records.hasPendingRecord(),
            "last typing delay leaked a choice to record entry");
    host.milliseconds = start + duration;
    game.onUiKey(ui::Key::One, running);
    require(running && host.ui.snapshot().page == ui::MenuPage::NameEntry &&
            host.records.hasPendingRecord() && host.records.pending().name.empty() &&
            host.flow.endTextElapsed(host.milliseconds) == 0u, "acknowledgement did not start prompt typing");
}

void writeMenuFrame(Host& host, const rendering::MenuView& view, std::ofstream& output) {
    host.renderer.drawMenu(view);
    writeCanvasFrame(host, output);
}

void checkTitleReturn(Host& host, GameSession& game, const std::filesystem::path& out,
                      const std::string& tag, bool italian, uint32_t seed) {
    const auto back = host.milliseconds;
    require(!host.flow.endTextElapsed(back) && !host.flow.intro().active,
            "acknowledgement entered gameplay or retained page text");
    const auto render = [&](const std::string& part, uint32_t lead, uint32_t interval, uint32_t count) {
        std::ofstream output(out / (tag + "-" + part + ".rgb"), std::ios::binary);
        output.exceptions(std::ios::failbit | std::ios::badbit);
        for (uint32_t i = 0; i < count; ++i) {
            host.milliseconds = back + lead + i * interval;
            const auto view = game.menuRenderView();
            const bool ready = part == "title" && i + 1 == count;
            require(host.ui.snapshot().menu && view.page == ui::MenuPage::Main && view.italian == italian &&
                    host.ui.mainMenuProgress(host.milliseconds).waitingForKey == ready,
                    "acknowledgement skipped the title or dispatched another command");
            writeMenuFrame(host, view, output);
            require(game.view().randomSeed_ == seed, "return to title advanced RNG");
        }
        output.close();
    };
    render("fade", 0, 22, 64);
    render("title", 1408, 81, italian ? 159 : 156);
}

void checkGameOverReturn(const resources::AssetCatalog& assets, const std::filesystem::path& out) {
    using ui::Key;
    require(std::filesystem::create_directory(out), "Game Over return output already exists");
    Host host(assets);
    GameSession game(host.services());
    game.initializeAssetState(false);
    game.resetLevel(0, false);
    host.records.replaceRecords(assets.initialRecords());
    host.flow.setInteractiveEnabled(true);
    host.ui.setMenu(true);
    host.milliseconds = UINT32_MAX - 20000;
    game.startFrameClock({{81, 16, 2}, {}});
    game.setRandomSeed(992018743u);
    host.ui.beginMainMenu(host.milliseconds);
    bool running = true;
    const auto visit = [&](const std::string& tag, Key choice, Key ack, bool italian, bool skip,
                           uint32_t introSeed, uint32_t playSeed, uint32_t endSeed) {
        require(host.ui.mainMenuProgress(host.milliseconds).waitingForKey, "player choice before title wait");
        game.onUiKey(choice, running);
        const auto start = host.milliseconds;
        const auto& intro = host.flow.intro();
        std::ofstream caption(out / (tag + "-intro.rgb"), std::ios::binary);
        caption.exceptions(std::ios::failbit | std::ios::badbit);
        const uint32_t count = italian ? 31u : 25u;
        for (uint32_t i = 0; i <= count; ++i) {
            host.milliseconds = start + i * 81;
            require(running && !host.ui.snapshot().menu && intro.active && intro.levelIndex == 0 &&
                    game.view().playerCount_ == (choice == Key::One ? 1 : 2) &&
                    intro.waitingForKey(host.milliseconds) == (i == count) && game.view().randomSeed_ == introSeed,
                    "new game, intro delay or pattern draws differ");
            host.renderer.drawLevelIntro(intro.pattern, intro.caption, intro.typingSteps(host.milliseconds));
            writeCanvasFrame(host, caption);
        }
        caption.close();
        // These captures have no further draws before Escape. The intervening
        // live gameplay updates are not replayed by this presentation check.
        game.onUiKey(Key::Return, running);
        require(!host.flow.intro().active && game.view().randomSeed_ == playSeed,
                "level initialization did not inherit the caption RNG");
        game.onUiKey(Key::Escape, running);
        const auto over = host.milliseconds;
        std::ofstream output(out / (tag + "-over.rgb"), std::ios::binary);
        output.exceptions(std::ios::failbit | std::ios::badbit);
        const uint32_t steps = skip ? 11u : (italian ? 35u : 30u);
        for (uint32_t i = 0; i <= steps; ++i) {
            host.milliseconds = over + i * 81;
            const uint32_t omitted = !skip || i < 5 ? 0u : (i < 11 ? 9u : 19u);
            const auto view = game.menuRenderView();
            require(running && host.ui.snapshot().menu && view.page == ui::MenuPage::GameOver &&
                    view.endTextElapsed == (i + omitted) * 81 && game.view().randomSeed_ == endSeed &&
                    host.flow.endTextTyping(host.milliseconds) == (i < steps), "Game Over timing or RNG differs");
            writeMenuFrame(host, view, output);
            if (skip && (i == 4 || i == 10)) {
                ++host.milliseconds;
                game.onUiKey(i == 4 ? Key::Escape : Key::Return, running);
            }
        }
        output.close();
        game.onUiKey(ack, running);
        require(running && !host.records.hasPendingRecord(), "unexpected exit or prompt after Game Over");
        checkTitleReturn(host, game, out, tag, italian, endSeed);
    };
    host.milliseconds += 20000;
    visit("solo", Key::One, Key::Return, true, false, 3372974543u, 4256001801u, 2790343009u);
    game.onUiKey(Key::L, running);
    host.milliseconds += 20000;
    visit("duo", Key::Two, Key::Escape, false, false, 2858571961u, 3061158723u, 466934363u);
    visit("skip", Key::One, Key::One, false, true, 2396737139u, 3036544205u, 3093098149u);
}

void checkRecordsTyping(const resources::AssetCatalog& assets, const std::filesystem::path& out) {
    using ui::Key;
    using ui::MenuPage;
    require(std::filesystem::create_directory(out), "record sequence output already exists");
    Host host(assets);
    GameSession game(host.services());
    game.initializeAssetState(false);
    game.resetLevel(0, false);
    host.records.replaceRecords(assets.initialRecords());
    host.flow.setInteractiveEnabled(true);
    host.ui.setMenu(true);
    host.milliseconds = UINT32_MAX - 20000;
    game.startFrameClock({{81, 16, 2}, {}});
    game.setRandomSeed(691142948u);
    host.ui.beginMainMenu(host.milliseconds);
    bool running = true;
    const auto visit = [&](const std::string& tag, bool italian, Key ack, uint32_t seed, bool skip) {
        const auto start = host.milliseconds;
        require(host.ui.mainMenuProgress(start).waitingForKey, "records entered before title wait");
        game.onUiKey(Key::R, running);
        std::ofstream records(out / (tag + "-records.rgb"), std::ios::binary);
        records.exceptions(std::ios::failbit | std::ios::badbit);
        // The DOS skips zero the remaining 17 delays of two separate lines.
        const uint32_t steps = skip ? 149u : 183u;
        for (uint32_t i = 0; i <= steps; ++i) {
            host.milliseconds = start + i * 81;
            const auto view = game.menuRenderView();
            const uint32_t omitted = !skip ? 0u : (i < 5 ? 0u : (i < 34 ? 17u : 34u));
            require(running && host.ui.snapshot().menu && view.page == MenuPage::Records &&
                    view.italian == italian && view.endTextElapsed == (i + omitted) * 81 &&
                    host.flow.endTextTyping(host.milliseconds) == (i < steps),
                    "record line delay or final wait differs");
            writeMenuFrame(host, view, records);
            require(game.view().randomSeed_ == seed, "record entry or redraw consumed unexpected RNG");
            if (skip && (i == 4 || i == 33)) {
                ++host.milliseconds;
                game.onUiKey(i == 4 ? Key::Escape : Key::Return, running);
                host.milliseconds += 79;
                require(game.menuRenderView().endTextElapsed == (i + omitted) * 81 + 80,
                        "record line skip ignored the pending delay");
            }
        }
        records.close();
        game.onUiKey(ack, running);
        require(running, "record acknowledgement exited the game");
        checkTitleReturn(host, game, out, tag, italian, seed);
    };
    host.milliseconds += 20000;
    visit("it", true, Key::Return, 3949224476u, false);
    game.onUiKey(Key::L, running);
    host.milliseconds += 20000;
    visit("en", false, Key::Escape, 3156472852u, false);
    visit("skip", false, Key::One, 864065292u, true);
}

void checkInformation(const resources::AssetCatalog& assets, const std::filesystem::path& out) {
    using ui::InformationScreen;
    using ui::Key;
    using ui::MenuPage;
    struct Capture {
        const char* file;
        uint32_t steps;
        uint32_t rng;
    };
    require(std::filesystem::create_directory(out), "information output already exists");
    Host host(assets);
    GameSession game(host.services());
    game.initializeAssetState(false);
    game.resetLevel(0, false);
    host.flow.setInteractiveEnabled(true);
    host.ui.setMenu(true);
    host.milliseconds = UINT32_MAX - 20000;
    game.startFrameClock({{81, 16, 2}, {}});
    // One observed DOS Randomize before the initial title; never reseed between pages.
    game.setRandomSeed(102236426u);
    host.ui.beginMainMenu(host.milliseconds);
    bool running = true;
    const auto settleTitle = [&] {
        require(running && host.ui.snapshot().menu && host.ui.snapshot().page == MenuPage::Main &&
                !host.ui.snapshot().information && !host.flow.endTextElapsed(host.milliseconds) &&
                !host.ui.mainMenuProgress(host.milliseconds).waitingForKey, "missing title restart");
        host.milliseconds += 20000;
        require(host.ui.mainMenuProgress(host.milliseconds).waitingForKey, "title did not finish");
    };
    const auto visit = [&](Key choice, bool italian, Capture first, Capture second) {
        const auto page = choice == Key::Z ? MenuPage::Instructions : MenuPage::Info;
        game.onUiKey(choice, running);
        auto screen = InformationScreen::First;
        for (const auto& test : {first, second}) {
            const auto start = host.milliseconds;
            std::ofstream output(out / test.file, std::ios::binary);
            output.exceptions(std::ios::failbit | std::ios::badbit);
            for (uint32_t i = 0; i <= test.steps; ++i) {
                host.milliseconds = start + i * 81;
                const auto view = game.menuRenderView();
                require(running && host.ui.snapshot().menu && view.page == page && view.italian == italian &&
                        view.information == screen && view.endTextElapsed == i * 81 &&
                        host.flow.endTextTyping(host.milliseconds) == (i < test.steps),
                        "typed page, language or wait boundary differs");
                writeMenuFrame(host, view, output);
                require(game.view().randomSeed_ == test.rng, "page RNG or redraw differs");
            }
            output.close();
            game.onUiKey(Key::Return, running);
            screen = InformationScreen::Second;
        }
        settleTitle();
    };
    settleTitle();
    visit(Key::I, true, {"0-i-0.rgb", 356, 1993681218u}, {"0-i-1.rgb", 324, 1178999418u});
    visit(Key::Z, true, {"0-z-0.rgb", 498, 213365938u}, {"0-z-1.rgb", 566, 2216351722u});
    game.onUiKey(Key::L, running);
    settleTitle();
    visit(Key::I, false, {"1-i-0.rgb", 348, 1803838498u}, {"1-i-1.rgb", 276, 4205656410u});
    visit(Key::Z, false, {"1-z-0.rgb", 485, 3849467794u}, {"1-z-1.rgb", 507, 4015275722u});
}

void checkEndText(const resources::AssetCatalog& assets, const std::filesystem::path& out) {
    // At 1B23 only the RNG seed and language vary between the zero-score captures.
    struct Replay {
        const char* file;
        uint32_t before;
        uint32_t after;
        bool italian;
        bool skip;
    };
    constexpr std::array captures{
        Replay{"it.rgb", 2875940510u, 1920830550u, true, false},
        Replay{"en.rgb", 4013598320u, 3127305704u, false, false},
        Replay{"skip.rgb", 1626702471u, 3972315423u, true, true}
    };
    require(std::filesystem::create_directory(out), "end text output already exists");
    for (const auto& test : captures) {
        Host host(assets);
        GameSession game(host.services());
        game.initializeAssetState(false);
        game.resetLevel(0, false);
        game.uiActions().prepareNewGame(1);
        host.flow.setInteractiveEnabled(true);
        host.ui.setItalian(test.italian);
        resources::Record cutoff{};
        cutoff.score = 1;
        host.records.replaceRecords(std::vector<resources::Record>(7, cutoff));
        constexpr uint32_t start = UINT32_MAX - 100;
        host.milliseconds = start;
        game.startFrameClock({{81, 16, 2}, {}});
        game.setRandomSeed(test.before);
        bool running = true;
        game.onUiKey(ui::Key::Escape, running);
        require(game.view().randomSeed_ == test.after, "wrong ending pattern draw count");
        std::ofstream output(out / test.file, std::ios::binary);
        output.exceptions(std::ios::failbit | std::ios::badbit);
        const uint32_t steps = (test.skip ? 5u : 14u) + (test.italian ? 21u : 16u);
        for (uint32_t i = 0; i <= steps; ++i) {
            host.milliseconds = start + i * 81;
            const auto view = game.menuRenderView();
            require(view.page == ui::MenuPage::GameOver && view.endTextElapsed == (i +
                    (test.skip && i >= 5 ? 9u : 0u)) * 81, "Game Over line timing differs");
            writeMenuFrame(host, view, output);
            if (test.skip && i == 4) {
                ++host.milliseconds;
                game.onUiKey(ui::Key::Return, running);
                host.milliseconds = start + 405 - 1;
                require(game.menuRenderView().endTextElapsed == 404u, "mid-delay key changed the frame early");
            }
        }
        output.close();
        require(game.view().randomSeed_ == test.after, "redraw changed the ending RNG");
        game.onUiKey(ui::Key::Return, running);
        require(running && host.ui.snapshot().page == ui::MenuPage::Main &&
                !host.flow.endTextElapsed(host.milliseconds), "end-page acknowledgement failed");
    }
}

void checkRecordPrompt(const resources::AssetCatalog& assets, const std::filesystem::path& out) {
    using ui::Key;
    struct Capture {
        const char* name;
        uint32_t before;
        std::array<uint32_t, 2> after;
        uint16_t delay;
        bool skip;
    };
    constexpr std::array captures{
        Capture{"it", 1822206929u, {3207468329u, 4008960897u}, 82, false},
        Capture{"en", 1376245914u, {1669885650u, 264441354u}, 81, true}
    };
    require(std::filesystem::create_directory(out), "record prompt output already exists");
    for (const auto& test : captures) {
        const auto dir = out / test.name;
        require(std::filesystem::create_directory(dir), "prompt case already exists");
        const auto saved = dir / "records.dat";
        std::ofstream output(dir / "frames.rgb", std::ios::binary);
        output.exceptions(std::ios::failbit | std::ios::badbit);
        Host host(assets);
        GameSession game(host.services());
        game.initializeAssetState(false);
        game.resetLevel(0, false);
        game.uiActions().prepareNewGame(1);
        host.flow.setInteractiveEnabled(true);
        host.ui.setItalian(!test.skip);
        host.records.setPath(saved.string());
        host.records.replaceRecords(resources::loadRawRecords("tests/fixtures/record_entry_negative-cutoff-fixture.dat"));
        game.startFrameClock({{test.delay, 16, 2}, {}});
        bool running = true;
        host.milliseconds = UINT32_MAX - 4500;
        game.onUiKey(Key::Escape, running);
        host.milliseconds += 4000;
        // Seed only at the first 1854. Player 2 must inherit the RNG after Player 1.
        game.setRandomSeed(test.before);
        host.sound.setRequestAttemptCounting(true);
        const auto press = [&](Key key, uint64_t count, uint16_t cursor, uint8_t selector) {
            host.sound.clearRequestAttemptCount();
            game.onUiKey(key, running);
            require(running && host.sound.requestAttemptCount() == count, "record sound count differs");
            if (count) require(host.sound.requestCursor() == cursor && host.sound.requestSelector() == selector,
                               "record sound pair differs");
        };
        press(Key::Return, 1, 0x78, 11);
        for (size_t p = 0; p < test.after.size(); ++p) {
            const auto start = host.milliseconds;
            const bool skip = test.skip && p == 0;
            const uint32_t steps = skip ? 80u : 91u;
            for (uint32_t i = 0; i <= steps; ++i) {
                host.milliseconds = start + i * test.delay;
                const auto view = game.menuRenderView();
                const auto scheduled = i + (skip && i >= 5 ? 11u : 0u);
                require(view.page == ui::MenuPage::NameEntry && view.pendingPlayer == p + 1 &&
                        view.pendingName.empty() && view.endTextElapsed == scheduled * test.delay &&
                        host.flow.endTextTyping(host.milliseconds) == (i < steps), "record prompt timing differs");
                writeMenuFrame(host, view, output);
                if (skip && i == 4) {
                    ++host.milliseconds;
                    press(Key::X, 0, 0, 0);
                    host.milliseconds = start + 5u * test.delay - 1;
                    require(game.menuRenderView().endTextElapsed == 5u * test.delay - 1,
                            "record skip ended the active delay early");
                }
            }
            const auto edit = [&](Key key, std::string_view expected, uint8_t selector) {
                press(key, selector ? 1u : 0u, 0, selector);
                const auto view = game.menuRenderView();
                require(view.page == ui::MenuPage::NameEntry && view.pendingName == expected &&
                        !view.endTextElapsed, "record edit or key consumption differs");
                writeMenuFrame(host, view, output);
            };
            if (p == 0) {
                edit(Key::Escape, "", 0);
                edit(Key::One, "", 0);
                edit(Key::A, "a", 2);
                edit(Key::Space, "a ", 3);
                edit(Key::B, "a b", 4);
                edit(Key::Backspace, "a ", 0);
                edit(Key::C, "a c", 4);
            } else {
                edit(Key::Z, "z", 2);
            }
            require(game.view().randomSeed_ == test.after[p], "record pattern RNG differs");
            if (p == 0) {
                // Commit followed immediately by the second prompt request.
                press(Key::Return, 2, 0x78, 11);
                std::filesystem::copy_file(saved, dir / "first.dat");
            } else {
                press(Key::Return, 1, 8, 11);
            }
        }
        output.close();
        const auto title = host.ui.mainMenuProgress(host.milliseconds);
        require(host.ui.snapshot().page == ui::MenuPage::Main && !host.records.hasPendingRecord() &&
                !title.waitingForKey && title.steps == 0 && !host.flow.endTextElapsed(host.milliseconds),
                "second commit did not start the animated title");
    }
}
}

int main(int argc, char** argv) {
    static_assert(detail::clampI16(-32769) == -32768 && detail::clampI16(-32768) == -32768);
    static_assert(detail::clampI16(-1) == -1 && detail::clampI16(0) == 0 && detail::clampI16(1) == 1);
    static_assert(detail::clampI16(32767) == 32767 && detail::clampI16(32768) == 32767);
    static_assert(!std::is_copy_constructible_v<GameSession>);
    static_assert(!std::is_move_constructible_v<GameSession>);
    static_assert(!std::is_copy_assignable_v<GameSession>);
    static_assert(!std::is_move_assignable_v<GameSession>);
    static_assert(!std::is_copy_constructible_v<diagnostics::GameplayReplay>);
    static_assert(!std::is_move_constructible_v<diagnostics::GameplayReplay>);
    static_assert(!std::is_convertible_v<GameSession*, detail::GameplayOperations*>);
    static_assert(!std::is_convertible_v<diagnostics::GameplayReplay*, detail::GameplayOperations*>);
    static_assert(!std::is_constructible_v<GameplayView, GameplayFixture&&>);
    static_assert(std::is_same_v<decltype(GameplayView::score_), const uint32_t&>);
    static_assert(std::is_const_v<std::remove_reference_t<decltype(GameplayView::monsters_)>>);
    static_assert(std::is_const_v<std::remove_reference_t<decltype(GameplayView::actorSlots_)>>);
    static_assert(std::is_const_v<std::remove_reference_t<decltype(GameplayView::mapPlaneMemory_)>>);
    if (argc == 2 && std::string_view(argv[1]) == "--flame-patterns") {
        checkFlamePatterns(resources::AssetCatalog::load(resources::AssetFormat::Original));
        std::cout << "flame_patterns=ok capacities=796 overlapping_passes=280 natural_gameplay=0\n";
        return 0;
    }
    hiddenStateEquality();
    const auto assets = resources::AssetCatalog::load(resources::AssetFormat::Original);
    if ((argc == 2 || argc == 3) && std::string_view(argv[1]) == "--actor-contact-step") {
        checkLevel4FlyerContacts(assets);
        checkActorContactStep(assets, argc == 3 ? argv[2] : nullptr);
        return 0;
    }
    if ((argc == 2 || argc == 3) && std::string_view(argv[1]) == "--actor-targets") {
        checkBossTargetWriteback(assets);
        checkActorTargets(assets, argc == 3 ? argv[2] : nullptr);
        return 0;
    }
    if ((argc == 2 || argc == 3) && std::string_view(argv[1]) == "--monster-contacts") {
        checkMonsterContacts(assets, argc == 3 ? argv[2] : nullptr);
        return 0;
    }
    if ((argc == 2 || argc == 3) && std::string_view(argv[1]) == "--reward-contacts") {
        checkRewardContacts(assets, argc == 3 ? argv[2] : nullptr);
        return 0;
    }
    if ((argc == 2 || argc == 3) && (std::string_view(argv[1]) == "--reward-frames" ||
                                    std::string_view(argv[1]) == "--player-write-order")) {
        checkRewardFrames(assets, argc == 3 ? argv[2] : nullptr, std::string_view(argv[1]) == "--player-write-order");
        return 0;
    }
    if ((argc == 2 || argc == 3) && std::string_view(argv[1]) == "--gran-actors") {
        checkGranActors(assets, argc == 3 ? argv[2] : nullptr);
        return 0;
    }
    if (argc == 2 && std::string_view(argv[1]) == "--level-loading") {
        const auto json = resources::AssetCatalog::load(resources::AssetFormat::Json);
        for (int players : {1, 2}) checkLevelLoading(assets, json, players);
        std::cout << "level_loading=ok levels=7 loads=18 frames=144 natural_route=0\n";
        return 0;
    }
    if ((argc == 2 || argc == 3) && std::string_view(argv[1]) == "--hud-palette-tail") {
        checkHudPaletteTail(assets, argc == 3 ? argv[2] : nullptr);
        std::cout << "hud_palette_tail=ok cases=2304 natural_gameplay=0\n";
        return 0;
    }
    if (argc == 3 && std::string_view(argv[1]) == "--game-over-return") {
        checkGameOverReturn(assets, argv[2]);
        return 0;
    }
    if (argc == 3 && std::string_view(argv[1]) == "--records-typing") {
        checkRecordsTyping(assets, argv[2]);
        return 0;
    }
    if (argc == 3 && std::string_view(argv[1]) == "--information") {
        checkInformation(assets, argv[2]);
        return 0;
    }
    if (argc == 3 && std::string_view(argv[1]) == "--end-text") {
        checkEndText(assets, argv[2]);
        return 0;
    }
    if (argc == 3 && std::string_view(argv[1]) == "--record-prompt") {
        checkRecordPrompt(assets, argv[2]);
        return 0;
    }
    if (argc == 3 && std::string_view(argv[1]) == "--fragment-bank") {
        captureFragmentBank(assets, argv[2]);
        return 0;
    }
    if (argc == 2 && std::string_view(argv[1]) == "--fracture-motion") {
        checkFractureMotion(assets);
        std::cout << "fracture_motion=ok cases=6 natural_gameplay=0\n";
        return 0;
    }
    if (argc == 2 && std::string_view(argv[1]) == "--flame-planes") {
        checkFlamePlanes(assets);
        std::cout << "flame_physical_planes=ok cases=72 flagged_chains=40 natural_gameplay=0\n";
        return 0;
    }
    if (argc == 2 && std::string_view(argv[1]) == "--flame-spawners") {
        checkFlameSpawners(assets);
        std::cout << "flame_spawners=ok cases=142 full_bank_tags=130 actors=1024 natural_gameplay=0\n";
        return 0;
    }
    require(argc == 1, "unexpected gameplay API test argument");
    checkPlayerContacts();
    checkSharedReentryWait();
    compareSoundTimeline(assets, "tests/fixtures/sound_timeline/video.txt", 189);
    compareSoundTimeline(assets, "tests/fixtures/sound_timeline/timing.txt", 196);
    compareSessionAndReplay(assets, 0, 1);
    compareSessionAndReplay(assets, 1, 2);
    compareSessionAndReplay(assets, 6, 1);
    checkLevelIntroSound(assets);
    checkHudDestructionSample(assets);
    checkFrameClock(assets);
    checkCalibratedSession(assets);
    checkEndAcknowledgement(assets, ui::EndReason::GameOver);
    checkEndAcknowledgement(assets, ui::EndReason::CompletedGame);
    std::cout << "gameplay_owned_fixture_api=ok complete_state_ticks=540 inactive_tails=1 rng=1 phase_order=1 live_fixture_copies=0\n";
}
