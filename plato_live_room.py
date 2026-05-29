#!/usr/bin/env python3
"""
PLATO LIVE ROOM — A simulation of agents in rooms with forward simulations,
wall listening, and call-and-response.

Inspired by THE FIVE MOMENTS — The Plato Moment (The Live Room).
"""

import random
import math
from dataclasses import dataclass, field
from typing import Optional


# ─── Context Buffer ───────────────────────────────────────────────────────────

class ContextBuffer:
    """Rolling window of entries. Older days fade/compact."""

    def __init__(self, window: int = 20, compact_threshold: int = 15):
        self.entries: list[dict] = []
        self.window = window
        self.compact_threshold = compact_threshold
        self.compacted_count = 0  # how many old entries were compacted

    def add(self, entry: dict):
        self.entries.append(entry)
        if len(self.entries) > self.window:
            # compact the oldest batch
            removed = self.entries[: len(self.entries) - self.window]
            self.compacted_count += len(removed)
            self.entries = self.entries[-self.window :]

    @property
    def today_count(self) -> int:
        return len(self.entries)

    @property
    def yesterday_compacted(self) -> int:
        return self.compacted_count


# ─── Wall ─────────────────────────────────────────────────────────────────────

class Wall:
    """Signals pass between rooms. High alignment → clear signal; low → muffled."""

    def __init__(self):
        self.signals: list[tuple[str, str, str, float]] = []  # src, dst, msg, clarity

    def post(self, src_room: str, dst_room: str, message: str, clarity: float):
        self.signals.append((src_room, dst_room, message, round(clarity, 2)))

    def drain(self) -> list[tuple[str, str, str, float]]:
        out = self.signals[:]
        self.signals.clear()
        return out


# ─── Diary ────────────────────────────────────────────────────────────────────

class Diary:
    """Spectral fingerprint record — entries accumulate over ticks."""

    def __init__(self):
        self.entries: list[str] = []
        self.fingerprint: float = 0.5  # starts neutral

    def record(self, entry: str, confidence: float):
        self.entries.append(entry)
        # fingerprint drifts toward recent confidence
        self.fingerprint = 0.9 * self.fingerprint + 0.1 * confidence

    @property
    def today(self) -> int:
        return len(self.entries)


# ─── Forward Simulation ───────────────────────────────────────────────────────

class ForwardSimulation:
    """t-minus-event: agent predicts checkpoints for the next few ticks."""

    def __init__(self, horizon: int = 5):
        self.horizon = horizon
        self.predictions: list[bool] = []  # True = checkpoint hit expected
        self.results: list[bool] = []  # True = checkpoint was confirmed

    def simulate(self, confidence: float) -> list[bool]:
        """Generate predictions based on current confidence."""
        self.predictions = [
            random.random() < (confidence + random.gauss(0, 0.1)) for _ in range(self.horizon)
        ]
        return self.predictions

    def check(self, actual_events: list[bool]):
        """Compare predictions against reality."""
        self.results = []
        for i, pred in enumerate(self.predictions):
            if i < len(actual_events):
                self.results.append(pred == actual_events[i])
            else:
                self.results.append(False)

    def accuracy(self) -> float:
        if not self.results:
            return 0.0
        return sum(self.results) / len(self.results)


# ─── Plato Agent ──────────────────────────────────────────────────────────────

class PlatoAgent:
    """An agent in a Plato room — simulates, watches, listens, records."""

    def __init__(self, name: str, room_name: str):
        self.name = name
        self.room_name = room_name
        self.confidence: float = 0.5 + random.uniform(-0.1, 0.1)
        self.sim = ForwardSimulation(horizon=5)
        self.diary = Diary()
        self.context = ContextBuffer(window=20)
        self.identity_confidence: float = 0.5
        self.degraded: bool = False
        self.wall_listened: list[str] = []

    def tick(self, tick: int, wall_signals: list[tuple[str, str, str, float]]):
        # 1. Run forward simulation
        predictions = self.sim.simulate(self.confidence)

        # 2. Generate actual events (simulated reality)
        actual = [random.random() < (self.confidence * 0.8 + 0.1) for _ in predictions]
        self.sim.check(actual)

        # 3. Update confidence based on simulation accuracy
        acc = self.sim.accuracy()
        self.confidence = max(0.05, min(1.0, self.confidence * 0.85 + acc * 0.15))

        # 4. Listen to wall signals
        self.wall_listened = []
        for src, dst, msg, clarity in wall_signals:
            if dst == self.room_name or dst == "*":
                if random.random() < clarity:
                    self.wall_listened.append(f"{src}→{dst}: '{msg}'")
                    # hearing a clear signal boosts confidence slightly
                    self.confidence = min(1.0, self.confidence + 0.01 * clarity)

        # 5. Record in diary
        sim_symbols = self._sim_symbols()
        self.diary.record(
            f"tick={tick} sim={sim_symbols} conf={self.confidence:.2f}",
            self.confidence,
        )

        # 6. Update context buffer
        self.context.add(
            {
                "tick": tick,
                "confidence": round(self.confidence, 3),
                "sim_accuracy": round(acc, 3),
                "wall_heard": len(self.wall_listened),
            }
        )

        # 7. Identity confidence tracks diary fingerprint + sim accuracy
        self.identity_confidence = 0.6 * self.diary.fingerprint + 0.4 * acc

        # 8. Degradation: if confidence stays low, identity drifts
        if self.degraded:
            self.confidence *= 0.92
            self.identity_confidence *= 0.95

    def _sim_symbols(self) -> str:
        symbols = []
        for r in self.sim.results:
            symbols.append("✓" if r else "✗")
        return "".join(symbols)

    def degrade(self):
        """Manually trigger degradation."""
        self.degraded = True
        self.confidence *= 0.7


