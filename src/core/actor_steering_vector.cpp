#include "core/actor_steering_vector.hpp"

#include <bit>
#include <cstdlib>
#include <stdexcept>
#include <utility>

namespace lezac::core {

namespace {

// Only the positive magnitudes reached by 1000:346B. The implicit leading
// bit is explicit here. An exponent of 129 with no fraction represents 1.
struct Magnitude {
    uint64_t bits = 0;
    int exponent = 0;

    static constexpr int bias = 128;
    static constexpr uint64_t limit = uint64_t{1} << 40;
};

// Count the original caller and RTL paths separately from host arithmetic.
// No floating-point mode, memory bus or emulated CPU is needed for these
// non-aliasing word inputs. The general instruction operation still owns IRQs.
class SteeringMath {
public:
    ActorSteeringExecution calculate(int16_t dx, int16_t dy, uint16_t speed) {
        // 710D..7129 (17), stack check/prologue (13), two inputs (14),
        // X comparison (8), two component stores (20) and return (2).
        work_ = 74;
        const auto x = integer(static_cast<unsigned>(std::abs(int{dx})), dx < 0);
        const auto y = integer(static_cast<unsigned>(std::abs(int{dy})), dy < 0);
        work_ += compareZero(dx);
        if (!dx) work_ += 8 + compareZero(dy);

        Magnitude scale;
        if (!dx && !dy) {
            work_ += 4;  // 34CF..34DE: no division, even at nonzero speed.
        } else {
            work_ += 36;  // 34E0..353C: arguments, saves, calls and scale store.
            const auto yy = product(y, y);
            const auto xx = product(x, x);
            const auto length = squareRoot(combine(xx, yy, false));
            scale = quotient(integer(speed, false), length);
        }
        const auto vx = truncate(product(x, scale), dx < 0);
        const auto vy = truncate(product(y, scale), dy < 0);
        return {{vx, vy}, work_};
    }

private:
    uint64_t work_ = 0;

    static constexpr unsigned compareZero(int16_t value) {
        // 0F0B: opposite signs, unequal exponents, or two zeros.
        return value < 0 ? 10 : value ? 11 : 13;
    }

    Magnitude integer(unsigned value, bool negative) {
        if (!value) {
            work_ += 6;
            return {};
        }
        const int width = static_cast<int>(std::bit_width(value));
        const int shifts = (width <= 8 ? 8 : 16) - width;
        work_ += 22 + (negative ? 3 : 0) + (width <= 8 ? 2 : 0) + 4 * shifts;
        return {uint64_t{value} << (40 - width), Magnitude::bias + width};
    }

    // The RTL rounds up at half, including ties. Carry can require another
    // normalization. 0C6C and 0D96 take different paths on that carry.
    Magnitude rounded(uint64_t bits, int exponent, unsigned discarded, unsigned carryCost) {
        bits = (bits + (uint64_t{1} << (discarded - 1))) >> discarded;
        if (bits == Magnitude::limit) {
            bits >>= 1;
            ++exponent;
            work_ += carryCost;
        }
        return {bits, exponent};
    }

    Magnitude product(Magnitude component, Magnitude scale) {
        // 0CA8..0DAC: the left factor always comes from a 16-bit integer.
        // The short 0CDF path multiplies only its high byte by the low
        // byte of the other factor. Omitting that partial product matters
        // before rounding: (-257, 0) at speed 494 yields -493, not -494.
        if (!component.bits || !scale.bits) {
            work_ += component.bits ? 12 : 10;
            return {};
        }
        const auto factor = component.bits >> 24;
        const auto bits = factor * scale.bits - (factor & 255) * (scale.bits & 255);
        const bool shift = bits < (uint64_t{1} << 55);
        work_ += 53 + (shift ? 4 : 0);
        return rounded(bits, component.exponent + scale.exponent - Magnitude::bias - shift, 16 - shift, 2);
    }

