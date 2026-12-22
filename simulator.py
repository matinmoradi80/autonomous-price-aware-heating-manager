"""The managed resource: one room with one electric heater, simulated.

This plays the role of the real house. Each 15-minute slot it receives the heater
power P (the effector), uses the real outdoor temperature of that slot, and computes
the new room temperature with the formula of the proposal:

    T_next = T + a * P - b * (T - T_out)

The true values of a and b are known only here. The manager never reads them: it has
to learn them from what the sensors report. To make the house less perfect than the
manager's model, the simulator adds small sensor noise and opens a window a few times.
"""

import numpy as np
import pandas as pd

# True house parameters, per 15-minute slot (the proposal's 0.5 and 0.03 per hour, divided by 4).
TRUE_A = 0.125  # °C added per kW of heater power
TRUE_B = 0.0075  # share of the indoor-outdoor difference lost
P_MAX = 4.0  # kW, maximum power of the heater
SENSOR_NOISE = 0.1  # °C, standard deviation of the room temperature sensor

# Surprises: an open window makes the room lose heat faster for a while.
WINDOW_EXTRA_B = 0.01  # extra heat loss per slot while the window is open
WINDOW_OPENINGS = [  # (time the window is opened, number of slots it stays open)
    ("2026-01-08 16:00", 4),
    ("2026-01-15 08:00", 2),
    ("2026-01-22 19:00", 4),
]


class House:
    """One room with a heater, moved forward one slot at a time by step()."""

    def __init__(self, weather, start_temp=21.0, seed=42):
        self.weather = weather.set_index("slot_start")["temp_actual"]  # real outdoor temperature
        self.slot = 0  # index of the current slot in the weather data
        self.temp = start_temp  # true room temperature, without sensor noise
        self.rng = np.random.default_rng(seed)  # fixed seed, so every run is the same
        self.window_slots = set()
        for start, length in WINDOW_OPENINGS:
            first = pd.Timestamp(start, tz="Europe/Helsinki")
            self.window_slots.update(pd.date_range(first, periods=length, freq="15min"))

    def now(self):
        """Start time of the current slot."""
        return self.weather.index[self.slot]

    def sensors(self):
        """What the sensors report: the room temperature (with noise) and the outdoor temperature."""
        room = self.temp + self.rng.normal(0, SENSOR_NOISE)
        return {"time": self.now(), "room_temp": round(room, 2), "outdoor_temp": self.weather.iloc[self.slot]}

    def step(self, power):
        """Run the heater at `power` kW for the current slot and move to the next slot."""
        power = min(max(power, 0.0), P_MAX)  # the heater cannot go below 0 or above its maximum
        t_out = self.weather.iloc[self.slot]
        b = TRUE_B + (WINDOW_EXTRA_B if self.now() in self.window_slots else 0.0)
        self.temp = self.temp + TRUE_A * power - b * (self.temp - t_out)
        self.slot += 1


if __name__ == "__main__":
    # Small demo: 6 hours with the heater off, then 6 hours at full power.
    house = House(pd.read_csv("data/weather.csv", parse_dates=["slot_start"]))
    for hour in range(12):
        power = 0.0 if hour < 6 else P_MAX
        reading = house.sensors()
        print(f"{reading['time']:%d %b %H:%M}  outdoor {reading['outdoor_temp']:6.1f} °C  "
              f"room {reading['room_temp']:5.2f} °C  heater {power:.0f} kW")
        for _ in range(4):  # 4 slots = 1 hour
            house.step(power)
