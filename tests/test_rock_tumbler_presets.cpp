#include "../examples/esphome/rock_tumbler_presets.h"
#include <cassert>
#include <limits>
#include <iostream>

using namespace rock_tumbler_presets;

int main() {
  const Config cfg{"Polerka jubilerska",
    {"number.speed", "number.cycle", "number.reverse", "number.test",
     "number.amplitude", "number.period"}, "binary_sensor.active", 2, 250};
  assert(cfg.field("number.speed") == 0);
  assert(cfg.field("button.start") == -1);
  assert(cfg.guard_supported(nullptr));
  assert(cfg.guard_supported("binary_sensor.active"));
  assert(!cfg.guard_supported("binary_sensor.external"));
  assert(cfg.value_valid(0, 2) && cfg.value_valid(0, 250));
  assert(!cfg.value_valid(0, 251) && !cfg.value_valid(0, 2.5));
  assert(!cfg.value_valid(0, std::numeric_limits<float>::quiet_NaN()));
  assert(!cfg.value_valid(3, 6) && cfg.value_valid(3, 600));
  assert(cfg.value_valid(4, 20) && !cfg.value_valid(4, 31));
  Cache c{};
  assert(!c.valid(cfg));
  c.signature = cfg.fingerprint();
  c.count = 1;
  c.mask = kRequired;
  std::strcpy(c.programs[0].name, "Biżuteria 60 min");
  c.programs[0].values[0] = 30;
  c.programs[0].values[1] = 60;
  c.programs[0].values[2] = 4;
  assert(c.valid(cfg));
  Config renamed = cfg;
  renamed.group = "other";
  assert(!c.valid(renamed));
  c.mask = 0x03;
  assert(!c.valid(cfg));
  c.mask = 0x87;
  assert(!c.valid(cfg));
  c.mask = 0x07;
  c.programs[0].values[1] = 241;
  assert(!c.valid(cfg));
  c.programs[0].values[1] = 60;
  c.count = kCapacity + 1;
  assert(!c.valid(cfg));
  c.count = 1;
  assert(c.valid(cfg));
  c.mask = 0x3f;
  c.programs[0].values[3] = 30;
  c.programs[0].values[4] = 20;
  c.programs[0].values[5] = 20;
  assert(c.valid(cfg));
  std::memset(c.programs[0].name, 'X', sizeof(Preset::name));
  assert(!c.valid(cfg));
  std::string name = "żółć";
  pop_utf8(name);
  assert(name == "żół");
  pop_utf8(name);
  assert(name == "żó");
  std::cout << "Cache, config fingerprint, bounds, guard and UTF-8 tests passed\n";
}
