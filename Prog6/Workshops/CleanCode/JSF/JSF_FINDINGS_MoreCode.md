# Interesting JSF Findings in the Workshop Code

**HAN University of Applied Sciences, Programming 6, Clean Code workshop (2026-2027)**

The JSF checker (`JSF/jsf_av_checker.py`) reports 248 findings on `MISRA_CPP_23/MoreCode/` with
`--skip-style` (902 with the section 4.9 style rules included). Most are repetitive: 117 C-style
comments (AV Rule 126) and 21 uses of `int`/`float` (AV Rule 209). The ones below are worth class
time, because they show a real design trade-off or a place where JSF (2005) and MISRA C++:2023
disagree. Line numbers refer to the files in `MoreCode/`.

Reproduce:

```bash
cd MISRA_CPP_23
python3 ../JSF/jsf_av_checker.py MoreCode/ --skip-style --by-rule --rules 182,29,30,163,76,22
```

---

## The five to discuss

### 1. AV Rule 182: reinterpret_cast for byte serialisation

`rgtData/RGTData.cpp` lines 197 to 245 and `algemeen/h/dataPakket.h` lines 49 to 61.

```cpp
auto * bestemming = reinterpret_cast<UInt8 *>(&uit);
auto const * bron = reinterpret_cast<const UInt8 *>(&waarde);
```

Floats and structs are copied byte by byte into a transmit buffer. JSF forbids casting to or from
pointer types; MISRA C++:2023 says the same in Rule 8.2.5 (`reinterpret_cast` shall not be used).
Both tools in the workshop flag the same lines, which makes this a good first example.

Both rule texts:

> **JSF AV Rule 182 (shall):** Type casting from any type to or from pointers shall not be used.
> Rationale: this type of casting can lead to undefined or implementation-defined behavior
> (e.g. certain aspects of memory alignments are implementation-defined).

> **MISRA C++:2023 Rule 8.2.5 (Required):** reinterpret_cast shall not be used.
> Rationale: casting between unrelated types generally results in undefined behaviour.

Questions for the group: why does the rule exist (strict aliasing, alignment, endianness between
sender and receiver)? What is the compliant way to serialise a `float` for a UART or CAN frame?

The twist in this code: it **already uses `memcpy`**. The `reinterpret_cast` only exists to turn
`&uit` into a `UInt8*` before passing it to `memcpy`, and `memcpy` takes `void*`, to which every
object pointer converts implicitly. Delete the cast and the code is compliant, byte for byte the
same machine code. `std::bit_cast` (C++20) is the value-level alternative, and a wire format also
needs an explicit byte order.

Worked example, compiled with `-std=c++20 -Wall -Wextra -Wpedantic -Werror` (clang 21 and Apple
clang) and run: `MISRA_CPP_23/Example/serialisation.cpp`. It contains four variants:

| Variant | Code | JSF 182 / MISRA 8.2.5 |
|---------|------|------------------------|
| A, as in RGTData.cpp | `reinterpret_cast<const std::uint8_t*>(&value)` then `memcpy` | flagged (2 lines) |
| B, memcpy without cast | `std::memcpy(&buffer[index], &value, sizeof(value));` | clean |
| C, bit_cast | `std::bit_cast<std::array<std::uint8_t, 4>>(value)` | clean |
| D, explicit little-endian | `std::bit_cast<std::uint32_t>(value)` then shifts and masks | clean |

```bash
cd MISRA_CPP_23
clang++ -std=c++20 -Wall -Wextra -Wpedantic -Werror Example/serialisation.cpp -o /tmp/serialisation && /tmp/serialisation
python3 MisraChecker/misra_cpp_checker_complete.py Example/serialisation.cpp -v --rules 8.2.5
python3 ../JSF/jsf_av_checker.py Example/serialisation.cpp -v --rules 182
```

The program writes the same four bytes with all variants (`D0 0F 49 40` for 3.14159f on a
little-endian host) and reads the value back. Note that the full checker output on this file also
lists JSF AV Rule 209 (`float`, `int`) and AV Rule 22 (`printf` in `main`): a modern C++ example
cannot be JSF-clean, which is a point in itself.

### 2. AV Rules 29 and 30: function-like and constant macros

`algemeen/h/algdef.h` lines 279 to 300.

