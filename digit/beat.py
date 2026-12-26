"""Finds the beat in sound: how fast it is, when the next one comes and how strong the music feels.

Only numpy, and only the last seconds: feed() turns sound into about 86 numbers per second (how
much louder it just got), keeps 8 seconds of those and forgets the sound itself. Nothing can be
heard or recognized from them. Nothing is saved, logged or sent.
"""
import math

import numpy as np

RATE = 11025 # Of the sound that feed() wants
HOP, SIZE = 128, 512
FPS = RATE / HOP
KEEP = round(8 * FPS) # Numbers, which is 8 seconds
SLOWEST, FASTEST = 56, 200 # Beats per minute
EVERY = 0.5 # Seconds between two looks for the beat
TOO_QUIET = 0.0008
EARLY = 0.034 # Seconds. A hit shows in the numbers as soon as it enters a window (measured with made-up drums)


class BeatFinder:
    def __init__(self):
        edges = np.geomspace(40, 5000, 17)
        hertz = np.fft.rfftfreq(SIZE, 1 / RATE)
        self.bands = np.stack([(hertz >= low) & (hertz < max(high, low + 25)) for low, high in zip(edges, edges[1:])]).astype(np.float32)
        self.bands /= np.maximum(self.bands.sum(axis=1, keepdims=True), 1)
        self.window = np.hanning(SIZE).astype(np.float32)
        self.reset()

    def reset(self):
        self.rest = np.zeros(0, np.float32)
        self.last_bands = None
        self.rises = np.zeros(KEEP, np.float32)
        self.loudness = 0.0 # Slow average, 0 to 1
        self.heard = 0 # Numbers since the reset
        self.since_look = 0
        self.period = None # Seconds per beat
        self.beat_at = 0.0 # When a beat was, or will be
        self.sureness = 0.0 # 0 to 1: how well the same beat goes on
        self.clearness = 0.0
        self.energy = 0.0 # 0 calm to 1 wild

    def feed(self, sound, now):
        """sound: mono, -1 to 1, at RATE. now: the time at its end. Returns True after a new look for the beat."""
        self.rest = np.concatenate([self.rest, sound])
        count = (len(self.rest) - SIZE) // HOP + 1
        if count <= 0: return False
        pieces = np.lib.stride_tricks.sliding_window_view(self.rest, SIZE)[::HOP][:count]
        level = float(np.sqrt(np.mean(pieces[:, :HOP] ** 2)))
        self.loudness += (level - self.loudness) * min(1, count / FPS / 2)
        bands = np.log1p(300 * np.abs(np.fft.rfft(pieces * self.window, axis=1)) @ self.bands.T / SIZE * 4)
        self.rest = self.rest[count * HOP:].copy()
        before = bands[:1] if self.last_bands is None else self.last_bands
        self.last_bands = bands[-1:]
        rises = np.maximum(0, np.diff(np.concatenate([before, bands]), axis=0))
        rises[:, :4] *= 1.6 # Drums and bass
        self.rises = np.concatenate([self.rises, rises.mean(axis=1)])[-KEEP:]
        self.heard += count
        self.since_look += count
        if self.since_look < EVERY * FPS or self.heard < 4 * FPS: return False
        self.since_look = 0
        # The newest number stands for the middle of the last window
        self.look(now - (len(self.rest) - HOP + SIZE / 2) / RATE + EARLY)
        return True

    def look(self, end):
        """end: the time of the newest number."""
        if self.loudness < TOO_QUIET:
            self.sureness *= 0.6
            return
        used = min(self.heard, KEEP)
        rises = self.rises[-used:]
        width = round(FPS * 0.8) | 1
        padded = np.pad(rises, width // 2, mode="edge")
        clean = np.maximum(0, rises - np.convolve(padded, np.ones(width) / width, "valid"))
        top = float(np.percentile(clean, 98))
        if top <= 1e-6:
            self.sureness *= 0.6
            return
        clean = np.minimum(clean / top, 1.5)
        soft = np.convolve(clean, [0.25, 0.5, 0.25], "same")

        period, strength = self.find_period(soft - soft.mean())
        start, clearness = self.find_beats(soft, period)
        beat_at = end - (used - 1 - start) / FPS
        period /= FPS
        self.follow(period, beat_at, strength, clearness)
        self.clearness += (clearness - self.clearness) * 0.3
        busy = float(np.mean(clean > 0.35)) * FPS # How many hits per second, roughly
        fast = (60 / self.period - 90) / 70
        wild = 0.5 * busy / 14 + 0.35 * fast + 0.35 * min(1.0, self.loudness / 0.16) # Most songs are from 0.5 to 1
        self.energy += (min(1.0, max(0.0, 2 * wild - 1)) - self.energy) * 0.2

    def find_period(self, wave):
        size = 2 * len(wave)
        alike = np.fft.irfft(np.abs(np.fft.rfft(wave, size)) ** 2, size)[:len(wave)]
        alike = alike / max(alike[0], 1e-9) * len(wave) / np.arange(len(wave), 0, -1)
        lags = np.arange(60 / FASTEST * FPS, 60 / SLOWEST * FPS, 0.25)
        steps = np.arange(len(wave))
        score = np.zeros(len(lags))
        for times, share in ((1, 1.0), (2, 0.7), (3, 0.35), (4, 0.5)):
            fits = lags * times < len(wave) * 0.7
            score[fits] += share * np.interp(lags[fits] * times, steps, alike)
        usual = np.exp(-0.5 * (np.log2(60 * FPS / lags / 118) / 0.75) ** 2)
        score = score * usual
        if self.period and self.sureness > 0.4: # Doesn't jump to half or double the speed
            score *= 1 + 0.25 * np.exp(-0.5 * (np.log2(lags / (self.period * FPS)) / 0.03) ** 2)
        best = float(lags[int(np.argmax(score))])
        return best, float(np.interp(best, steps, alike))

    def find_beats(self, wave, period):
        """Where the beats are: the place of the newest one, and how much they stand out."""
        last = len(wave) - 1
        places = np.arange(0, period, 0.5)
        count = int(min(last / period, 14))
        back = last - places[:, None] - period * np.arange(count)
        weight = 0.92 ** np.arange(count)
        hits = np.interp(back, np.arange(len(wave)), wave) @ weight / weight.sum()
        best = int(np.argmax(hits))
        return float(last - places[best]), float((hits[best] - hits.mean()) / (hits.mean() + 0.05))

    def follow(self, period, beat_at, strength, clearness):
        if self.period is None:
            self.period, self.beat_at = period, beat_at
            return
        same_speed = abs(math.log2(period / self.period)) < 0.04
        beats = (beat_at - self.beat_at) / self.period
        off = beats - round(beats) # Where the beat is, compared to where it was expected
        fits = same_speed and abs(off) < 0.13
        goal = min(1.0, max(0.0, (strength - 0.12) / 0.3)) * min(1.0, clearness / 1.2) if fits else 0.0
        self.sureness += (goal - self.sureness) * (0.16 if goal > self.sureness else 0.22)
        if fits:
            expected = self.beat_at + round(beats) * self.period
            self.period += (period - self.period) * 0.2
            self.beat_at = expected + (beat_at - expected) * 0.35
        elif self.sureness < 0.3:
            self.period, self.beat_at = period, beat_at

    def next_beat(self, now):
        """When the next beat comes."""
        return self.beat_at + math.ceil((now - self.beat_at) / self.period) * self.period
