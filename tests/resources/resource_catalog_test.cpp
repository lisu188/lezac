#include "resources/asset_catalog.hpp"

#include <algorithm>
#include <iostream>
#include <stdexcept>
#include <type_traits>
#include <utility>

using namespace lezac::resources;

static_assert(std::is_same_v<decltype(std::declval<AssetCatalog&>().levels()),
                             const std::vector<Level>&>);
static_assert(std::is_same_v<decltype(std::declval<AssetCatalog&>().sounds()),
                             const SoundBank&>);
static_assert(std::is_same_v<decltype(std::declval<AssetCatalog&>().gran()),
                             const GranBank&>);
template <typename T>
concept BorrowsGran = requires { std::declval<T>().gran(); };
static_assert(BorrowsGran<const AssetCatalog&> && !BorrowsGran<AssetCatalog&&>);
static_assert(std::is_same_v<decltype(std::declval<AssetCatalog&>().palette()),
                             const Palette&>);

int main() {
    const auto raw = AssetCatalog::load(AssetFormat::Original);
    const auto json = AssetCatalog::load(AssetFormat::Json);
    auto require = [](bool condition) {
        if (!condition) throw std::runtime_error("asset catalog mismatch");
    };
    require(raw.levels().size() == 7 && json.levels().size() == 7);
    require(raw.background().width == 320 && raw.background().height == 200);
    require(raw.background().pixels == json.background().pixels);
    require(raw.tiles().count == 132 && raw.tiles().pixels == json.tiles().pixels);
    for (size_t i = 0; i < 256; ++i) {
        const auto a = raw.palette()[i], b = json.palette()[i];
        const auto c = raw.backgroundPalette()[i], d = json.backgroundPalette()[i];
        require(a.r == b.r && a.g == b.g && a.b == b.b);
        require(c.r == d.r && c.g == d.g && c.b == d.b);
    }
    auto spritesEqual = [&](const SpriteBank& a, const SpriteBank& b) {
        require(a.sprites.size() == b.sprites.size());
        for (size_t i = 0; i < a.sprites.size(); ++i) {
            require(a.sprites[i].width == b.sprites[i].width &&
                    a.sprites[i].height == b.sprites[i].height &&
                    a.sprites[i].pixels == b.sprites[i].pixels);
        }
    };
    spritesEqual(raw.sprites(), json.sprites());
    spritesEqual(raw.altSprites(), json.altSprites());
    spritesEqual(raw.fontSprites(), json.fontSprites());
    const auto checkAtlas = [&](const SpriteBank& bank, const SpriteAtlas& atlas, std::size_t payload) {
        require(bank.sprites.size() == atlas.size() && atlas.pixels().size() == payload + 1);
        std::size_t offset = 0;
        for (std::size_t i = 0; i < atlas.size(); ++i) {
            const auto& sprite = bank.sprites[i];
            const auto d = atlas.descriptor(i);
            require(d[0] == sprite.width && d[1] == sprite.height && atlas.height(i) == sprite.height);
            require((d[2] | (std::size_t{d[3]} << 8)) == offset);
            require(offset <= payload && sprite.pixels.size() <= payload - offset);
            require(std::ranges::equal(sprite.pixels, atlas.pixels().subspan(offset, sprite.pixels.size())));
            offset += sprite.pixels.size();
        }
        require(offset == payload && atlas.blankOffset() == payload && atlas.pixels()[payload] == 0);
    };
    for (const auto* catalog : {&raw, &json}) {
        checkAtlas(catalog->sprites(), catalog->spriteAtlas(), 19985);
        checkAtlas(catalog->altSprites(), catalog->altSpriteAtlas(), 21067);
    }
    require(raw.sounds().stepCount == 130 && raw.sounds().payload == json.sounds().payload);
    require(raw.gran().recordCount() == 7 && raw.gran() == json.gran());
    for (size_t i = 0; i < 7; ++i) {
        require(std::ranges::equal(raw.gran().chunk(i), json.gran().chunk(i)));
        const auto& a = raw.levels()[i];
        const auto& b = json.levels()[i];
        require(a.width == b.width && a.height == b.height && a.tiles == b.tiles &&
                a.wordLayer == b.wordLayer && a.firstFreeFragmentWord == b.firstFreeFragmentWord &&
                a.destructionDenominator == b.destructionDenominator &&
                a.startingObjectiveTiles == b.startingObjectiveTiles &&
                a.startingDestructibleTiles == b.startingDestructibleTiles);
        // Only ordinary fragment words advance field A in the shipped maps.
        // The fragile IDs starting at 0x7fbd have their own ordering.
        unsigned nextId = 0x4000;
        for (const auto word : a.wordLayer) {
            if (word < 0x4000 || word >= 0x7fbd) continue;
            require(word == nextId);
            ++nextId;
        }
        require(a.firstFreeFragmentWord == nextId);
    }
    require(raw.initialRecords().size() == 7 && json.initialRecords().size() == 7);
    for (size_t i = 0; i < 7; ++i) {
        require(raw.initialRecords()[i].score == json.initialRecords()[i].score &&
                raw.initialRecords()[i].encodedName == json.initialRecords()[i].encodedName);
    }
    auto level = raw.levels().front();
    auto palette = raw.palette();
    auto records = raw.initialRecords();
    const auto tile = level.tiles.front();
    const auto color = palette.front();
    const auto score = records.front().score;
    level.tiles.front() ^= 0xff;
    palette.front().r ^= 0xff;
    ++records.front().score;
    require(raw.levels().front().tiles.front() == tile && raw.palette().front().r == color.r &&
            raw.initialRecords().front().score == score);
    std::cout << "resource_catalog=ok formats=2 levels=7 sprite_banks=3 immutable_runtime_copies=3\n";
}