    Magnitude quotient(Magnitude value, Magnitude divisor) {
        // 0DAD..0E21: two words and ten final bits of binary long division.
        // The extra high bit from shifting a remainder bypasses the word
        // comparisons. Equality of each high word extends the comparison.
        if (!value.bits) {
            work_ += 11;
            return {};
        }
        uint64_t bits = 0;
        auto remainder = value.bits;
        for (int i = 0; i < 42; ++i) {
            const bool take = remainder >= divisor.bits;
            if (remainder >= Magnitude::limit) {
                work_ += 5;
            } else {
                const auto different = remainder ^ divisor.bits;
                work_ += 3 + (take ? 3 : 0);
                if ((different >> 24) == 0) work_ += 2;
                if ((different >> 8) == 0) ++work_;
            }
            bits = (bits << 1) | static_cast<uint64_t>(take);
            if (take) remainder -= divisor.bits;
            remainder <<= 1;
        }
        const bool shift = value.bits < divisor.bits;
        // 300 fixed instructions include the 42 quotient shifts, 41
        // remainder shifts and normalization. 0F01 adds five more.
        work_ += 305 + (shift ? 4 : 0);
        return rounded(bits, value.exponent - divisor.exponent + Magnitude::bias + 1 - shift, 2 - shift, 2);
    }

    // 0BE5..0CA3: preserve the eight low guard bits until after aligning
    // and combining the significands. Only the magnitude of the Newton
    // difference is needed for the loop termination test.
    Magnitude combine(Magnitude left, Magnitude right, bool difference) {
        if (!left.bits || !right.bits) {
            work_ += right.bits ? 11 : 6;
            return left.bits ? left : right;
        }
        if (left.exponent > right.exponent) {
            std::swap(left, right);
            work_ += 3;
        }
        int exponent = right.exponent;
        const int distance = exponent - left.exponent;
        // Nonzero squares span at most 30 exponent steps. The Newton
        // operands have even closer exponents, so both shifts fit.
        const auto a = (left.bits << 8) >> distance;
        const auto b = right.bits << 8;
        work_ += 37 + 10 * (distance / 8) + 5 * (distance % 8);
        uint64_t bits;
        if (difference) {
            if (a < b) work_ += 7;
            bits = a < b ? b - a : a - b;
            work_ += 4;
            if (!bits) {
                ++work_;
                return {};
            }
            const int shifts = 48 - static_cast<int>(std::bit_width(bits));
            work_ += 2 + 7 * shifts;
            bits <<= shifts;
            exponent -= shifts;
        } else {
            bits = a + b;
            if (bits >= (Magnitude::limit << 8)) {
                work_ += 5;
                bits >>= 1;
                ++exponent;
            }
        }
        work_ += 8;
        return rounded(bits, exponent, 8, 3);
    }

    Magnitude squareRoot(Magnitude value) {
        // 0FC2..1017 reuses the input fraction with a halved exponent.
        // Each Newton step rounds the division and sum independently.
        auto estimate = value;
        estimate.exponent = Magnitude::bias + (value.exponent - Magnitude::bias) / 2;
        const int stop = estimate.exponent - 20;
        work_ += 25;
        while (work_ < 65536) {
            // 15 instructions plus 17 for the near RTL wrappers, less
            // the 5 + 3 + 3 far wrappers already counted by the helpers.
            work_ += 21;
            const auto ratio = quotient(value, estimate);
            auto next = combine(ratio, estimate, false);
            --next.exponent;
            if (combine(next, estimate, true).exponent < stop) return next;
            estimate = next;
        }
        throw std::domain_error("Actor steering exceeded execution reserve");
    }

    int16_t truncate(Magnitude value, bool negative) {
        // 0F13 calls Trunc, not Round. The last discarded bit still
        // selects two instructions before the sign is applied.
        const int width = value.exponent - Magnitude::bias;
        if (width < 0) {
            work_ += 13;
            return 0;
        }
        int shifts = 32 - width;
        work_ += 22 + (negative ? 4 : 0);
        if (shifts > 16) {
            shifts -= 16;
            work_ += 3;
        }
        if (shifts > 8) {
            shifts -= 8;
            work_ += 5;
        }
        const auto twice = value.bits >> (39 - width);
        work_ += 4 * shifts + 2 * (twice & 1);
        const int magnitude = static_cast<int>(twice >> 1);
        return static_cast<int16_t>(negative ? -magnitude : magnitude);
    }
};

} // namespace

ActorSteeringExecution executeActorSteering(int16_t dx, int16_t dy, uint16_t speed) {
    return SteeringMath{}.calculate(dx, dy, speed);
}

ActorSteeringVector8 actorSteeringVector8(int16_t dx, int16_t dy, uint16_t speed) {
    return executeActorSteering(dx, dy, speed).velocity;
}

} // namespace lezac::core
