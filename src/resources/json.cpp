#include "resources/json.hpp"

#include "resources/io.hpp"

#include <optional>
#include <regex>
#include <stdexcept>

namespace lezac::resources {
namespace {

std::optional<std::string> matchValue(const std::string& json, const std::string& key, const char* pattern) {
    const std::regex re('"' + key + R"("\s*:\s*)" + pattern);
    std::smatch match;
    if (std::regex_search(json, match, re)) return match[1].str();
    return std::nullopt;
}

enum class ArrayItem { String, Object };

std::vector<std::string> extractArray(const std::string& json, const std::string& key, ArrayItem item) {
    std::vector<std::string> values;
    const auto open = json.find('[', json.find('"' + key + '"'));
    if (open == std::string::npos) return values;
    size_t depth = 1;
    for (size_t i = open + 1; i < json.size() && depth > 0; ++i) {
        const char ch = json[i];
        if (ch == '[') {
            ++depth;
        } else if (ch == ']') {
            --depth;
        } else if (item == ArrayItem::String && ch == '"') {
            const auto end = json.find('"', i + 1);
            if (end == std::string::npos) break;
            values.push_back(json.substr(i + 1, end - i - 1));
            i = end;
        } else if (item == ArrayItem::Object && depth == 1 && ch == '{') {
            const auto start = i;
            size_t braces = 1;
            while (braces && ++i < json.size()) {
                if (json[i] == '{') ++braces;
                else if (json[i] == '}') --braces;
            }
            if (braces) break;
            values.push_back(json.substr(start, i - start + 1));
        }
    }
    return values;
}

}  // namespace

std::array<uint8_t, 4> extractU8Array4(const std::string& json, const std::string& key) {
    std::array<uint8_t, 4> out{};
    const auto body = matchValue(json, key, R"(\[([^\]]*)\])");
    if (!body) return out;
    static const std::regex digits(R"(\d+)");
    std::sregex_iterator it(body->begin(), body->end(), digits);
    for (auto& value : out) {
        if (it == std::sregex_iterator{}) break;
        value = static_cast<uint8_t>(std::stoi(it->str()));
        ++it;
    }
    return out;
}

std::vector<std::string> extractStringArray(const std::string& json, const std::string& key) {
    return extractArray(json, key, ArrayItem::String);
}

std::vector<std::string> extractObjectArray(const std::string& json, const std::string& key) {
    return extractArray(json, key, ArrayItem::Object);
}

std::vector<uint8_t> extractRecordBytes(const std::string& json, std::size_t size, const std::string& path) {
    auto bytes = parseHexByteList(extractString(json, "bytes_hex"));
    if (bytes.size() != size) throw std::runtime_error(path + " record length does not match record_size");
    return bytes;
}

int extractInt(const std::string& json, const std::string& key, int fallback) {
    const auto value = matchValue(json, key, R"((-?\d+))");
    return value ? std::stoi(*value) : fallback;
}

std::string extractString(const std::string& json, const std::string& key,
                          const std::string& fallback) {
    return matchValue(json, key, "\"([^\"]*)\"").value_or(fallback);
}

}
