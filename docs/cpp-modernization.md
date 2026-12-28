# C++ Modernization Contract

All LEZAC targets and standalone test builds require C++26 mode. CMake 3.30+
selects it without GNU extensions or silent fallback. Linux CI uses GCC 14.
For MSVC versions where CMake does not yet expose `cxx_std_26`, configuration
checks that `/std:c++latest /Zc:__cplusplus` reports a post-C++23 language mode.
This is a mode requirement, not a claim of complete C++26 library support.

## Coding Rules

- Follow the C++ Core Guidelines for explicit interfaces, RAII resource ownership,
  const correctness, narrow scope, and non-owning views where lifetime is clear.
- Prefer the rule of zero. Use `unique_ptr` for exclusive heap or foreign-resource
  ownership; custom deleters must not throw. Do not add shared ownership without
  a genuine shared lifetime.
- Use supported standard-library facilities when they simplify the operation.
  Do not add ranges, concepts, modules, inheritance, or allocations merely to use
  a newer language feature.
- Preserve recovered integer widths, wrapping, record layouts, queue tails,
  update order, error contracts, resource formats, and public ownership contracts.
  Modernization is not permission to redesign gameplay or introduce an ECS.
- Keep changes reviewable by subsystem. Add boundary and failure-path tests.
  Retain pinned original producers and fixtures unchanged; old extraction modes
  remain explicitly scoped historical evidence, not a C++26 full-App result.
- Keep tests and game execution silent. Source checks, compiler checks, unit tests,
  actual packaged execution, original comparisons, and visual acceptance are
  distinct evidence levels.

## Build and Ownership Checks

The `cpp26_standard_contract` test rejects older language modes at compile time
and checks `std::to_underlying`, `std::byteswap`, `string_view::contains`, and
`std::span`. Standalone GNU-style test compilers must accept `-std=c++26`. Use
`CXX=g++-14` or the script's compiler option when the default compiler is older.

`SdlDisplay` builds a complete replacement in local RAII owners and commits it only
after all SDL operations succeed. Existing display resources survive a failed
replacement; successful replacement releases texture, renderer, then window.
Failure injection tests verify initialization, fallback, repeated replacement,
presentation errors, and release order. These are mocked SDL ownership tests,
not actual SDL rendering or gameplay-parity evidence.

Remaining work includes staged modernization of parsing, borrowed buffer
interfaces, constants and enum conversions, and class-level const/noexcept
contracts. The entire codebase is not yet audited against every guideline.

## Sources

- [ISO C++ publication status](https://www.iso.org/standard/83626.html)
- [C++ Core Guidelines](https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines)
- [GCC C++ implementation status](https://gcc.gnu.org/projects/cxx-status.html)
- [Clang C++ implementation status](https://clang.llvm.org/cxx_status.html)
- [CMake CXX_STANDARD](https://cmake.org/cmake/help/latest/prop_tgt/CXX_STANDARD.html)
- [CMake 3.30 language features](https://cmake.org/cmake/help/latest/release/3.30.html)
- [MSVC language modes](https://learn.microsoft.com/en-us/cpp/build/reference/std-specify-language-standard-version?view=msvc-170)
