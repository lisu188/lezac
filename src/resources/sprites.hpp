#pragma once

#include "resources/types.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace lezac::resources {

// File order is zero-based. The DOS actor table uses these same descriptors
// at indices 1..N and addresses only the packed pixels, never the SPR headers.
class SpriteAtlas {
public:
    using Descriptor = std::array<uint8_t, 4>;

    explicit SpriteAtlas(std::span<const Sprite> sprites = {});

    [[nodiscard]] std::size_t size() const noexcept { return descriptors_.size(); }
    [[nodiscard]] Descriptor descriptor(std::size_t index) const { return descriptors_.at(index); }
    [[nodiscard]] uint8_t height(std::size_t index) const { return descriptors_.at(index)[1]; }
    [[nodiscard]] std::span<const uint8_t> pixels() const & noexcept { return pixels_; }
    std::span<const uint8_t> pixels() const && = delete;
    [[nodiscard]] uint16_t blankOffset() const noexcept { return blank_; }

private:
    std::vector<Descriptor> descriptors_;
    std::vector<uint8_t> pixels_;
    uint16_t blank_ = 0;
};

SpriteBank loadSprites(const std::string& path);
SpriteBank loadRawSprites(const std::string& path);

}
