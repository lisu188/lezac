#pragma once
#include "sound/sound_engine.hpp"
#include <string>

namespace lezac::diagnostics {

class SoundDiagnostics {
public:
    explicit SoundDiagnostics(sound::SoundEngine& sound) : sound_(sound) {}
    void debugSounds();
    void debugSoundRender();
    void debugSoundCursorSegments();
    static void debugSonRawRoundtrip();
    void debugSoundLoaderStaticModel();
    void debugSonStepFields();
    void debugSonTailFieldMutation();
    void debugSoundTickStaticModel();
    void debugSoundLatchStaticModel();
    void debugSoundPriorityLatch();
    void debugSoundSelectorMap();
    void debugStaticSoundRequests();
    void debugStaticSoundContexts();
    void debugStaticSoundUnresolvedContexts();
    void debugSoundRuntimeCaptureQueue();
    void debugSoundHookEvidence(const std::string& fixturePath);
private:
    sound::SoundEngine& sound_;
};

}  // namespace lezac::diagnostics
