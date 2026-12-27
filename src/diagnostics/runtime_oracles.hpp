#pragma once

#include <optional>
#include <string_view>

namespace lezac::diagnostics {

// Returns the exit status for a recognized capture, or nullopt for another command.
std::optional<int> dispatchRuntimeOracle(std::string_view command, const char* path, bool expectError);

} // namespace lezac::diagnostics
