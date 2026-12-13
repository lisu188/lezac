#pragma once

#include "resources/binary.hpp"

#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <span>
#include <stdexcept>
#include <vector>

namespace lezac::resources {

// 1000:08A5 reads two counted tables. The JSON preservation chunks are
// unrelated to the record boundaries; decode only after joining them.
class GranLayout {
public:
    using Actor = std::array<uint8_t, 38>;
    using Link = std::array<uint8_t, 16>;

    struct Visual {
        uint8_t sprite;
        int16_t dx;
        int16_t dy;

        bool operator==(const Visual&) const = default;
    };

    static constexpr bool hasLevel7Shape(std::span<const uint8_t> bytes) noexcept {
        constexpr size_t actors = 7;
        constexpr size_t links = 6;
        constexpr size_t linkCountAt = 1 + actors * (Actor{}.size() + 1 + 4);
        constexpr size_t fileSize = linkCountAt + 1 + links * Link{}.size();
        return bytes.size() == fileSize && bytes.front() == actors && bytes[linkCountAt] == links;
    }

    explicit GranLayout(const std::vector<uint8_t>& bytes) {
        size_t at = 0;
        actors_ = getFixedRecords<Actor{}.size()>(bytes, at);
        if (actors_.empty()) throw std::invalid_argument("Empty GRAN actor group");

        // Sprite IDs and signed offsets are separate arrays in visual order.
        const auto sprites = getBytes(bytes, at, actors_.size());
        visuals_.reserve(sprites.size());
        for (const auto sprite : sprites) {
            const auto dx = std::bit_cast<int16_t>(getU16(bytes, at));
            const auto dy = std::bit_cast<int16_t>(getU16(bytes, at));
            visuals_.push_back({sprite, dx, dy});
        }
        links_ = getFixedRecords<Link{}.size()>(bytes, at);
        if (at != bytes.size()) throw std::invalid_argument("Trailing GRAN group data");

        std::vector<bool> seen(visuals_.size());
        for (const auto& actor : actors_) {
            const auto visual = actor[1];
            if (visual >= seen.size() || seen[visual])
                throw std::invalid_argument("GRAN visual permutation differs");
            seen[visual] = true;
        }
    }

    size_t actorCount() const noexcept { return actors_.size(); }
    size_t linkCount() const noexcept { return links_.size(); }
    const Actor& actor(size_t index) const { return actors_.at(index); }
    const Visual& visual(size_t index) const { return visuals_.at(index); }
    const Link& link(size_t index) const { return links_.at(index); }

private:
    std::vector<Actor> actors_;
    std::vector<Visual> visuals_;
    std::vector<Link> links_;
};

} // namespace lezac::resources