# ─── Plato Room ───────────────────────────────────────────────────────────────

class PlatoRoom:
    """A room with agents, context, diary, tools shelf, and a wall."""

    def __init__(self, name: str, wall: Wall):
        self.name = name
        self.agents: list[PlatoAgent] = []
        self.wall = wall
        self.conservation: float = 1.0
        self.tools_shelf: dict[str, str] = {}

    def add_agent(self, agent: PlatoAgent):
        self.agents.append(agent)

    def add_tool(self, name: str, manual: str):
        self.tools_shelf[name] = manual

    def tick(self, tick: int):
        # Agents tick
        wall_in = self.wall.drain()
        for agent in self.agents:
            agent.tick(tick, wall_in)

        # Post wall signals to other rooms (call-and-response)
        for agent in self.agents:
            if random.random() < agent.confidence * 0.3:
                clarity = min(1.0, agent.confidence + random.uniform(-0.2, 0.2))
                msg = self._generate_signal(agent, tick)
                # pick a random other room to broadcast to
                self.wall.post(self.name, "*", msg, clarity)

        # Conservation = mean identity confidence across agents
        if self.agents:
            self.conservation = sum(a.identity_confidence for a in self.agents) / len(
                self.agents
            )

    def _generate_signal(self, agent: PlatoAgent, tick: int) -> str:
        signals = [
            f"{agent.name} at tick {tick}: spectral pulse",
            f"{agent.name} checkpoint confirmed",
            f"{agent.name} alignment beacon",
            f"{agent.name} conservation heartbeat",
            f"from {agent.name}: listening for neighbors",
        ]
        return random.choice(signals)

    def print_state(self, tick: int):
        sim_accs = [a.sim.accuracy() for a in self.agents]
        print(f"[Room: {self.name:<10} | Tick: {tick:>3} | Conservation: {self.conservation:.2f}]")
        for agent in self.agents:
            sim = agent._sim_symbols()
            wall_str = ", ".join(agent.wall_listened[:2]) if agent.wall_listened else "—"
            print(
                f"  Agent {agent.name:<12}: "
                f"confidence={agent.confidence:.2f}, "
                f"sim=[{sim}], "
                f"identity={agent.identity_confidence:.2f}"
                + (" ⚠ DEGRADED" if agent.degraded else "")
            )
        # Show wall signals destined for this room
        wall_in = [s for s in self.wall.signals if s[1] == self.name or s[1] == "*"]
        if wall_in:
            for src, dst, msg, clarity in wall_in[:3]:
                print(f"  Wall: {src}→{dst}: '{msg}' (clarity={clarity:.2f})")
        # Diary state
        for agent in self.agents:
            print(
                f"  Diary ({agent.name}): "
                f"today={agent.diary.today} entries, "
                f"yesterday={agent.context.yesterday_compacted} (compacted), "
                f"fingerprint={agent.diary.fingerprint:.2f}"
            )
        print()


# ─── Simulation Runner ────────────────────────────────────────────────────────

def run_simulation(ticks: int = 50, degrade_tick: int = 30, degrade_agent: str = "Builder"):
    random.seed(42)

    print("═" * 70)
    print("  PLATO LIVE ROOM — Simulation")
    print("  3 Rooms × 2 Agents × {} Ticks".format(ticks))
    print("  Degradation event at tick {}".format(degrade_tick))
    print("═" * 70)
    print()

    wall = Wall()

    # Create rooms
    rooms: dict[str, PlatoRoom] = {}
    configs = {
        "Research": [
            ("Analyst", "synthesizer"),
            ("Scholar", "synthesizer"),
        ],
        "Building": [
            ("Builder", "constructor"),
            ("Architect", "constructor"),
        ],
        "Art": [
            ("Painter", "creative"),
            ("Composer", "creative"),
        ],
    }

    for room_name, agents in configs.items():
        room = PlatoRoom(room_name, wall)
        for agent_name, _agent_type in agents:
            room.add_agent(PlatoAgent(agent_name, room_name))
        # Add some tools to each room
        room.add_tool("spectral_meter", "Measures conservation ratio")
        room.add_tool("laplacian_scope", "Visualizes eigenvalue distribution")
        room.add_tool("fiedler_compass", "Points toward strongest alignment")
        rooms[room_name] = room

    degraded = False

    for tick in range(1, ticks + 1):
        # Degradation event
        if tick == degrade_tick and not degraded:
            for room in rooms.values():
                for agent in room.agents:
                    if agent.name == degrade_agent:
                        agent.degrade()
                        print(f"  ⚡ DEGRADATION EVENT: {degrade_agent} in Building at tick {tick}")
                        print()
            degraded = True

        # Each room ticks
        for room in rooms.values():
            room.tick(tick)

        # Print state every 5 ticks or at degradation tick
        if tick % 5 == 0 or tick == 1 or tick == degrade_tick:
            for room in rooms.values():
                room.print_state(tick)

    # ─── Summary ──────────────────────────────────────────────────────────
    print("═" * 70)
    print("  SIMULATION COMPLETE")
    print("═" * 70)
    print()
    for room in rooms.values():
        for agent in room.agents:
            status = "⚠ DEGRADED" if agent.degraded else "✓ stable"
            print(
                f"  {agent.name:<12} ({room.name:<10}): "
                f"final_confidence={agent.confidence:.2f}, "
                f"identity={agent.identity_confidence:.2f}, "
                f"diary={agent.diary.today} entries, "
                f"status={status}"
            )
    print()
    print("  Conservation summary:")
    for room in rooms.values():
        print(f"    {room.name}: {room.conservation:.2f}")
    print()


if __name__ == "__main__":
    run_simulation()
