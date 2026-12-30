#include "gameplay/actor_slots.hpp"

#include <algorithm>
#include <array>
#include <iostream>
#include <span>
#include <stdexcept>
#include <vector>

using lezac::gameplay::ActorAnimation;
using lezac::gameplay::ActorSlots;
using lezac::gameplay::ActorStorage;

namespace {
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

template<class Exception, class Action>
void rejects(Action action) {
    try { action(); }
    catch (const Exception&) { return; }
    throw std::runtime_error("actor slot invalid input was accepted");
}

ActorAnimation animation(const std::array<uint8_t, 7>& bytes) {
    return {bytes[0], bytes[1], bytes[2], bytes[3], bytes[4], bytes[5], static_cast<int8_t>(bytes[6])};
}

void playerVisuals() {
    ActorSlots slots;
    slots.resetForLevel({16,16,0,0});
    const auto word = [](auto& row, size_t offset, uint16_t value) {
        row[offset] = static_cast<uint8_t>(value); row[offset + 1] = static_cast<uint8_t>(value >> 8);
    };
    for (size_t index = 0; index < 2; ++index) {
        const auto retained = slots.state();
        auto expected = retained;
        auto check = [&] {
            require(slots.state().visuals == expected.visuals, "player visual write touched another field or row");
            require(slots.state().actors == retained.actors && slots.state().links == retained.links &&
                slots.state().count == retained.count && slots.state().visualCount == retained.visualCount &&
                slots.state().success == retained.success, "player visual write touched unrelated storage");
        };
        auto& row = expected.visuals[index];
        slots.setPlayerPosition(index,65535,32768);
        word(row,0,65535); word(row,2,32768); check();
        slots.setPlayerSpriteOffset(index,{7,9,0x35,0xa7});
        row[6]=0x35; row[7]=0xa7; check();
        slots.reducePlayerDimensions(index); row[4]=row[5]=1; check();
        slots.setPlayerSpriteOffset(index,{16,16,0x79,0x13});
        row[6]=0x79; row[7]=0x13; check();
        slots.setPlayerDescriptor(index,{12,15,0x81,0x23});
        row[4]=12; row[5]=15; row[6]=0x81; row[7]=0x23; check();
        slots.setPlayerY(index,65535); word(row,2,65535); check();
        slots.hidePlayer(index); word(row,0,10000); check();
    }
    const auto retained = slots.state();
    for (size_t index : {size_t{2}, size_t(-1)}) {
        rejects<std::out_of_range>([&] { slots.setPlayerPosition(index,1,2); });
        rejects<std::out_of_range>([&] { slots.setPlayerY(index,1); });
        rejects<std::out_of_range>([&] { slots.hidePlayer(index); });
        rejects<std::out_of_range>([&] { slots.setPlayerSpriteOffset(index,{1,2,3,4}); });
        rejects<std::out_of_range>([&] { slots.setPlayerDescriptor(index,{1,2,3,4}); });
        rejects<std::out_of_range>([&] { slots.reducePlayerDimensions(index); });
        require(slots.state().visuals == retained.visuals && slots.state().actors == retained.actors,
            "invalid player index changed storage before rejection");
    }
}

void playerHealth() {
    ActorSlots slots;
    auto state = slots.state();
    for (size_t slot = 0; slot < state.actors.size(); ++slot)
        for (size_t byte = 0; byte < state.actors[slot].size(); ++byte)
            state.actors[slot][byte] = static_cast<uint8_t>(slot * 31 + byte * 17);
    state.actors[0][1] = 1;
    slots.restoreForFixture(state, {});
    for (int health = 0; health < 256; ++health) {
        auto expected = state;
        expected.actors[0][36] = static_cast<uint8_t>(health);
        slots.setPlayer2Health(static_cast<uint8_t>(health));
        require(slots.state().actors == expected.actors && slots.state().visuals == expected.visuals &&
            slots.state().links == expected.links && slots.state().count == expected.count &&
            slots.state().visualCount == expected.visualCount && slots.state().success == expected.success,
            "player health write cleared another field or actor");
    }
    slots.setPlayer2Health(41);
    slots.resetForLevel({16,16,0,0});
    require(slots.state().actors[0][36] == 41, "level reset refilled reserved player health");
    require(slots.append(1,{10,12,5,1,0,0,184,100},{16,16,0,0}), "health compaction probe did not allocate");
    require(slots.retire(1) && slots.state().actors[0][36] == 41, "nonplayer retirement changed reserved player health");
}

void actorWriteback() {
    ActorSlots slots;
    ActorStorage::State expected;
    expected.count = 2;
    expected.visualCount = 4;
    expected.actors[0][1] = 1;
    auto& actor = expected.actors[1];
    actor.fill(0xa5);
    actor[1] = 3;
    expected.actors[2].fill(0x5a);
    expected.actors[2][1] = 2;
    auto& image = expected.visuals[3];
    image = {0, 0, 0, 0, 2, 5, 0xaa, 0xbb};
    expected.links[0][15] = 1;
    expected.links[1].fill(0xcc);
    slots.restoreForFixture(expected, {0, 17, 91});

    lezac::gameplay::TransientActor effect;
    effect.kind = 11;
    effect.timer = 14;
    effect.x = -257;
    effect.y = 0x4567;
    effect.vx8 = -32768;
    effect.vy8 = 32767;
    effect.fracX = 0x14;
    effect.fracY = 0xed;
    effect.hotspotY = 11;
    effect.animation = {78, 69, 79, 0, 2, 2, -1};
    const ActorSlots::Descriptor sprite{16, 16, 0x35, 0xa7};
    slots.writeTransient(17, effect, false, sprite);
    actor[0] = 11;
    actor[2] = 14;
    const std::array<uint8_t, 8> motion{0, 0x80, 0xff, 0x7f, 0x14, 0, 0xed, 0};
    std::copy(motion.begin(), motion.end(), actor.begin() + 6);
    const std::array<uint8_t, 9> playback{11, 5, 78, 69, 79, 0, 2, 2, 0xff};
    std::copy(playback.begin(), playback.end(), actor.begin() + 20);
    image = {0xff, 0xfe, 0x67, 0x45, 2, 5, 0xaa, 0xbb};
    require(slots.state() == expected, "transient write changed retained bytes or used the wrong visual");

    slots.writeTransient(17, effect, true, sprite);
    image[6] = 0x35;
    image[7] = 0xa7;
    require(slots.state() == expected, "animation advance replaced dimensions or hotspot");
    slots.setSpriteDescriptor(17, sprite);
    image[4] = image[5] = 16;
    actor[20] = 0;
    require(slots.state() == expected, "descriptor install did not refresh dimensions and hotspot");

    slots.writeLinkMotion(1, 7, -2, 0x3210);
    auto& link = expected.links[1];
    link[6] = 7;
    link[11] = 0xfe;
    link[12] = 0xff;
    link[13] = 0x10;
    link[14] = 0x32;
    require(slots.state() == expected, "link motion corrupted adjacent bytes");
}

void granLinkCompaction() {
    // Reduced to links 2 and 3 and the four relevant visuals at Level 7 tick 23678.
    ActorSlots::State initial{};
    initial.count = 4;
    initial.visualCount = 6;
    initial.actors[1][1] = 3;
    initial.actors[2][1] = 4;
    initial.actors[3][1] = 2;
    initial.actors[4][1] = 5;
    initial.visuals[3] = {0x34, 0x03, 0x44, 0x01}; // 820,324
    initial.visuals[5] = {0x39, 0x03, 0x3b, 0x01}; // 825,315
    initial.links[0].fill(0xa5);
    initial.links[0][15] = 2;
    initial.links[1] = {3, 5, 18, 92, 113, 0, 9, 39, 0, 15, 0, 0, 0, 0, 0, 12};
    initial.links[2] = {3, 2, 3, 255, 1, 7, 98, 0xf4, 0xff, 10, 0, 0, 0, 0, 0, 7};
    initial.links[7].fill(0xcc);
    ActorSlots slots;
    slots.restoreForFixture(initial, {0, 10, 11, 12, 13});
    auto links = slots.loadedGranLinks();
    require(links.size() == 2, "GRAN header or unused links were loaded");
    slots.advanceGranLinks(links);
    require(links[0].outX == 612 && links[0].outY == 444 && links[1].phase == 101,
            "wrong GRAN motion before compaction");
    require(slots.retire(11) && slots.retire(12), "GRAN double retirement failed");
    slots.writeTransient(13, {.x = 826, .y = 314}, false, {});

    const auto compacted = slots.state();
    const auto cached = links;
    rejects<std::invalid_argument>([&] { slots.advanceGranLinks(std::span{links}.first(1)); });
    require(slots.state() == compacted && links == cached, "partial GRAN update changed state");

    slots.advanceGranLinks(links);
    require(links[0].targetVisual == 2 && links[0].selfVisual == 3 &&
            links[0].outX == 594 && links[0].outY == 462, "spring ignored rebased rows");
    require(links[1].phase == 104 && links[1].outX == 808 && links[1].outY == 328,
            "orbit ignored rebased target");
    require(slots.loadedGranLinks() == links, "rebased GRAN motion was not written back");

    // Separate checkpoint: tick 23800 retires the last popup, leaving row 2 intact.
    auto last = slots.state();
    last.count = 1;
    last.visualCount = 3;
    last.visuals[2] = {0xa1, 0x03, 0xed, 0x00}; // 929,237
    last.links[1][1] = 2;
    last.links[2][6] = 83;
    slots.restoreForFixture(last, {0, 14});
    links = slots.loadedGranLinks();
    require(slots.retire(14) && slots.state().visualCount == 2, "GRAN visual tail still active");
    slots.advanceGranLinks(links);
    require(links[0].selfVisual == 2 && links[0].outX == 702 && links[0].outY == 282,
            "spring did not read the retained visual");
    require(links[1].phase == 86 && links[1].outX == 917 && links[1].outY == 241,
            "orbit did not advance after the last retirement");
    require(slots.loadedGranLinks() == links && slots.state().links[0] == initial.links[0] &&
            slots.state().links[7] == initial.links[7], "GRAN update corrupted physical storage");
}

void run() {
    playerVisuals();
    playerHealth();
    actorWriteback();
    granLinkCompaction();
    ActorSlots slots;
    auto seed = slots.state();
    std::array<std::array<uint8_t, 7>, ActorStorage::capacity + 1> retained{};
    for (size_t slot = 1; slot < retained.size(); ++slot) {
        for (size_t byte = 0; byte < 7; ++byte) retained[slot][byte] = static_cast<uint8_t>(slot * 17 + byte * 31);
        std::copy(retained[slot].begin(), retained[slot].end(), seed.actors[slot].begin() + 29);
    }
    slots.restoreForFixture(seed, {});
    const ActorSlots::Descriptor descriptor{{8, 16, 42, 0}};
    const ActorSlots::Construction input{10, 12, 5, 69, 0, -128, 184, 100};
    std::vector<uint64_t> live;
    uint64_t next = 1;
    size_t appended = 0, retired = 0, resets = 0, backupWrites = 0;
    auto check = [&] {
        require(slots.count() == live.size(), "actor slot count mismatch");
        require(slots.find(0) == 0, "zero identity resolved");
        for (size_t index = 0; index < live.size(); ++index) {
            require(slots.order(index + 1) == live[index] && slots.find(live[index]) == index + 1,
                "stable actor identity compaction mismatch");
            require(slots.animationBackup(live[index]).packed() == retained[index + 1],
                "physical backup inheritance mismatch");
        }
        for (size_t slot = 1; slot < retained.size(); ++slot) {
            require(std::equal(retained[slot].begin(), retained[slot].end(), slots.state().actors[slot].begin() + 29),
                "inactive backup bytes changed");
        }
    };
    for (size_t operation = 0; operation < 1800; ++operation) {
        if (operation && operation % 97 == 0) {
            slots.resetForLevel(descriptor);
            live.clear();
            ++resets;
        } else if (!live.empty() && operation % 7 == 0) {
            const size_t index = (operation * 13) % live.size();
            require(slots.retire(live[index]), "live actor retirement failed");
            for (size_t slot = index + 1; slot < live.size(); ++slot) retained[slot] = retained[slot + 1];
            live.erase(live.begin() + static_cast<std::ptrdiff_t>(index));
            ++retired;
        } else if (!live.empty() && operation % 11 == 0) {
            const size_t index = (operation * 19) % live.size();
            std::array<uint8_t, 7> value{};
            for (size_t byte = 0; byte < value.size(); ++byte) value[byte] = static_cast<uint8_t>(operation + byte * 23);
            slots.setAnimationBackup(live[index], animation(value));
            retained[index + 1] = value;
            ++backupWrites;
        } else {
            const auto before = slots.state();
            const bool allocated = slots.append(next, input, descriptor);
            require(allocated == (live.size() < ActorStorage::capacity), "actor slot capacity mismatch");
            if (allocated) { live.push_back(next++); ++appended; }
            else require(slots.state().actors == before.actors && slots.state().visuals == before.visuals,
                "failed allocation changed physical payload");
        }
        check();
    }
    rejects<std::invalid_argument>([&] { slots.append(0, input, descriptor); });
    require(!live.empty(), "empty final slot contract fixture");
    rejects<std::invalid_argument>([&] { slots.append(live.front(), input, descriptor); });
    rejects<std::out_of_range>([&] { slots.order(0); });
    rejects<std::out_of_range>([&] { slots.order(slots.count() + 1); });
    rejects<std::out_of_range>([&] { slots.animationBackup(next + 100); });
    rejects<std::out_of_range>([&] { slots.setAnimationBackup(0, {}); });
    require(!slots.retire(0) && !slots.retire(next + 100), "unknown identity retired");
    const auto beforeInvalid = slots.state();
    std::array<uint64_t, ActorStorage::capacity + 1> orders{};
    for (size_t index = 0; index < live.size(); ++index) orders[index + 1] = live[index];
    auto malformed = beforeInvalid;
    malformed.count = 255;
    rejects<std::invalid_argument>([&] { slots.restoreForFixture(malformed, orders); });
    auto invalidOrders = orders;
    invalidOrders[1] = 0;
    rejects<std::invalid_argument>([&] { slots.restoreForFixture(beforeInvalid, invalidOrders); });
    invalidOrders = orders;
    invalidOrders[0] = 123;
    rejects<std::invalid_argument>([&] { slots.restoreForFixture(beforeInvalid, invalidOrders); });
    invalidOrders = orders;
    invalidOrders[2] = invalidOrders[1];
    rejects<std::invalid_argument>([&] { slots.restoreForFixture(beforeInvalid, invalidOrders); });
    ActorSlots empty;
    std::array<uint64_t, ActorStorage::capacity + 1> inactiveOrders{};
    inactiveOrders[1] = 123;
    rejects<std::invalid_argument>([&] { empty.restoreForFixture(empty.state(), inactiveOrders); });
    malformed = beforeInvalid;
    malformed.visualCount = 0;
    rejects<std::invalid_argument>([&] { slots.restoreForFixture(malformed, orders); });
    require(slots.state().actors == beforeInvalid.actors && slots.state().visualCount == beforeInvalid.visualCount,
        "invalid restoration changed physical state");
    check();
    ActorSlots intro;
    intro.resetForLevel(descriptor);
    intro.resetHudDestinations();
    require(intro.append(1, input, descriptor) && intro.append(2, input, descriptor),
            "expected two live actors at the level boundary");
    intro.setSharedResult(0xdd05);
    auto frozen = intro.state();
    frozen.count = 0;
    intro.beginLevelIntro();
    require(intro.state() == frozen && !intro.find(1) && !intro.find(2),
            "level intro lost retained rows or live identities survived");
    rejects<std::logic_error>([&] { intro.append(3, input, descriptor); });
    require(intro.state() == frozen, "premature allocation changed intro storage");
    intro.resetForLevel(descriptor);
    require(intro.state().visualCount == 2 && intro.append(1, input, descriptor) &&
            intro.actor(1)[1] == 2, "first new actor did not reuse the initial visual row");
    std::cout << "actor_slots=ok operations=1800 appended=" << appended << " retired=" << retired
              << " resets=" << resets << " backup_writes=" << backupWrites
              << " capacity=30 invalid_count_255=rejected compiled_binding=1 production_app=0 whole_game_claim=0\n";
}
} // namespace

int main() {
    try { run(); return 0; }
    catch (const std::exception& error) { std::cerr << "fatal: " << error.what() << '\n'; return 1; }
}
