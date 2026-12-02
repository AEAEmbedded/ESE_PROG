// serialisation.cpp - three ways to move a float in and out of a byte buffer
//
// Case from MoreCode/rgtData/RGTData.cpp (CSKommando::leesIndexFloat / schrijfIndex):
// a float is copied byte by byte into a transmit buffer.
//
//   JSF AV Rule 182 (shall):  Type casting from any type to or from pointers shall not be used.
//   MISRA C++:2023 Rule 8.2.5 (Required): reinterpret_cast shall not be used.
//
// Variant A reproduces the original (flagged by both checkers).
// Variant B drops the cast: std::memcpy takes void*, so no cast is needed at all.
// Variant C uses std::bit_cast (C++20): value-to-value, no pointers involved.
//
// Build and run:
//   clang++ -std=c++20 -Wall -Wextra -Wpedantic -Werror serialisation.cpp -o serialisation && ./serialisation
// Check:
//   python3 MisraChecker/misra_cpp_checker_complete.py Example/serialisation.cpp -v --rules 8.2.5
//   python3 ../JSF/jsf_av_checker.py Example/serialisation.cpp -v --rules 182

#include <array>
#include <bit>
#include <cstdint>
#include <cstdio>
#include <cstring>

namespace
{

using Buffer = std::array<std::uint8_t, 16>;
constexpr std::size_t kFloatIndex = 4U;

// ---------------------------------------------------------------------------
// Variant A: as in RGTData.cpp. The reinterpret_cast is not even needed for
// memcpy, it only exists to "match" the UInt8* buffer type.
// ---------------------------------------------------------------------------
void write_float_reinterpret(Buffer& buffer, std::size_t index, float value)
{
    auto const* bron = reinterpret_cast<const std::uint8_t*>(&value);   // JSF 182, MISRA 8.2.5
    auto* bestemming = &buffer[index];
    std::memcpy(bestemming, bron, sizeof(value));
}

float read_float_reinterpret(const Buffer& buffer, std::size_t index)
{
    float uit = 0.0F;
    auto const* bron = &buffer[index];
    auto* bestemming = reinterpret_cast<std::uint8_t*>(&uit);             // JSF 182, MISRA 8.2.5
    std::memcpy(bestemming, bron, sizeof(uit));
    return uit;
}

// ---------------------------------------------------------------------------
// Variant B: memcpy without any cast. The parameters of std::memcpy are
// void* / const void*, and every object pointer converts to those implicitly.
// Same machine code as variant A, no rule violated.
// ---------------------------------------------------------------------------
void write_float_memcpy(Buffer& buffer, std::size_t index, float value)
{
    std::memcpy(&buffer[index], &value, sizeof(value));
}

float read_float_memcpy(const Buffer& buffer, std::size_t index)
{
    float uit = 0.0F;
    std::memcpy(&uit, &buffer[index], sizeof(uit));
    return uit;
}

// ---------------------------------------------------------------------------
// Variant C: std::bit_cast (C++20, <bit>). Converts a value to another type of
// the same size by reinterpreting the bits, as a value, not through a pointer.
// constexpr-capable and the compiler checks the sizes.
// ---------------------------------------------------------------------------
using FloatBytes = std::array<std::uint8_t, sizeof(float)>;

void write_float_bitcast(Buffer& buffer, std::size_t index, float value)
{
    const FloatBytes bytes = std::bit_cast<FloatBytes>(value);
    for (std::size_t i = 0U; i < bytes.size(); ++i)
    {
        buffer[index + i] = bytes[i];
    }
}

float read_float_bitcast(const Buffer& buffer, std::size_t index)
{
    FloatBytes bytes{};
    for (std::size_t i = 0U; i < bytes.size(); ++i)
    {
        bytes[i] = buffer[index + i];
    }
    return std::bit_cast<float>(bytes);
}

// Byte order is a separate decision: all three variants produce the host byte order.
// For a wire protocol, fix it explicitly (here: little-endian, independent of the host).
void write_float_little_endian(Buffer& buffer, std::size_t index, float value)
{
    const auto bits = std::bit_cast<std::uint32_t>(value);
    buffer[index + 0U] = static_cast<std::uint8_t>(bits & 0xFFU);
    buffer[index + 1U] = static_cast<std::uint8_t>((bits >> 8U) & 0xFFU);
    buffer[index + 2U] = static_cast<std::uint8_t>((bits >> 16U) & 0xFFU);
    buffer[index + 3U] = static_cast<std::uint8_t>((bits >> 24U) & 0xFFU);
}

float read_float_little_endian(const Buffer& buffer, std::size_t index)
{
    const std::uint32_t bits = static_cast<std::uint32_t>(buffer[index + 0U])
                             | (static_cast<std::uint32_t>(buffer[index + 1U]) << 8U)
                             | (static_cast<std::uint32_t>(buffer[index + 2U]) << 16U)
                             | (static_cast<std::uint32_t>(buffer[index + 3U]) << 24U);
    return std::bit_cast<float>(bits);
}

bool same_bytes(const Buffer& a, const Buffer& b)
{
    return std::memcmp(a.data(), b.data(), a.size()) == 0;
}

}  // namespace

int main()
{
    const float value = 3.14159F;
    Buffer a{};
    Buffer b{};
    Buffer c{};
    Buffer d{};

    write_float_reinterpret(a, kFloatIndex, value);
    write_float_memcpy(b, kFloatIndex, value);
    write_float_bitcast(c, kFloatIndex, value);
    write_float_little_endian(d, kFloatIndex, value);

    const bool buffers_equal = same_bytes(a, b) && same_bytes(b, c)
                            && ((std::endian::native != std::endian::little) || same_bytes(c, d));
    const bool round_trip_ok = (read_float_reinterpret(a, kFloatIndex) == value)
                            && (read_float_memcpy(b, kFloatIndex) == value)
                            && (read_float_bitcast(c, kFloatIndex) == value)
                            && (read_float_little_endian(d, kFloatIndex) == value);

    std::printf("bytes at index %zu: %02X %02X %02X %02X\n", kFloatIndex,
                b[kFloatIndex], b[kFloatIndex + 1U], b[kFloatIndex + 2U], b[kFloatIndex + 3U]);
    std::printf("buffers identical: %s, round trip: %s\n",
                buffers_equal ? "yes" : "no", round_trip_ok ? "ok" : "FAILED");
    return (buffers_equal && round_trip_ok) ? 0 : 1;
}
