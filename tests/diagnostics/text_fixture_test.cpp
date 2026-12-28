#include "diagnostics/text_fixture.hpp"

#include <iostream>

namespace fixture = lezac::diagnostics::text;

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
    std::istringstream input("\r\n# comment\r\n # data\r\n\n# record\r\nlast\r\r");
    std::string line;
    if (!fixture::nextRecord(input, line) || line != " # data" ||
        !fixture::nextRecord(input, line, fixture::Comments::Keep) || line != "# record" ||
        !fixture::nextRecord(input, line) || line != "last\r" || fixture::nextRecord(input, line))
        throw std::runtime_error("incorrect fixture line filtering");

    using Bytes = std::vector<uint8_t>;
    const auto bytes = fixture::byteReader("bad hex");
    const auto mixed = fixture::byteReader("bad hex", fixture::HexCase::Mixed);
    if (!bytes("", 0).empty() || bytes("00abff", 3) != Bytes{0, 171, 255} || mixed("aBFF", 2) != Bytes{171, 255})
        throw std::runtime_error("incorrect byte decoding");
    for (const auto* invalid : {"0", "0a0", "0000", "Af", "+1", " a", "0x", "0g"})
        rejects("bad hex", [&] { bytes(invalid, 1); });
    rejects("bad hex", [&] { mixed("FG", 1); });

    int sample = 0;
    const auto fail = [&](const char* reason) { throw std::runtime_error(std::to_string(sample) + ": " + reason); };
    const auto number = fixture::integerReader(fail, -32768, 65535);
    const auto pixels = fixture::pixelReader(number, bytes, fail);
    sample = 1;
    if (number("-32768") != -32768 || number(" +65535") != 65535 || pixels("1:ff,2:0a", 3) != Bytes{255, 10, 10})
        throw std::runtime_error("incorrect numeric decoding");
    for (const auto* invalid : {"-32769", "65536", "1a", "1 "})
        rejects("1: invalid integer", [&] { number(invalid); });
    for (const auto* invalid : {"", "1", "1:00,", "1:00,,2:00"})
        rejects("1: invalid RLE", [&] { pixels(invalid, 3); });
    for (const auto* invalid : {"0:00", "-1:00", "1:00,3:01", "4:xx"})
        rejects("1: RLE overflow", [&] { pixels(invalid, 3); });
    rejects("1: truncated pixels", [&] { pixels("1:00", 2); });
    const auto render = fixture::pixelReader(number, bytes, fixture::error, {"bad run", "long", "short", true});
    rejects("bad hex", [&] { render("4:xx", 3); });
    rejects("long", [&] { render("4:ff", 3); });
    rejects("short", [&] { render("2:ff", 3); });
    rejects("bad run", [&] { render("2", 3); });

    const auto actors = fixture::actorReader(bytes, "missing separator");
    const std::string actor = std::string(76, '0') + ":" + std::string(16, 'f');
    const auto pair = actors(actor + "," + actor + ",");
    if (!actors("-").empty() || !actors("").empty() || pair.size() != 2 ||
        pair[0].first != Bytes(38, 0) || pair[1].second != Bytes(8, 255))
        throw std::runtime_error("incorrect actor list");
    rejects("missing separator", [&] { actors(actor + ",0"); });
    rejects("bad hex", [&] { actors(actor + "0"); });

    if (fixture::fields("label a=1 a=2 b=c=d") != fixture::Fields{{"a", "1"}, {"b", "c=d"}})
        throw std::runtime_error("incorrect legacy fields");
    rejects("duplicate", [&] { fixture::fields("a=1 a=2", "duplicate"); });
    const auto [tag, values] = fixture::tagged("capture=x key=1", fail, fixture::Tag::IncludeAssignment);
    if (tag != "capture=x" || values.at("capture") != "x" || values.at("key") != "1" ||
        !fixture::tagged("capture=x", fail).second.empty())
        throw std::runtime_error("incorrect tagged fields");
    const auto check = fixture::fieldCheck(values, fail);
    check({"capture", "key"});
    sample = 2;
    rejects("2: missing field", [&] { check({"capture", "other"}); });
    rejects("2: invalid field count", [&] { check({"key"}); });
    rejects("2: invalid fields", [&] { fixture::tagged("row x", fail); });
    rejects("2: invalid fields", [&] { fixture::tagged("x=1 x=1", fail, fixture::Tag::IncludeAssignment); });
    std::cout << "text_fixture=ok\n";
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
