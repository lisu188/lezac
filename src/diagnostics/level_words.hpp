#pragma once

#include "resources/levels.hpp"

#include <iosfwd>
#include <span>

namespace lezac::diagnostics {

void reportLevels(std::span<const resources::Level> levels, std::ostream& out);
void reportSpawners(std::span<const resources::Level> levels, std::ostream& out);

// Compare both decoded banks against each other and the shipped SCH headers.
void reportLevelRoundtrip(std::span<const resources::Level> rawLevels,
                          std::span<const resources::Level> jsonLevels, std::ostream& out);

// Diagnose the initial shipped maps only. Custom levels and live fragments
// do not have to obey the editor's initial ID ordering.
void reportLevelWords(std::span<const resources::Level> levels, std::ostream& out);

}  // namespace lezac::diagnostics
