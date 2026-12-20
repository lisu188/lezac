#pragma once

#include "resources/levels.hpp"

#include <iosfwd>
#include <span>

namespace lezac::diagnostics {

// Diagnose the initial shipped maps only. Custom levels and live fragments
// do not have to obey the editor's initial ID ordering.
void reportLevelWords(std::span<const resources::Level> levels, std::ostream& out);

}  // namespace lezac::diagnostics