```cpp
#define KBit0                0x01
#define HoogWoord(woord)     ((UInt16) 0xffff & (woord >> 16))
#define ReturnIsOk(a)        ( ( (a) == Ok ) ? True : False )
```

Classic C heritage: no type checking, arguments may be evaluated twice, and the macros contain
C-style casts, so AV Rule 185 fires on the same lines. Exercise: rewrite `HoogByte` as a
`constexpr` function and `KBit0` to `KBit7` as `constexpr UInt8` constants or an `enum class`.
Compare the generated code; there is no runtime cost.

### 3. AV Rule 163: unsigned arithmetic

`rgtData/RGTData.cpp` lines 293 to 295 and `algemeen/h/dataPakket.h` line 151.

```cpp
const auto fraktie = static_cast<UInt16>((u-geheel)*fraktieBereik);
const UInt16 uit = (geheel<<12)+fraktie;
```

A fixed-point conversion of a voltage. JSF is stricter here than MISRA: it bans unsigned
arithmetic altogether, because wrap-around is silent. Question: what happens when `u < geheel`?
Exactly the kind of error that stays invisible in sensor code until a value is just below a
threshold. MISRA C++:2023 instead constrains mixing signed and unsigned (Rule 7.0.x); compare the
two approaches.

### 4. AV Rule 76: a pointer member without copy constructor and assignment operator

`algemeen/h/dataPakket.h` line 29, class `DataPakket` with member `ttype * data`.

The rule of three. The MISRA checker reports the same class under Rule 15.0.1 ("special member
functions"). Good illustration of how two standards name the same defect differently, and of why
`std::array` or `std::vector` removes the problem altogether.

### 5. AV Rule 22: `<stdio.h>` in header files

`algemeen/h/algdef.h` line 14 and `algemeen/h/dataPakket.h` line 14.

Why does an aircraft coding standard ban `printf`? Variadic arguments (AV Rule 108), format
strings checked only at runtime, no bounded output, and a large footprint on a microcontroller.
Ask what the embedded alternative is (a fixed-format logger, or `snprintf` under review, which
JSF still forbids).

---

## Smaller ones, quick to explain

| Rule | Where | Finding | Point to make |
|------|-------|---------|---------------|
| AV Rule 150 | `rgtData/h/RGTData.h` 275 | `0xfff` | Hex digits in uppercase: `0xFFF`. Trivial, but shows how far a standard goes. |
| AV Rule 152 | `algemeen/h/algdef.h` 370 | `Int16 tel,noem;` | One declaration per line. |
| AV Rule 127 | `algemeen/h/algdef.h` 128, 130 | `//{` and `//}` | Commented-out code; version control remembers. |
| AV Rule 67 | `rgtData/h/RGTData.h` 222 to 259 | public members in `CSVolledigData`, `CSKompaktData` | Is this a data packet (struct) or an object with behaviour (class)? JSF says: public data only in structs. |
| AV Rule 59 | `algemeen/algdef.cpp` 93 to 112 | `if (this == &rhs)` without braces | Mandatory braces, the Apple "goto fail" argument. |

---

## Where JSF and MISRA C++:2023 disagree

Use these to make the point that a coding standard is a set of decisions, not a law of nature.

| Topic | JSF AV (2005) | MISRA C++:2023 |
|-------|---------------|----------------|
| Null pointer | AV Rule 175: use `0`, never `NULL` | Rule 7.11.1: use `nullptr` |
| Exceptions | AV Rule 208: no `try`, `catch`, `throw` | allowed, with rules in chapter 18 |
| Basic types | AV Rule 209: no `int`, `short`, `long`, `float`, `double`; use sized typedefs | allowed; constrains conversions |
| Comments | AV Rule 126: only `//` | no rule on comment style |
| Unsigned arithmetic | AV Rule 163: forbidden | allowed; mixing with signed constrained |
| Rule types | shall (verified) / will (not verified) / should | Mandatory / Required / Advisory |

---

## Known false positive

AV Rule 67 on `algemeen/h/algdef.h` line 320 (`const Int16 n=1);`) is a constructor parameter on
a continuation line, not a data member. The checker is line based and does not see multi-line
declarations. Keep this one as an example of why a regex checker is a teaching tool, not a
compliance tool.
