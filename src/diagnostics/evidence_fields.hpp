#pragma once

#include <fstream>
#include <functional>
#include <map>
#include <stdexcept>
#include <string>

namespace lezac::diagnostics {

// Legacy evidence allows repeated metadata (last value wins). A row handler
// returns true for records that must not also be treated as key=value lines.
class EvidenceFields {
public:
    explicit EvidenceFields(const std::string& path,
                            std::move_only_function<bool(const std::string&)> consumeRow = {}) {
        std::ifstream input(path);
        if (!input) throw std::runtime_error("cannot open " + path);
        for (std::string line; std::getline(input, line);) {
            if (line.ends_with('\r')) line.pop_back();
            if (line.empty() || line.starts_with('#') || (consumeRow && consumeRow(line))) continue;
            if (const auto eq = line.find('='); eq != std::string::npos)
                fields_[line.substr(0, eq)] = line.substr(eq + 1);
        }
    }

    const std::string& operator()(const char* key) const {
        if (const auto it = fields_.find(key); it != fields_.end()) return it->second;
        throw std::runtime_error(std::string("missing key ") + key);
    }

private:
    std::map<std::string, std::string, std::less<>> fields_;
};

} // namespace lezac::diagnostics
