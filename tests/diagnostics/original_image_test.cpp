#include "diagnostics/original_image.hpp"

#include <iostream>
#include <limits>
#include <stdexcept>
#include <string_view>

using lezac::diagnostics::OriginalImage;

namespace {
void rejects(std::string_view expected, auto action) {
    try {
        action();
    } catch (const std::runtime_error& error) {
        if (error.what() == expected) return;
        throw;
    }
    throw std::runtime_error("missing rejection: " + std::string(expected));
}
}

int main() try {
    std::vector<uint8_t> file(0x770);
    file[0] = 'M';
    file[1] = 'Z';
    rejects("LEZAC.EXE missing MZ header", [] { OriginalImage bad("test", {}); });
    rejects("LEZAC.EXE image base changed for test", [&] { OriginalImage bad("test", file); });
    file[8] = 0x77;
    file[9] = 1;
    rejects("LEZAC.EXE image base changed for test", [&] { OriginalImage bad("test", file); });
    file[9] = 0;
    file[1] = 'X';
    rejects("LEZAC.EXE missing MZ header", [&] { OriginalImage bad("test", file); });
    file[1] = 'Z';
    file.insert(file.end(), {0xaa, 0xaa, 0xaa, 0xe8, 0xf9, 0xff, 0xe8, 0x02, 0x00, 0xe8});
    const OriginalImage image("test", file);
    if (image.bytes().size() != 10 || image.word(8) != 0xe800 ||
        image.count("aa aa") != 2 || image.count("aa aa", 1, 3) != 1 ||
        image.count("aa aa", 1, 2) != 0 || image.count("e8", 9, 10) != 1 ||
        image.count("4d 5a") != 0 || image.count("aa", 10, 10) != 0)
        throw std::runtime_error("incorrect image or scan boundaries");
    if (image.nearCall(3) != 0xffff || image.nearCall(6) != 11 ||
        image.nearCall(1) || image.nearCall(9) || image.nearCall(10))
        throw std::runtime_error("incorrect relative call");

    file.push_back(0xf4);
    if (OriginalImage("test", file).nearCall(9)) throw std::runtime_error("partial call accepted");
    file.push_back(0xff);
    if (OriginalImage("test", file).nearCall(9) != 0) throw std::runtime_error("final call lost");
    file[0x770 + 9] = 0xe9;
    const OriginalImage jump("test", file);
    if (jump.nearCall(9) || jump.relativeTarget(9) != 0) throw std::runtime_error("jump treated as call");

    constexpr auto beyond = std::numeric_limits<std::size_t>::max();
    image.require(8, "00 e8", "tail");
    rejects("tail bytes changed", [&] { image.require(8, "00 e9", "tail"); });
    rejects("tail extends past LEZAC.EXE", [&] { image.require(9, "e8 00", "tail"); });
    rejects("past extends past LEZAC.EXE", [&] { image.require(beyond, "aa", "past"); });
    rejects("unexpected EOF while reading u16", [&] { image.word(9); });
    rejects("unexpected EOF while reading u16", [&] { image.relativeTarget(beyond); });
    rejects("scan extends past LEZAC.EXE", [&] { image.count("aa", 1, 0); });
    rejects("scan extends past LEZAC.EXE", [&] { image.count("aa", 0, 11); });
    rejects("empty byte pattern", [&] { image.count(""); });
    std::cout << "original_image=ok\n";
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
