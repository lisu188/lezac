#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>
#include <stdexcept>

namespace lezac::gameplay {

struct SpawnerState {
    int remaining = 0;
    int availableSlots = 0;
    // Live countdown byte (original record +0x1B). MUST stay uint8_t: the
    // original decrements it before any gate (1000:7A9B `dec es:[di+0x1b]`),
    // so a shipped 0 wraps to 255 and the first spawn lands 256 ticks in
    // (capture: cd=0xE5 at frame 28, first walker at frame 257, 1458/1458
    // byte transitions fit the dec-then-reload model).
    uint8_t cooldown = 0;

    bool operator==(const SpawnerState&) const = default;
};

class MonsterSpawnerStorage {
public:
    bool operator==(const MonsterSpawnerStorage&) const = default;
    using Record = std::array<uint8_t, 30>;
    // DS:74A8 is the dummy row; shipped source references select rows 1..8.
    using State = std::array<Record, 9>;

    [[nodiscard]] static constexpr SpawnerState counters(const Record& row) noexcept {
        return {row[9], row[10], row[27]};
    }

    // The first loaded row shares DS:74C6..74D4 with the extra collapse slot.
    // An unbound replay still owns those bytes through its retained collapse bank.
    class DamageView {
        static constexpr uint16_t first = 0x74c6;
        static constexpr size_t stride = Record{}.size();
        std::span<Record> rows_;
        std::span<SpawnerState> states_;

    public:
        DamageView() = default;
        DamageView(MonsterSpawnerStorage& storage, std::span<SpawnerState> states) : states_(states) {
            if (states.size() >= storage.state_.size()) throw std::out_of_range("monster spawner count");
            rows_ = std::span{storage.state_}.subspan(1, states.size());
        }

        [[nodiscard]] std::optional<uint8_t> read(uint16_t address) const noexcept {
            const auto offset = static_cast<uint16_t>(address - first);
            if (offset >= rows_.size() * stride) return std::nullopt;
            return rows_[offset / stride][offset % stride];
        }

        [[nodiscard]] bool write(uint16_t address, uint8_t byte) const noexcept {
            const auto offset = static_cast<uint16_t>(address - first);
            if (offset >= rows_.size() * stride) return false;
            auto& row = rows_[offset / stride];
            row[offset % stride] = byte;
            states_[offset / stride] = counters(row);
            return true;
        }
    };

    const State& state() const { return state_; }

    const Record& record(uint8_t source) const {
        if (source >= state_.size()) throw std::out_of_range("monster spawner source");
        return state_[source];
    }

    void loadRecord(uint8_t source, const Record& row) {
        if (source == 0 || source >= state_.size()) throw std::out_of_range("monster spawner source");
        state_[source] = row;
    }

    bool release(uint8_t source) {
        if (source == 0) return false;
        if (source >= state_.size()) throw std::out_of_range("monster spawner source");
        auto& available = state_[source][10];
        available = static_cast<uint8_t>(available + 1u);
        return true;
    }

    bool tick(uint8_t source) {
        if (source == 0 || source >= state_.size()) throw std::out_of_range("monster spawner source");
        auto& row = state_[source];
        row[27] = static_cast<uint8_t>(row[27] - 1u);
        if (row[27] || !row[10] || !row[9] || row[8] != 1) return false;
        row[27] = row[28];
        return true;
    }

    void consume(uint8_t source) {
        if (source == 0 || source >= state_.size()) throw std::out_of_range("monster spawner source");
        --state_[source][9];
        --state_[source][10];
    }

    void restoreForFixture(const State& state) { state_ = state; }

private:
    State state_{};
};

} // namespace lezac::gameplay
