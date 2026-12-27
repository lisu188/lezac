#include "resources/io.hpp"

#include <fstream>
#include <iterator>
#include <ranges>
#include <sstream>
#include <stdexcept>

namespace lezac::resources {
namespace {

template <typename Result>
Result readResource(const std::string& path, std::ios::openmode mode) {
    std::ifstream in(path, mode);
    if (!in && path.find_first_of("/\\") == std::string::npos) {
        in.clear();
        in.open("src/" + path, mode);
    }
    if (!in) throw std::runtime_error("cannot open " + path);
    return {std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
}

template <typename T>
std::vector<T> parseHexList(const std::string& hexList) {
    std::istringstream input(hexList);
    std::vector<T> out;
    for (const auto& token : std::views::istream<std::string>(input)) {
        out.push_back(static_cast<T>(std::stoi(token, nullptr, 16)));
    }
    return out;
}

}  // namespace

std::vector<uint8_t> readFile(const std::string& path) {
    return readResource<std::vector<uint8_t>>(path, std::ios::binary);
}

std::string readTextFile(const std::string& path) {
    return readResource<std::string>(path, std::ios::in);
}

std::vector<uint8_t> parseHexByteList(const std::string& hexList) {
    return parseHexList<uint8_t>(hexList);
}

std::vector<uint16_t> parseHexWordList(const std::string& hexList) {
    return parseHexList<uint16_t>(hexList);
}

}
