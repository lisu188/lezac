#include "gameplay/monster_spawn_parameters.hpp"
#include "gameplay/monster_spawners.hpp"
#include "resources/levels.hpp"

#include <iostream>
#include <stdexcept>

using Storage = lezac::gameplay::MonsterSpawnerStorage;

void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

void checkSpawnParameters() {
    using Parameters = lezac::gameplay::MonsterSpawnParameters;
    using Row = lezac::resources::MonsterSpawner;
    using lezac::core::TurboRandom;

    // Level 5, tick 12526. The original creates all three actors before
    // steering. These seeds stop at 1000:7BC6, not at the end of the tick.
    TurboRandom random{0x441c1592};
    const Row walker{
        .param0Base = 240, .param0Range = 61, .param1Range = 1, .param2Range = 1,
        .randomBase = 5, .randomRange = 2,
    };
    Row flyer{
        .param0Base = 10, .param0Range = 8, .param1Base = 240, .param1Range = 261,
        .param2Base = 60, .param2Range = 51, .randomBase = 2, .randomRange = 3,
    };
    require(Parameters::draw(walker, random) == Parameters{260, 0, 0, 7} &&
            random.seed() == 0xa785a20e, "walker spawn differs");
    require(Parameters::draw(flyer, random) == Parameters{13, 240, 63, 3} &&
            random.seed() == 0x62d65cca, "first flyer spawn differs");
    flyer.param0Range = 6;
    require(Parameters::draw(flyer, random) == Parameters{11, 457, 86, 4} &&
            random.seed() == 0x3d6301c6, "second flyer spawn differs");

    // Controlled original routine inputs, not additional campaign events.
    const Row fixed{.param0Base = 65535, .param1Base = 65534, .randomBase = 255};
    random.setSeed(0x12345678);
    require(Parameters::draw(fixed, random) == Parameters{65535, 65534, 0, 256} &&
            random.seed() == 0xf25cf394, "zero span dropped a draw or truncated health");

    const Row wrapping{
        .param0Base = 65535, .param0Range = 65535, .param1Base = 65534, .param1Range = 257,
        .param2Base = 65535, .param2Range = 128, .randomBase = 255, .randomRange = 255,
    };
    random.setSeed(0x77777777);
    require(Parameters::draw(wrapping, random) == Parameters{25253, 67, 39, 211} &&
            random.seed() == 0xc50eb223, "spawn field widths differ");
}

int main() {
    try {
        checkSpawnParameters();
        Storage::State initial{};
        for (size_t source = 0; source < initial.size(); ++source)
            for (size_t byte = 0; byte < initial[source].size(); ++byte)
                initial[source][byte] = static_cast<uint8_t>(source * 31 + byte * 17 + 13);
        for (size_t byte = 0; byte < 30; ++byte)
            for (unsigned value = 0; value < 256; ++value) {
                auto row = initial[1];
                row[byte] = static_cast<uint8_t>(value);
                require(lezac::resources::packMonsterSpawner(lezac::resources::parseMonsterSpawner(row)) == row,
                        "spawner codec lost a byte");
            }
        Storage storage;
        for (uint8_t source = 0; source < 9; ++source)
            for (unsigned value = 0; value < 256; ++value) {
                auto before = initial;
                before[source][10] = static_cast<uint8_t>(value);
                storage.restoreForFixture(before);
                require(storage.release(source) == (source != 0), "spawner release gate differs");
                if (source) ++before[source][10];
                require(storage.state() == before, "spawner release changed an unowned byte");
            }
        for (uint8_t source = 1; source < 9; ++source)
            for (unsigned cooldown = 0; cooldown < 256; ++cooldown)
                for (uint8_t enabled = 0; enabled < 3; ++enabled)
                    for (uint8_t budget = 0; budget < 2; ++budget)
                        for (uint8_t available = 0; available < 2; ++available) {
                            auto before = initial;
                            auto& row = before[source];
                            row[8] = enabled; row[9] = budget; row[10] = available;
                            row[27] = static_cast<uint8_t>(cooldown);
                            storage.restoreForFixture(before);
                            --row[27];
                            const bool ready = !row[27] && available && budget && enabled == 1;
                            if (ready) row[27] = row[28];
                            require(storage.tick(source) == ready, "spawner readiness differs");
                            require(storage.state() == before, "spawner tick changed an unowned byte");
                            if (ready) {
                                storage.consume(source);
                                --row[9]; --row[10];
                                require(storage.state() == before, "spawner consumption changed an unowned byte");
                            }
                        }
        for (const uint8_t source : {uint8_t{9}, uint8_t{255}}) {
            size_t rejected = 0;
            try { storage.record(source); } catch (const std::out_of_range&) { ++rejected; }
            try { storage.loadRecord(source, initial[0]); } catch (const std::out_of_range&) { ++rejected; }
            try { storage.release(source); } catch (const std::out_of_range&) { ++rejected; }
            try { storage.tick(source); } catch (const std::out_of_range&) { ++rejected; }
            try { storage.consume(source); } catch (const std::out_of_range&) { ++rejected; }
            require(rejected == 5, "invalid spawner source accepted");
        }
        std::cout << "spawner_storage=ok roundtrips=7680 releases=2304 ticks=24576 invalid_sources=10\n";
    } catch (const std::exception& error) {
        std::cerr << "spawner_storage=failed " << error.what() << '\n';
        return 1;
    }
}
