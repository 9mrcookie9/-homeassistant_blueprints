#pragma once

// Device Presets v0.2 — bounded local, flash-safe snapshot.
// No motor control is performed here. All values are checked again before load.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <string>
#include <type_traits>

namespace rock_tumbler_presets {
constexpr int kCapacity = 16;
constexpr int kFields = 6;
constexpr uint8_t kRequired = 0x07;  // speed, cycle minutes, reverse minutes
constexpr uint8_t kAllowed = 0x3f;

struct Config {
  const char *group;
  const char *entities[kFields];  // field order is fixed
  const char *guard;
  float min_rpm;
  float max_rpm;

  int field(const char *entity_id) const {
    if (!entity_id) return -1;
    for (int i = 0; i < kFields; ++i)
      if (std::strcmp(entity_id, entities[i]) == 0) return i;
    return -1;
  }
  uint32_t fingerprint() const {
    uint32_t h = 2166136261u;
    auto mix = [&](const char *s) {
      for (; *s; ++s) h = (h ^ static_cast<uint8_t>(*s)) * 16777619u;
      h = (h ^ 255u) * 16777619u;
    };
    mix("rock-tumbler-presets-v1");
    mix(group);
    for (const auto *e : entities) mix(e);
    mix(guard);
    h = (h ^ static_cast<uint32_t>(min_rpm * 100)) * 16777619u;
    h = (h ^ static_cast<uint32_t>(max_rpm * 100)) * 16777619u;
    return h ? h : 1;
  }
  bool guard_supported(const char *id) const {
    return id == nullptr || std::strcmp(id, guard) == 0;
  }
  bool value_valid(int field, float value) const {
    const float minimum[kFields] = {min_rpm, 1, 1, 5, 5, 5};
    const float maximum[kFields] = {max_rpm, 240, 60, 600, 30, 60};
    const float step[kFields] = {1, 1, 1, 5, 1, 1};
    if (field < 0 || field >= kFields || !std::isfinite(value) ||
        value < minimum[field] || value > maximum[field]) return false;
    const float scaled = (value - minimum[field]) / step[field];
    return std::fabs(scaled - std::round(scaled)) < 0.0001f;
  }
};

struct Preset {
  uint16_t values[kFields];
  // HA limits names to 64 Unicode code points; 256 UTF-8 bytes + NUL.
  char name[257];
  uint8_t reserved;
  bool valid(const Config &cfg, uint8_t mask) const {
    if (!name[0] || !std::memchr(name, 0, sizeof(name))) return false;
    for (int i = 0; i < kFields; ++i)
      if ((mask & (1u << i)) && !cfg.value_valid(i, values[i])) return false;
    return true;
  }
};
struct Cache {
  uint32_t signature;
  uint8_t count;
  uint8_t mask;
  uint8_t truncated;
  uint8_t reserved;
  Preset programs[kCapacity];

  bool valid(const Config &cfg) const {
    if (signature != cfg.fingerprint() || count > kCapacity ||
        (mask & kRequired) != kRequired || (mask & ~kAllowed) != 0 ||
        truncated > 1) return false;
    for (int i = 0; i < count; ++i)
      if (!programs[i].valid(cfg, mask)) return false;
    return true;
  }
};
static_assert(std::is_trivially_copyable<Cache>::value, "Use a POD flash snapshot");
static_assert(sizeof(Cache) == 4328, "Unexpected cache layout; invalidate the flash version if changed");

// Cut complete UTF-8 code points when shortening long names to pixel width.
// Unsupported glyphs are rendered by the display font's configured fallback.
inline void pop_utf8(std::string &name) {
  if (name.empty()) return;
  size_t end = name.size() - 1;
  while (end && (static_cast<uint8_t>(name[end]) & 0xc0) == 0x80) --end;
  name.resize(end);
}
}  // namespace rock_tumbler_presets
