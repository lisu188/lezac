#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <type_traits>
#include <vector>

namespace lezac::gameplay {

// Original queue compaction moves live records without clearing the retired tail.
template <typename Record>
class RetainedRecordQueue {
public:
    bool operator==(const RetainedRecordQueue&) const = default;
private:

    static_assert(std::is_trivially_copyable_v<Record>);
    std::vector<Record> slots_;
    // An impact can move the DOS upper bound below the reserved slots.
    // Preserve that signed distance, but never expose a negative iterator range.
    std::ptrdiff_t extent_ = 0;

public:
    using iterator = typename std::vector<Record>::iterator;
    using const_iterator = typename std::vector<Record>::const_iterator;

    size_t size() const { return extent_ > 0 ? static_cast<size_t>(extent_) : 0; }
    uint16_t liveBound(uint16_t base) const { return static_cast<uint16_t>(base + extent_); }
    size_t retainedSize() const { return slots_.size(); }
    bool empty() const { return extent_ <= 0; }
    iterator begin() { return slots_.begin(); }
    iterator end() { return begin() + static_cast<std::ptrdiff_t>(size()); }
    const_iterator begin() const { return slots_.begin(); }
    const_iterator end() const { return begin() + static_cast<std::ptrdiff_t>(size()); }
    auto rbegin() { return std::make_reverse_iterator(end()); }
    auto rend() { return std::make_reverse_iterator(begin()); }
    auto rbegin() const { return std::make_reverse_iterator(end()); }
    auto rend() const { return std::make_reverse_iterator(begin()); }
    Record& operator[](size_t index) { return slots_[index]; }
    const Record& operator[](size_t index) const { return slots_[index]; }
    Record& front() { return slots_[0]; }
    const Record& front() const { return slots_[0]; }
    Record& back() { return slots_[size() - 1]; }
    const Record& back() const { return slots_[size() - 1]; }

    void clear() { extent_ = 0; }
    // Byte-addressed globals may overwrite a queue's live-count word.
    void setLiveSize(size_t count) {
        if (count > slots_.size()) slots_.resize(count);
        extent_ = static_cast<std::ptrdiff_t>(count);
    }
    void setLiveBound(uint16_t bound, uint16_t base) {
        const auto count = static_cast<std::ptrdiff_t>(bound) - base;
        if (count > std::ssize(slots_)) slots_.resize(static_cast<size_t>(count));
        extent_ = count;
    }
    void pop_back() { --extent_; }
    void push_back(const Record& record) {
        const auto index = size();
        if (index == slots_.size()) slots_.push_back(record);
        else slots_[index] = record;
        extent_ = static_cast<std::ptrdiff_t>(index + 1);
    }
    iterator erase(iterator position) {
        // 458D..45F2 decrements the bound even if an impact already moved
        // the current slot out of the live range. Only survivors are copied.
        if (position < end()) std::copy(position + 1, end(), position);
        --extent_;
        return std::min(position, end());
    }

    Record& retainedSlot(size_t index) {
        if (index >= slots_.size()) slots_.resize(index + 1);
        return slots_[index];
    }
    const Record& retainedSlot(size_t index) const { return slots_.at(index); }
};

}  // namespace lezac::gameplay
