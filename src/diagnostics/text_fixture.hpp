#pragma once

#include <charconv>
#include <cstddef>
#include <cstdint>
#include <initializer_list>
#include <istream>
#include <limits>
#include <map>
#include <ranges>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace lezac::diagnostics::text {

[[noreturn]] inline void error(const char* message) { throw std::runtime_error(message); }

// Some formats use a fixed message; others add the current fixture name and sample.
[[noreturn]] inline void reject(const char* message, const char*) { error(message); }
[[noreturn]] inline void reject(const auto& fail, const char* message) {
    fail(message);
    error(message);
}

enum class Comments { Skip, Keep };

inline bool nextRecord(std::istream& input, std::string& line, Comments comments = Comments::Skip) {
    while (std::getline(input, line)) {
        if (line.ends_with('\r')) line.pop_back();
        if (!line.empty() && (comments == Comments::Keep || !line.starts_with('#'))) return true;
    }
    return false;
}

enum class HexCase { Lower, Mixed };

inline auto byteReader(auto fail, HexCase letters = HexCase::Lower) {
    return [=](std::string_view hex, std::size_t count) {
        const auto digits = letters == HexCase::Lower ? "0123456789abcdef" : "0123456789abcdefABCDEF";
        if (hex.size() % 2 || hex.size() / 2 != count || hex.find_first_not_of(digits) != hex.npos)
            reject(fail, "invalid bytes");
        std::vector<uint8_t> result(count);
        for (auto [i, byte] : std::views::enumerate(result)) {
            const auto* start = hex.data() + 2 * i;
            std::from_chars(start, start + 2, byte, 16);
        }
        return result;
    };
}

inline auto integerReader(auto fail, int minimum = std::numeric_limits<int>::min(),
                          int maximum = std::numeric_limits<int>::max()) {
    return [=](const std::string& token) {
        std::size_t end;
        const int value = std::stoi(token, &end);
        if (end != token.size() || value < minimum || value > maximum) reject(fail, "invalid integer");
        return value;
    };
}

struct RunErrors {
    const char* invalid = "invalid RLE";
    const char* overflow = "RLE overflow";
    const char* truncated = "truncated pixels";
    bool checkByteFirst = false;
};

inline auto pixelReader(auto number, auto bytes, auto fail, RunErrors errors = {}) {
    return [=](std::string_view text, std::size_t size) {
        if (text.empty() || text.back() == ',') reject(fail, errors.invalid);
        std::vector<uint8_t> result;
        for (auto part : text | std::views::split(',')) {
            const std::string_view run(part);
            const auto colon = run.find(':');
            if (colon == run.npos) reject(fail, errors.invalid);
            const auto count = number(std::string(run.substr(0, colon)));
            const auto overflow = count <= 0 || static_cast<std::size_t>(count) > size - result.size();
            if (overflow && !errors.checkByteFirst) reject(fail, errors.overflow);
            const auto byte = bytes(run.substr(colon + 1), 1)[0];
            if (overflow) reject(fail, errors.overflow);
            result.insert(result.end(), count, byte);
        }
        if (result.size() != size) reject(fail, errors.truncated);
        return result;
    };
}

using ActorEntry = std::pair<std::vector<uint8_t>, std::vector<uint8_t>>;

inline auto actorReader(auto bytes, const char* error) {
    return [=](const std::string& text) {
        std::vector<ActorEntry> result;
        if (text == "-") return result;
        std::istringstream input(text);
        for (std::string item; std::getline(input, item, ',');) {
            const auto colon = item.find(':');
            if (colon == item.npos) throw std::runtime_error(error);
            const std::string_view view(item);
            result.emplace_back(bytes(view.substr(0, colon), 38), bytes(view.substr(colon + 1), 8));
        }
        return result;
    };
}

using Fields = std::map<std::string, std::string>;

// A few older formats keep the first value and ignore standalone labels.
inline Fields fields(const std::string& line, const char* duplicate = nullptr) {
    Fields result;
    std::istringstream input(line);
    for (const auto& token : std::views::istream<std::string>(input)) {
        const auto eq = token.find('=');
        if (eq != token.npos && !result.emplace(token.substr(0, eq), token.substr(eq + 1)).second && duplicate)
            throw std::runtime_error(duplicate);
    }
    return result;
}

enum class Tag { Separate, IncludeAssignment };

inline auto tagged(const std::string& line, const auto& fail, Tag mode = Tag::Separate) {
    std::pair<std::string, Fields> result;
    auto& [tag, values] = result;
    std::istringstream row(line);
    for (const auto& token : std::views::istream<std::string>(row)) {
        const auto eq = token.find('=');
        if (tag.empty()) {
            tag = token;
            if (mode == Tag::Separate || eq == token.npos) continue;
        }
        if (eq == token.npos || !values.emplace(token.substr(0, eq), token.substr(eq + 1)).second)
            reject(fail, "invalid fields");
    }
    return result;
}

inline auto fieldCheck(auto& values, auto fail) {
    return [&values, fail](std::initializer_list<const char*> keys) {
        if (values.size() != keys.size()) reject(fail, "invalid field count");
        for (const auto* key : keys) if (!values.contains(key)) reject(fail, "missing field");
    };
}

} // namespace lezac::diagnostics::text
