#pragma once

#include <cstdint>

namespace lezac::app {

class SdlRuntime {
public:
    SdlRuntime();
    ~SdlRuntime();
    SdlRuntime(const SdlRuntime&) = delete;
    SdlRuntime& operator=(const SdlRuntime&) = delete;
    void initialize();
    void useDummyAudio() const;
    static uint32_t ticks() noexcept;
};

}
